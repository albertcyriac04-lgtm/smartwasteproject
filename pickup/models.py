from django.db import models
from django.contrib.auth.models import User
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.auth import get_user_model
from django.shortcuts import redirect, render
from django.contrib.auth.decorators import login_required
from django.urls import path
import uuid
import string
import random
from datetime import datetime

User = get_user_model()


class Profile(models.Model):
    ROLE_CHOICES = (
        ('citizen', 'Citizen'),
        ('driver', 'Driver'),
        ('admin', 'Admin'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='citizen')
    
    # Detailed address fields
    house_number = models.CharField(max_length=50, blank=True, default='', help_text='House number or house name')
    place = models.CharField(max_length=100, blank=True, default='', help_text='Place/Area name')
    street = models.CharField(max_length=100, blank=True, default='', help_text='Street name')
    locality = models.CharField(max_length=100, blank=True, default='', help_text='Locality/Neighborhood')
    city = models.CharField(max_length=100, blank=True, default='', help_text='City/Town')
    
    # Keep the old address field for backward compatibility
    address = models.CharField(max_length=255, blank=True, default='')

    def get_full_address(self):
        """Return formatted full address"""
        address_parts = []
        if self.house_number:
            address_parts.append(self.house_number)
        if self.place:
            address_parts.append(self.place)
        if self.street:
            address_parts.append(self.street)
        if self.locality:
            address_parts.append(self.locality)
        if self.city:
            address_parts.append(self.city)
        return ', '.join(address_parts) if address_parts else self.address

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"


class PickupRequest(models.Model):
    STATUS_CHOICES = (
        ('requested', 'Requested'),
        ('assigned', 'Assigned'),
        ('collected', 'Collected'),
        ('cancelled', 'Cancelled'),
    )
    citizen = models.ForeignKey(User, related_name='requests', on_delete=models.CASCADE)
    
    # Detailed address fields for pickup location
    house_number = models.CharField(max_length=50, blank=True, default='', help_text='House number or house name')
    place = models.CharField(max_length=100, blank=True, default='', help_text='Place/Area name')
    street = models.CharField(max_length=100, blank=True, default='', help_text='Street name')
    locality = models.CharField(max_length=100, blank=True, default='', help_text='Locality/Neighborhood')
    city = models.CharField(max_length=100, blank=True, default='', help_text='City/Town')
    
    # Keep the old address field for backward compatibility
    address = models.CharField(max_length=255)
    
    waste_type = models.CharField(max_length=100)
    date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='requested')
    driver = models.ForeignKey(User, related_name='assigned_pickups', null=True, blank=True, on_delete=models.SET_NULL)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def get_full_address(self):
        """Return formatted full address for pickup"""
        address_parts = []
        if self.house_number:
            address_parts.append(self.house_number)
        if self.place:
            address_parts.append(self.place)
        if self.street:
            address_parts.append(self.street)
        if self.locality:
            address_parts.append(self.locality)
        if self.city:
            address_parts.append(self.city)
        return ', '.join(address_parts) if address_parts else self.address

    def __str__(self):
        return f"Pickup {self.id} - {self.citizen.username} - {self.status}"


class Bin(models.Model):
    BIN_TYPES = (
        ('household', 'Household'),
        ('recyclable', 'Recyclable'),
        ('organic', 'Organic'),
        ('other', 'Other'),
    )
    identifier = models.CharField(max_length=50, unique=True, blank=True)
    bin_type = models.CharField(max_length=20, choices=BIN_TYPES, default='household')
    capacity_liters = models.PositiveIntegerField(default=60)
    citizen = models.ForeignKey(User, related_name='bins', null=True, blank=True, on_delete=models.SET_NULL)
    installed_at = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def generate_bin_identifier(self):
        """Generate a unique bin identifier"""
        # Format: BIN-{type_prefix}-{random_string}
        type_prefix = self.bin_type[:3].upper()  # First 3 letters of bin type
        random_suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        return f"BIN-{type_prefix}-{random_suffix}"

    def save(self, *args, **kwargs):
        if not self.identifier:
            # Generate unique identifier
            while True:
                identifier = self.generate_bin_identifier()
                if not Bin.objects.filter(identifier=identifier).exists():
                    self.identifier = identifier
                    break
        super().save(*args, **kwargs)

    def __str__(self):
        owner = self.citizen.username if self.citizen else 'unassigned'
        return f"Bin {self.identifier} ({self.bin_type}) -> {owner}"


class Payment(models.Model):
    METHOD_CHOICES = (
        ('online', 'Online'),
        ('cash', 'Cash'),
        ('upi', 'UPI'),
    )
    citizen = models.ForeignKey(User, related_name='payments', on_delete=models.CASCADE)
    amount_rupees = models.PositiveIntegerField(default=200)
    month = models.DateField(help_text='Any day of the billing month')
    transaction_id = models.CharField(max_length=100, unique=True, blank=True)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default='online')
    status = models.CharField(max_length=20, default='success')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('citizen', 'month')

    def generate_transaction_id(self):
        """Generate a unique transaction ID"""
        # Format: TXN-{method_prefix}-{timestamp}-{random_string}
        method_prefix = self.method[:3].upper()  # First 3 letters of payment method
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        random_suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=4))
        return f"TXN-{method_prefix}-{timestamp}-{random_suffix}"

    def save(self, *args, **kwargs):
        if not self.transaction_id:
            # Generate unique transaction ID
            while True:
                transaction_id = self.generate_transaction_id()
                if not Payment.objects.filter(transaction_id=transaction_id).exists():
                    self.transaction_id = transaction_id
                    break
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Payment {self.transaction_id} - {self.citizen.username} - ₹{self.amount_rupees}"


@receiver(post_save, sender=User)
def ensure_profile_for_user(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)
    else:
        # ensure profile exists for older users too
        Profile.objects.get_or_create(user=instance)


@login_required
def post_login_redirect(request):
    """
    Redirect user after login based on Profile.role.
    Moved to views.py in a proper place; keep a lightweight fallback here
    that simply redirects to the app home to avoid import-time DB access.
    """
    return redirect('pickup:home')