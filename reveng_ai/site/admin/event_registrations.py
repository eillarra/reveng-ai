"""Django admin configuration for RevEngAI Registration model."""

from django import forms
from django.contrib import admin
from django.contrib.admin import ActionLocation
from django.http import HttpRequest
from django.urls import reverse
from django.utils.safestring import mark_safe
from unfold.admin import ModelAdmin

from reveng_ai.models import Registration
from reveng_ai.models.event_registrations import DietaryRequirements

from .base import metadata_tab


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
class RegistrationAdmin(ModelAdmin):
    """Admin interface for Registration entries.

    Not exposed in the sidebar navigation - reached via the "View
    registrations" link on the Event change form, pre-filtered to that event.
    """

    form = RegistrationForm
    list_display = ("name", "email", "affiliation", "event_link", "is_confirmed", "has_spot", "created_at")
    list_filter = ("is_confirmed", "has_spot", "event")
    search_fields = ("name", "email", "affiliation")
    readonly_fields = ("uuid", "has_spot", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ["uuid", "event", "name", "email", "affiliation"]}),
        ("Status", {"classes": ["tab"], "fields": ["is_confirmed", "has_spot"]}),
        ("Dietary requirements", {"classes": ["tab"], "fields": ["dietary_diet", "dietary_other"]}),
        metadata_tab,
    )

    @admin.display(description="Event", ordering="event")
    def event_link(self, obj: Registration) -> str:
        """Link to the registration's event admin change page.

        :param obj: The registration instance.
        :returns: HTML link to the event, or a placeholder if unset.
        """
        if not obj.event_id:
            return "—"
        url = reverse("admin:reveng_ai_event_change", args=[obj.event_id])
        return mark_safe(f'<a href="{url}">{obj.event}</a>')

    def get_actions(self, request: HttpRequest, action_location: ActionLocation = ActionLocation.CHANGE_LIST) -> dict:
        """Remove the bulk delete action to prevent bypassing waitlist promotion.

        :param request: The current HTTP request.
        :param action_location: Where the actions are being rendered.
        :returns: Actions dict without the default delete_selected action.
        """
        actions = super().get_actions(request, action_location)
        actions.pop("delete_selected", None)
        return actions
