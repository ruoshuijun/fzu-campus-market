"""Forms for the shared Django account and session-authentication flow."""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm


User = get_user_model()


class RegisterForm(UserCreationForm):
    first_name = forms.CharField(label="昵称", max_length=30, strip=True)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name")


class ProfileForm(forms.ModelForm):
    first_name = forms.CharField(label="昵称", max_length=30, strip=True)

    class Meta:
        model = User
        fields = ("first_name",)
