from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import PickupRequest, Profile


class UserRegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=Profile.ROLE_CHOICES)

    class Meta:
        model = User
        fields = ['username', 'email', 'password1', 'password2', 'role']


class PickupRequestForm(forms.ModelForm):
    date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))

    class Meta:
        model = PickupRequest
        fields = ['address', 'waste_type', 'date', 'latitude', 'longitude']

    def clean(self):
        cleaned_data = super().clean()
        latitude = cleaned_data.get('latitude')
        longitude = cleaned_data.get('longitude')

        # Kerala bounding box (approx): lat 8.17 to 12.97, lon 74.5 to 77.5
        if latitude is not None and longitude is not None:
            if not (8.17 <= float(latitude) <= 12.97 and 74.5 <= float(longitude) <= 77.5):
                from django.core.exceptions import ValidationError
                raise ValidationError('Pickup location must be within Kerala (lat 8.17–12.97, lon 74.5–77.5).')
        return cleaned_data