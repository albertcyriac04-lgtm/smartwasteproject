from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, PasswordResetForm, SetPasswordForm
from django.core.exceptions import ValidationError
import re
from .models import PickupRequest, Profile


class UserRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=Profile.ROLE_CHOICES)
    
    # Name fields with validation
    first_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={'placeholder': 'First name (letters only)'}),
        help_text='Enter your first name using only letters'
    )
    last_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={'placeholder': 'Last name (letters only)'}),
        help_text='Enter your last name using only letters'
    )
    
    # Address fields
    house_number = forms.CharField(
        max_length=50, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'House number or house name'})
    )
    place = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Place/Area name'})
    )
    street = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Street name'})
    )
    locality = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Locality/Neighborhood'})
    )
    city = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'City/Town'})
    )

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password1', 'password2', 'role', 'house_number', 'place', 'street', 'locality', 'city']

    def clean_first_name(self):
        first_name = self.cleaned_data.get('first_name')
        if first_name:
            # Check if name contains only letters and spaces
            if not re.match(r'^[a-zA-Z\s]+$', first_name):
                raise ValidationError('First name can only contain letters and spaces.')
            # Check if name is not just spaces
            if first_name.strip() == '':
                raise ValidationError('First name cannot be empty.')
            # Check minimum length
            if len(first_name.strip()) < 2:
                raise ValidationError('First name must be at least 2 characters long.')
        return first_name.strip()

    def clean_last_name(self):
        last_name = self.cleaned_data.get('last_name')
        if last_name:
            # Check if name contains only letters and spaces
            if not re.match(r'^[a-zA-Z\s]+$', last_name):
                raise ValidationError('Last name can only contain letters and spaces.')
            # Check if name is not just spaces
            if last_name.strip() == '':
                raise ValidationError('Last name cannot be empty.')
            # Check minimum length
            if len(last_name.strip()) < 2:
                raise ValidationError('Last name must be at least 2 characters long.')
        return last_name.strip()


class PickupRequestForm(forms.ModelForm):
    date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    
    # Address fields for pickup location
    house_number = forms.CharField(
        max_length=50, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'House number or house name'})
    )
    place = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Place/Area name'})
    )
    street = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Street name'})
    )
    locality = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Locality/Neighborhood'})
    )
    city = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'City/Town'})
    )

    class Meta:
        model = PickupRequest
        fields = ['waste_type', 'date', 'house_number', 'place', 'street', 'locality', 'city', 'latitude', 'longitude']

    def clean(self):
        cleaned_data = super().clean()
        # Enforce date at least 3 days from today
        from datetime import date, timedelta
        request_date = cleaned_data.get('date')
        if request_date is not None:
            min_date = date.today() + timedelta(days=3)
            if request_date < min_date:
                from django.core.exceptions import ValidationError
                raise ValidationError(f'Pickup date must be at least 3 days from today (min: {min_date}).')
        latitude = cleaned_data.get('latitude')
        longitude = cleaned_data.get('longitude')

        # Kerala bounding box (approx): lat 8.17 to 12.97, lon 74.5 to 77.5
        if latitude is not None and longitude is not None:
            if not (8.17 <= float(latitude) <= 12.97 and 74.5 <= float(longitude) <= 77.5):
                from django.core.exceptions import ValidationError
                raise ValidationError('Pickup location must be within Kerala (lat 8.17–12.97, lon 74.5–77.5).')
        return cleaned_data

class ProfileEditForm(forms.ModelForm):
    # Name fields with validation
    first_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={'placeholder': 'First name (letters only)'}),
        help_text='Enter your first name using only letters'
    )
    last_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={'placeholder': 'Last name (letters only)'}),
        help_text='Enter your last name using only letters'
    )
    
    # Address fields
    house_number = forms.CharField(
        max_length=50, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'House number or house name'})
    )
    place = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Place/Area name'})
    )
    street = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Street name'})
    )
    locality = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Locality/Neighborhood'})
    )
    city = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'City/Town'})
    )
    address = forms.CharField(required=False, widget=forms.TextInput(attrs={'placeholder': 'Address (legacy field)'}))

    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'house_number', 'place', 'street', 'locality', 'city', 'address']
        widgets = {
            'email': forms.EmailInput(attrs={'placeholder': 'Email address'}),
        }

    def clean_first_name(self):
        first_name = self.cleaned_data.get('first_name')
        if first_name:
            # Check if name contains only letters and spaces
            if not re.match(r'^[a-zA-Z\s]+$', first_name):
                raise ValidationError('First name can only contain letters and spaces.')
            # Check if name is not just spaces
            if first_name.strip() == '':
                raise ValidationError('First name cannot be empty.')
            # Check minimum length
            if len(first_name.strip()) < 2:
                raise ValidationError('First name must be at least 2 characters long.')
        return first_name.strip()

    def clean_last_name(self):
        last_name = self.cleaned_data.get('last_name')
        if last_name:
            # Check if name contains only letters and spaces
            if not re.match(r'^[a-zA-Z\s]+$', last_name):
                raise ValidationError('Last name can only contain letters and spaces.')
            # Check if name is not just spaces
            if last_name.strip() == '':
                raise ValidationError('Last name cannot be empty.')
            # Check minimum length
            if len(last_name.strip()) < 2:
                raise ValidationError('Last name must be at least 2 characters long.')
        return last_name.strip()


class EditPickupRequestForm(forms.ModelForm):
    """Form for editing pickup request details"""
    WASTE_TYPE_CHOICES = (
        ('organic', 'Organic'),
        ('recyclable', 'Recyclable'),
        ('hazardous', 'Hazardous'),
        ('other', 'Other'),
    )
    
    date = forms.DateField(
        widget=forms.DateInput(attrs={'type': 'date'}),
        help_text='Pickup date must be at least 3 days from today'
    )
    # Address fields for pickup location
    house_number = forms.CharField(
        max_length=50, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'House number or house name'})
    )
    place = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Place/Area name'})
    )
    street = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Street name'})
    )
    locality = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'Locality/Neighborhood'})
    )
    city = forms.CharField(
        max_length=100, 
        required=False, 
        widget=forms.TextInput(attrs={'placeholder': 'City/Town'})
    )
    address = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Pickup address (legacy field)'}),
        help_text='Address where waste will be collected'
    )
    waste_type = forms.ChoiceField(
        choices=WASTE_TYPE_CHOICES,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    latitude = forms.DecimalField(
        max_digits=9,
        decimal_places=6,
        widget=forms.HiddenInput(),
        required=False
    )
    longitude = forms.DecimalField(
        max_digits=9,
        decimal_places=6,
        widget=forms.HiddenInput(),
        required=False
    )

    class Meta:
        model = PickupRequest
        fields = ['waste_type', 'date', 'house_number', 'place', 'street', 'locality', 'city', 'address', 'latitude', 'longitude']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set minimum date to 3 days from today
        from datetime import date, timedelta
        min_date = date.today() + timedelta(days=3)
        self.fields['date'].widget.attrs['min'] = min_date.strftime('%Y-%m-%d')
        
        # Add CSS classes for better styling
        self.fields['waste_type'].widget.attrs.update({
            'class': 'form-select',
            'style': 'width: 100%; padding: 8px; border: 1px solid #d1d5db; border-radius: 6px;'
        })
        self.fields['date'].widget.attrs.update({
            'class': 'form-control',
            'style': 'width: 100%; padding: 8px; border: 1px solid #d1d5db; border-radius: 6px;'
        })
        self.fields['address'].widget.attrs.update({
            'class': 'form-control',
            'style': 'width: 100%; padding: 8px; border: 1px solid #d1d5db; border-radius: 6px;'
        })

    def clean_date(self):
        pickup_date = self.cleaned_data['date']
        from datetime import date, timedelta
        min_date = date.today() + timedelta(days=3)
        if pickup_date < min_date:
            raise ValidationError(f'Pickup date must be at least {min_date.strftime("%Y-%m-%d")} (3 days from today).')
        return pickup_date

    def clean(self):
        cleaned_data = super().clean()
        latitude = cleaned_data.get('latitude')
        longitude = cleaned_data.get('longitude')
        
        # Validate coordinates are within Kerala bounds
        if latitude is not None and longitude is not None:
            if not (8.17 <= float(latitude) <= 12.97 and 74.5 <= float(longitude) <= 77.5):
                raise ValidationError('Pickup location must be within Kerala (lat 8.17–12.97, lon 74.5–77.5).')
        
        return cleaned_data


class CustomPasswordResetForm(PasswordResetForm):
    """Custom password reset form with better styling"""
    email = forms.EmailField(
        max_length=254,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your email address',
            'autocomplete': 'email'
        }),
        help_text='Enter the email address associated with your account'
    )

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if email:
            # Check if user exists with this email
            if not User.objects.filter(email=email).exists():
                raise ValidationError('No account found with this email address.')
        return email


class CustomSetPasswordForm(SetPasswordForm):
    """Custom set password form with better styling"""
    new_password1 = forms.CharField(
        label="New password",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter new password',
            'autocomplete': 'new-password'
        }),
        help_text='Your password must contain at least 8 characters.'
    )
    new_password2 = forms.CharField(
        label="Confirm new password",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirm new password',
            'autocomplete': 'new-password'
        }),
        help_text='Enter the same password as before, for verification.'
    )
