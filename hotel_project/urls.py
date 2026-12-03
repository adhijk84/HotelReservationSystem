
from django.contrib import admin
from django.urls import path
from django.contrib.auth import views as auth_views
from hotel import views

urlpatterns = [
    path('admin/', admin.site.urls),

    # Authentication
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='registration/login.html',
            redirect_authenticated_user=True
        ),
        name='login'
    ),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Public pages
    path('', views.home, name='home'),
    path('rooms/', views.rooms, name='rooms'),
    path('book/<int:room_id>/', views.book_room, name='book_room'),

    # Stayora Admin Dashboard
    path('dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('manage-bookings/', views.manage_bookings, name='manage_bookings'),
    path('manage-rooms/', views.manage_rooms, name='manage_rooms'),
    path('manage-customers/', views.manage_customers, name='manage_customers'),
    path('manage-payments/', views.manage_payments, name='manage_payments'),

    path('customer-details/<int:customer_id>/',
         views.customer_details, name='customer_details'),

    path('add-room/', views.add_room, name='add_room'),
    path('edit-room/<int:room_id>/',
         views.edit_room, name='edit_room'),
    path('delete-room/<int:room_id>/',
         views.delete_room, name='delete_room'),

    path('booking-details/<int:reservation_id>/',
         views.booking_details, name='booking_details'),

    path('update-payment/<int:reservation_id>/',
         views.update_payment_status, name='update_payment_status'),

    path('cancel-booking/<int:reservation_id>/',
         views.cancel_booking, name='cancel_booking'),
]
