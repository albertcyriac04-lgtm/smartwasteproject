from django.contrib import admin
from django.contrib.auth.models import User
from django.urls import path, reverse
from django.shortcuts import redirect
from .models import Profile, PickupRequest, Bin, Payment


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__email')


@admin.register(PickupRequest)
class PickupRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'citizen', 'address', 'waste_type', 'date', 'status', 'driver', 'created_at')
    list_filter = ('status', 'waste_type', 'date', 'created_at')
    search_fields = ('citizen__username', 'address', 'waste_type')
    list_editable = ('status', 'driver')
    raw_id_fields = ('citizen', 'driver')
    
    fieldsets = (
        ('Request Details', {
            'fields': ('citizen', 'address', 'waste_type', 'date')
        }),
        ('Assignment', {
            'fields': ('status', 'driver')
        }),
        ('Location (Optional)', {
            'fields': ('latitude', 'longitude'),
            'classes': ('collapse',)
        }),
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('citizen', 'driver')
    
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "driver":
            # Only show users with driver role
            kwargs["queryset"] = User.objects.filter(profile__role='driver')
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


# Custom admin site configuration
admin.site.site_header = "Smart Waste Pickup Admin"
admin.site.site_title = "Admin"
admin.site.index_title = "Admin Dashboard"


@admin.register(Bin)
class BinAdmin(admin.ModelAdmin):
    list_display = ('identifier', 'bin_type', 'capacity_liters', 'citizen', 'is_active', 'installed_at')
    list_filter = ('bin_type', 'is_active')
    search_fields = ('identifier', 'citizen__username')
    raw_id_fields = ('citizen',)
    readonly_fields = ('identifier',)
    
    fieldsets = (
        ('Bin Information', {
            'fields': ('identifier', 'bin_type', 'capacity_liters')
        }),
        ('Assignment', {
            'fields': ('citizen', 'installed_at', 'is_active')
        }),
    )
    
    def get_readonly_fields(self, request, obj=None):
        # Make identifier readonly when editing existing objects
        if obj:  # editing an existing object
            return self.readonly_fields
        return ()  # allow editing when creating new objects


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'citizen', 'amount_rupees', 'month', 'method', 'status', 'created_at')
    list_filter = ('method', 'status', 'month')
    search_fields = ('transaction_id', 'citizen__username')
    raw_id_fields = ('citizen',)
    readonly_fields = ('transaction_id', 'created_at')
    
    fieldsets = (
        ('Payment Information', {
            'fields': ('transaction_id', 'citizen', 'amount_rupees', 'month')
        }),
        ('Transaction Details', {
            'fields': ('method', 'status', 'created_at')
        }),
    )
    
    def get_readonly_fields(self, request, obj=None):
        # Make transaction_id readonly when editing existing objects
        if obj:  # editing an existing object
            return self.readonly_fields
        return ('created_at',)  # allow editing when creating new objects
