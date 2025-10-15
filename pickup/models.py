from django.db import models
from django.contrib.auth.models import User


class Profile(models.Model):
    ROLE_CHOICES = (
        ('citizen', 'Citizen'),
        ('driver', 'Driver'),
        ('admin', 'Admin'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='citizen')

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
    address = models.CharField(max_length=255)
    waste_type = models.CharField(max_length=100)
    date = models.DateField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='requested')
    driver = models.ForeignKey(User, related_name='assigned_pickups', null=True, blank=True, on_delete=models.SET_NULL)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Pickup {self.id} - {self.citizen.username} - {self.status}"


class Bin(models.Model):
    BIN_TYPES = (
        ('household', 'Household'),
        ('recyclable', 'Recyclable'),
        ('organic', 'Organic'),
        ('other', 'Other'),
    )
    identifier = models.CharField(max_length=50, unique=True)
    bin_type = models.CharField(max_length=20, choices=BIN_TYPES, default='household')
    capacity_liters = models.PositiveIntegerField(default=60)
    citizen = models.ForeignKey(User, related_name='bins', null=True, blank=True, on_delete=models.SET_NULL)
    installed_at = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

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
    transaction_id = models.CharField(max_length=100, unique=True)
    method = models.CharField(max_length=20, choices=METHOD_CHOICES, default='online')
    status = models.CharField(max_length=20, default='success')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        unique_together = ('citizen', 'month')

    def __str__(self):
        return f"Payment {self.transaction_id} - {self.citizen.username} - ₹{self.amount_rupees}"