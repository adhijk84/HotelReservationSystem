from django.contrib import messages
from django.contrib.auth.decorators import login_required
from datetime import datetime, date

from django.db import transaction
from django.db.models import Q
from django.shortcuts import render, get_object_or_404, redirect

from .models import Rooms, Customers, Reservations
from django.utils import timezone



# HOME PAGE
def home(request):
    featured_rooms = Rooms.objects.all().order_by('room_id')[:3]

    return render(request, 'hotel/home.html', {
        'featured_rooms': featured_rooms
    })


# ROOMS PAGE WITH FILTERS


def rooms(request):
    # Hide rooms under maintenance
    all_rooms = Rooms.objects.exclude(
        room_status='Maintenance'
    )

    # Get selected dates
    check_in = request.GET.get('check_in', '').strip()
    check_out = request.GET.get('check_out', '').strip()
    date_error = ''

    # Apply date-based availability
    if check_in or check_out:
        if not check_in or not check_out:
            date_error = 'Please select both check-in and check-out dates.'
        else:
            try:
                check_in_date = datetime.strptime(
                    check_in, '%Y-%m-%d'
                ).date()

                check_out_date = datetime.strptime(
                    check_out, '%Y-%m-%d'
                ).date()

                if check_in_date < date.today():
                    date_error = 'Check-in date cannot be in the past.'

                elif check_out_date <= check_in_date:
                    date_error = 'Check-out must be after check-in.'

                else:
                    booked_room_ids = Reservations.objects.filter(
                        check_in_date__lt=check_out_date,
                        check_out_date__gt=check_in_date
                    ).exclude(
                        booking_status='Cancelled'
                    ).values_list('room_id', flat=True)

                    all_rooms = all_rooms.exclude(
                        room_id__in=booked_room_ids
                    )

            except (ValueError, TypeError):
                date_error = 'Please select valid dates.'

    # AC filter
    ac_filter = request.GET.get('ac', 'all')

    if ac_filter == 'ac':
        all_rooms = all_rooms.filter(has_ac=True)
    elif ac_filter == 'non_ac':
        all_rooms = all_rooms.filter(has_ac=False)

    # View filter
    view_filter = request.GET.get('view', 'all')

    if view_filter == 'city':
        all_rooms = all_rooms.filter(view_type='City')
    elif view_filter == 'beach':
        all_rooms = all_rooms.filter(view_type='Beach')
    elif view_filter == 'pool':
        all_rooms = all_rooms.filter(view_type='Pool')

    # Room type filter
    room_type_filter = request.GET.get('room_type', 'all')

    if room_type_filter != 'all':
        all_rooms = all_rooms.filter(room_type=room_type_filter)

    # Price sorting
    sort_filter = request.GET.get('sort', 'low')

    if sort_filter == 'high':
        all_rooms = all_rooms.order_by('-price_per_night')
    else:
        all_rooms = all_rooms.order_by('price_per_night')

    return render(request, 'hotel/rooms.html', {
        'rooms': all_rooms,
        'ac_filter': ac_filter,
        'view_filter': view_filter,
        'sort_filter': sort_filter,
        'room_type_filter': room_type_filter,
        'check_in': check_in,
        'check_out': check_out,
        'date_error': date_error,
    })




# BOOK ROOM
def book_room(request, room_id):
    room = get_object_or_404(Rooms, room_id=room_id)
    if room.room_status == 'Maintenance':
      return render(request, 'hotel/booking.html', {
        'room': room,
        'error': 'Sorry! This room is currently under maintenance and cannot be booked.'
    })

    if request.method == 'GET':
        return render(request, 'hotel/booking.html', {
            'room': room
        })

    full_name = request.POST.get('full_name', '').strip()
    email = request.POST.get('email', '').strip()
    phone = request.POST.get('phone', '').strip()
    address = request.POST.get('address', '').strip()

    check_in = request.POST.get('check_in_date')
    check_out = request.POST.get('check_out_date')
    guests = request.POST.get('number_of_guests')

    payment_method = request.POST.get('payment_method')
    upi_app = request.POST.get('upi_app')

    def booking_error(message):
        return render(request, 'hotel/booking.html', {
            'room': room,
            'error': message
        })

    if not full_name:
        return booking_error('Please enter your full name.')

    try:
        check_in_date = datetime.strptime(check_in, '%Y-%m-%d').date()
        check_out_date = datetime.strptime(check_out, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return booking_error('Please enter valid check-in and check-out dates.')

    if check_in_date < date.today():
        return booking_error('Check-in date cannot be in the past.')

    if check_out_date <= check_in_date:
        return booking_error('Check-out date must be after check-in date.')


    # VALIDATE GUESTS
    try:
        guests = int(guests)
    except (ValueError, TypeError):
        return booking_error('Please enter a valid number of guests.')

    if guests < 1 or guests > room.capacity:
        return booking_error(
            f'This room can accommodate a maximum of {room.capacity} guests.'
        )

    # VALIDATE PAYMENT
    valid_methods = ['Pay at Hotel', 'UPI', 'Card', 'Net Banking']

    if payment_method not in valid_methods:
        return booking_error('Please select a valid payment method.')

    if payment_method == 'UPI':
        if upi_app not in ['Google Pay', 'PhonePe', 'Paytm']:
            return booking_error('Please select your UPI app.')
    else:
        upi_app = None

    # CALCULATE AMOUNT
    nights = (check_out_date - check_in_date).days
    total_amount = nights * room.price_per_night

    
    # SAVE BOOKING SAFELY
    with transaction.atomic():

        # Lock the room row
        locked_room = Rooms.objects.select_for_update().get(
            room_id=room.room_id
        )

        # Check maintenance status again
        if locked_room.room_status == 'Maintenance':
            return booking_error(
                'Sorry! This room is currently under maintenance.'
            )

        # Recheck guest capacity using the locked room record
        if guests > locked_room.capacity:
            return booking_error(
                f'This room can accommodate a maximum of {locked_room.capacity} guests.'
            )

        # Check room availability
        existing_booking = Reservations.objects.filter(
            room=locked_room,
            check_in_date__lt=check_out_date,
            check_out_date__gt=check_in_date
        ).exclude(
            booking_status='Cancelled'
        ).exists()

        if existing_booking:
            return booking_error(
                'Sorry! This room is already booked for the selected dates. Please choose different dates.'
            )

        # Calculate amount
        nights = (check_out_date - check_in_date).days
        total_amount = nights * locked_room.price_per_night

        # Create customer
        customer = Customers.objects.create(
            full_name=full_name,
            email=email,
            phone=phone,
            address=address
        )

        # Create reservation
        reservation = Reservations.objects.create(
            customer=customer,
            room=locked_room,
            booking_date=timezone.now(),
            check_in_date=check_in_date,
            check_out_date=check_out_date,
            number_of_guests=guests,
            total_amount=total_amount,
            booking_status='Confirmed',
            payment_method=payment_method,
            upi_app=upi_app,
            payment_status='Pending'
        )

        

    return render(request, 'hotel/booking_success.html', {
        'reservation': reservation,
        'nights': nights,
        'booking_date': reservation.booking_date
    })


# ADMIN DASHBOARD
@login_required
def admin_dashboard(request):
    total_rooms = Rooms.objects.count()
    total_customers = Customers.objects.count()
    total_bookings = Reservations.objects.count()

    pending_payments = Reservations.objects.filter(
        payment_status='Pending'
    ).count()

    recent_bookings = Reservations.objects.select_related(
        'customer', 'room'
    ).order_by('-reservation_id')[:5]

    return render(request, 'hotel/admin_dashboard.html', {
        'total_rooms': total_rooms,
        'total_customers': total_customers,
        'total_bookings': total_bookings,
        'pending_payments': pending_payments,
        'recent_bookings': recent_bookings,
    })


# MANAGE BOOKINGS
@login_required
def manage_bookings(request):
    bookings = Reservations.objects.select_related(
        'customer', 'room'
    ).order_by('-reservation_id')

    search_query = request.GET.get('search', '').strip()

    if search_query:
        search_filter = Q(customer__full_name__icontains=search_query)

        if search_query.isdigit():
            search_filter |= Q(reservation_id=int(search_query))

        bookings = bookings.filter(search_filter)

    payment_filter = request.GET.get('payment_status', '')

    if payment_filter:
        bookings = bookings.filter(payment_status=payment_filter)

    booking_filter = request.GET.get('booking_status', '')

    if booking_filter:
        bookings = bookings.filter(booking_status=booking_filter)

    return render(request, 'hotel/manage_bookings.html', {
        'bookings': bookings,
        'search_query': search_query,
        'payment_filter': payment_filter,
        'booking_filter': booking_filter,
    })


# UPDATE PAYMENT STATUS
@login_required
def update_payment_status(request, reservation_id):
    if request.method == 'POST':
        booking = get_object_or_404(
            Reservations,
            reservation_id=reservation_id
        )

        new_status = request.POST.get('payment_status')

        if new_status in ['Pending', 'Paid']:
            booking.payment_status = new_status
            booking.save()

    return redirect('booking_details', reservation_id=reservation_id)


# CANCEL BOOKING
@login_required
def cancel_booking(request, reservation_id):
    if request.method == 'POST':
        booking = get_object_or_404(
            Reservations,
            reservation_id=reservation_id
        )

        if booking.booking_status == 'Confirmed':
            booking.booking_status = 'Cancelled'
            booking.save()

    return redirect('booking_details', reservation_id=reservation_id)


# BOOKING DETAILS
@login_required
def booking_details(request, reservation_id):
    booking = get_object_or_404(
        Reservations.objects.select_related('customer', 'room'),
        reservation_id=reservation_id
    )

    return render(request, 'hotel/booking_details.html', {
        'booking': booking
    })
# MANAGE ROOMS
@login_required
def manage_rooms(request):
    all_rooms = Rooms.objects.all().order_by('room_id')

    return render(request, 'hotel/manage_rooms.html', {
        'rooms': all_rooms
    })

# ADD ROOM
@login_required
def add_room(request):
    errors = {}

    if request.method == 'POST':
        room_number = request.POST.get('room_number', '').strip()
        room_type = request.POST.get('room_type', '')
        price = request.POST.get('price_per_night', '')
        capacity = request.POST.get('capacity', '')
        room_status = request.POST.get('room_status', 'Available')
        has_ac = request.POST.get('has_ac') == 'Yes'
        view_type = request.POST.get('view_type', 'City')

        # Check duplicate room number
        if not room_number:
            errors['room_number'] = 'Room number is required.'
        elif Rooms.objects.filter(room_number=room_number).exists():
            errors['room_number'] = 'This room number already exists.'

        # Validate room type
        if room_type not in ['Single', 'Double', 'Deluxe', 'Suite']:
            errors['room_type'] = 'Select a valid room type.'

        # Validate price
        try:
            price = float(price)
            if price <= 0:
                errors['price'] = 'Price must be greater than zero.'
        except (ValueError, TypeError):
            errors['price'] = 'Enter a valid price.'

        # Validate capacity
        try:
            capacity = int(capacity)
            if capacity <= 0:
                errors['capacity'] = 'Capacity must be greater than zero.'
        except (ValueError, TypeError):
            errors['capacity'] = 'Enter a valid capacity.'

        # Validate status and view
        if room_status not in ['Available', 'Active', 'Maintenance']:
            errors['room_status'] = 'Select a valid status.'

        if view_type not in ['City', 'Beach', 'Pool']:
            errors['view_type'] = 'Select a valid view.'

        if not errors:
            Rooms.objects.create(
                room_number=room_number,
                room_type=room_type,
                price_per_night=price,
                capacity=capacity,
                room_status=room_status,
                has_ac=has_ac,
                view_type=view_type
            )
            messages.success(
    request,
    f"Room {room_number} has been added successfully!"
)

            return redirect('manage_rooms')

    return render(request, 'hotel/add_room.html', {
        'errors': errors
    })

# EDIT ROOM
@login_required
def edit_room(request, room_id):
    room = get_object_or_404(Rooms, room_id=room_id)
    errors = {}

    if request.method == 'POST':
        room_number = request.POST.get('room_number', '').strip()
        room_type = request.POST.get('room_type', '')
        price = request.POST.get('price_per_night', '')
        capacity = request.POST.get('capacity', '')
        room_status = request.POST.get('room_status', '')
        has_ac = request.POST.get('has_ac') == 'Yes'
        view_type = request.POST.get('view_type', '')

        if not room_number:
            errors['room_number'] = 'Room number is required.'
        elif Rooms.objects.filter(room_number=room_number).exclude(
            room_id=room_id
        ).exists():
            errors['room_number'] = 'This room number already exists.'

        if room_type not in ['Single', 'Double', 'Deluxe', 'Suite']:
            errors['room_type'] = 'Select a valid room type.'

        try:
            from decimal import Decimal
            price = Decimal(price)
            if not price.is_finite() or price <= 0:
                errors['price'] = 'Enter a valid positive price.'
        except Exception:
            errors['price'] = 'Enter a valid price.'

        try:
            capacity = int(capacity)
            if capacity <= 0:
                errors['capacity'] = 'Capacity must be greater than zero.'
        except (ValueError, TypeError):
            errors['capacity'] = 'Enter a valid capacity.'

        if room_status not in ['Available', 'Active', 'Maintenance']:
            errors['room_status'] = 'Select a valid status.'

        if view_type not in ['City', 'Beach', 'Pool']:
            errors['view_type'] = 'Select a valid view.'

        if not errors:
            room.room_number = room_number
            room.room_type = room_type
            room.price_per_night = price
            room.capacity = capacity
            room.room_status = room_status
            room.has_ac = has_ac
            room.view_type = view_type

            room.save()

            return redirect('manage_rooms')

    return render(request, 'hotel/edit_room.html', {
        'room': room,
        'errors': errors
    })
# DELETE ROOM
@login_required
def delete_room(request, room_id):
    room = get_object_or_404(Rooms, room_id=room_id)

    if request.method == 'POST':
        # Prevent deletion if the room has reservation records
        has_reservations = Reservations.objects.filter(
            room=room
        ).exists()

        if has_reservations:
            return redirect('manage_rooms')

        room.delete()
        return redirect('manage_rooms')

    return redirect('manage_rooms')
# MANAGE CUSTOMERS
@login_required
def manage_customers(request):
    customers = Customers.objects.all().order_by('-customer_id')

    search_query = request.GET.get('search', '').strip()

    if search_query:
        customers = customers.filter(
            Q(full_name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(phone__icontains=search_query)
        )

    return render(request, 'hotel/manage_customers.html', {
        'customers': customers,
        'search_query': search_query
    })
# CUSTOMER DETAILS
@login_required
def customer_details(request, customer_id):
    customer = get_object_or_404(
        Customers,
        customer_id=customer_id
    )

    bookings = Reservations.objects.filter(
        customer=customer
    ).select_related('room').order_by('-reservation_id')

    return render(request, 'hotel/customer_details.html', {
        'customer': customer,
        'bookings': bookings,
        'total_bookings': bookings.count()
    })

# MANAGE PAYMENTS
@login_required
def manage_payments(request):
    payments = Reservations.objects.select_related(
        'customer', 'room'
    ).order_by('-reservation_id')

    search_query = request.GET.get('search', '').strip()
    payment_filter = request.GET.get('payment_status', '')

    if search_query:
        search_filter = Q(customer__full_name__icontains=search_query)

        if search_query.isdigit():
            search_filter |= Q(reservation_id=int(search_query))

        payments = payments.filter(search_filter)

    if payment_filter in ['Pending', 'Paid']:
        payments = payments.filter(payment_status=payment_filter)

    all_payments = Reservations.objects.all()

    total_transactions = all_payments.count()

    paid_payments = all_payments.filter(payment_status='Paid')
    pending_payments = all_payments.filter(payment_status='Pending')

    total_revenue = sum(
        payment.total_amount for payment in paid_payments
    )

    pending_amount = sum(
        payment.total_amount for payment in pending_payments
    )

    return render(request, 'hotel/manage_payments.html', {
        'payments': payments,
        'search_query': search_query,
        'payment_filter': payment_filter,
        'total_transactions': total_transactions,
        'paid_count': paid_payments.count(),
        'pending_count': pending_payments.count(),
        'total_revenue': total_revenue,
        'pending_amount': pending_amount,
    })
