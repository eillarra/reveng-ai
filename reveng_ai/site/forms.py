"""Registration form for RevEng AI."""

from django import forms

from reveng_ai.models import Registration


class RegistrationForm(forms.ModelForm):
    """Form for public event registration."""

    class Meta:
        model = Registration
        fields = ("name", "email", "affiliation")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Full name", "autofocus": True}),
            "email": forms.EmailInput(attrs={"placeholder": "Email address"}),
            "affiliation": forms.TextInput(attrs={"placeholder": "Institution or company"}),
        }
