# This is an auto-generated Django model module.
# You'll have to do the following manually to clean this up:
#   * Rearrange models' order
#   * Make sure each model has one field with primary_key=True
#   * Make sure each ForeignKey and OneToOneField has `on_delete` set to the desired behavior
#   * Remove `managed = False` lines if you wish to allow Django to create, modify, and delete the table
# Feel free to rename the models, but don't rename db_table values or field names.
from django.db import models


class Customers(models.Model):
    customer_id = models.AutoField(primary_key=True)
    full_name = models.CharField(max_length=100)
    email = models.CharField(max_length=100, blank=True, null=True)
    phone = models.CharField(max_length=15, blank=True, null=True)
    address = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'customers'


class ReservationAudit(models.Model):
    audit_id = models.AutoField(primary_key=True)
    reservation = models.ForeignKey('Reservations', models.DO_NOTHING, blank=True, null=True)
    action_type = models.CharField(max_length=50, blank=True, null=True)
    action_details = models.CharField(max_length=255, blank=True, null=True)
    action_time = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'reservation_audit'



class Reservations(models.Model):
    reservation_id = models.AutoField(primary_key=True)
    customer = models.ForeignKey(Customers, models.DO_NOTHING)
    room = models.ForeignKey('Rooms', models.DO_NOTHING)
    check_in_date = models.DateField()
    check_out_date = models.DateField()
    number_of_guests = models.IntegerField()
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    booking_status = models.CharField(max_length=20, blank=True, null=True)
    booking_date = models.DateTimeField(blank=True, null=True)

    payment_method = models.CharField(
        max_length=30,
        blank=True,
        null=True
    )

    upi_app = models.CharField(
        max_length=30,
        blank=True,
        null=True
    )

    payment_status = models.CharField(
        max_length=20,
        blank=True,
        null=True,
        default='Pending'
    )

    class Meta:
        managed = False
        db_table = 'reservations'



class Rooms(models.Model):
    room_id = models.AutoField(primary_key=True)
    room_number = models.CharField(unique=True, max_length=10)
    room_type = models.CharField(max_length=50)
    price_per_night = models.DecimalField(max_digits=10, decimal_places=2)
    capacity = models.IntegerField()
    room_status = models.CharField(max_length=20, blank=True, null=True)

    has_ac = models.BooleanField(default=True)
    view_type = models.CharField(
    max_length=30,
    choices=[
        ('City', 'City View'),
        ('Beach', 'Beach View'),
        ('Pool', 'Pool View'),
    ],
    default='City'
)

    class Meta:
        managed = False
        db_table = 'rooms'


