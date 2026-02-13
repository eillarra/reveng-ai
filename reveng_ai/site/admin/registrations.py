"""Django admin configuration for RevEng AI Registration model."""

from django import forms
from django.contrib import admin

from reveng_ai.models import Registration
from reveng_ai.models.registrations import DietaryRequirements


class RegistrationForm(forms.ModelForm):
    """Admin form that exposes DietaryRequirements fields as native form fields."""

    DIET_CHOICES = [
        ("normal", "Normal"),
        ("vegetarian", "Vegetarian"),
        ("vegan", "Vegan"),
    ]

    dietary_diet = forms.ChoiceField(choices=DIET_CHOICES, required=False, label="Diet")
    dietary_other = forms.CharField(
        required=False, label="Other dietary needs", widget=forms.TextInput(attrs={"size": 60})
    )

    class Meta:
        model = Registration
        fields = ["event", "sessions", "name", "email", "affiliation", "is_confirmed"]

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            reqs = self.instance.dietary_requirements
            self.fields["dietary_diet"].initial = reqs.diet
            self.fields["dietary_other"].initial = reqs.other

    def save(self, commit: bool = True) -> Registration:
        """Pack the dietary fields back into JSON before saving."""
        instance = super().save(commit=False)
        instance.dietary = DietaryRequirements(
            diet=self.cleaned_data["dietary_diet"] or "normal",
            other=self.cleaned_data["dietary_other"],
        ).model_dump()
        if commit:
            instance.save()
        return instance


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    """Admin interface for Registration entries."""

    form = RegistrationForm
    list_display = ("name", "email", "affiliation", "event", "is_confirmed", "has_spot", "created_at")
    list_filter = ("is_confirmed", "has_spot", "event")
    search_fields = ("name", "email", "affiliation")
    readonly_fields = ("uuid", "has_spot", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("event", "name", "email", "affiliation")}),
        ("Status", {"fields": ("is_confirmed", "has_spot")}),
        (
            "Dietary requirements",
            {
                "fields": (
                    "dietary_diet",
                    "dietary_other",
                )
            },
        ),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )
