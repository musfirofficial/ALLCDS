from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import Profile


class SignupForm(UserCreationForm):
    full_name = forms.CharField(max_length=150)
    email = forms.EmailField(max_length=254)

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if Profile.objects.filter(email=email).exists():
            raise forms.ValidationError("An account already uses this email.")
        return email
