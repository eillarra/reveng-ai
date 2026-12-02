"""Django admin configuration for RevEngAI Registration model."""

from django import forms
from django.contrib import admin
from django.contrib.admin import ActionLocation
from django.db import transaction
from django.http import HttpRequest
from django.urls import reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin

from reveng_ai.models import Event, Registration, Session
from reveng_ai.models.event_registrations import DIET_CHOICES, DietaryRequirements

from .base import metadata_tab


class RegistrationForm(forms.ModelForm):
    """Admin form that exposes DietaryRequirements fields as native form fields."""

    dietary_diet = forms.ChoiceField(choices=DIET_CHOICES, required=False, label="Diet")
    dietary_other = forms.CharField(
        required=False, label="Other dietary needs", widget=forms.TextInput(attrs={"size": 60})
    )

    class Meta:
        model = Registration
        fields = ["event", "sessions", "name", "email", "affiliation", "is_confirmed"]

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._original_event_id = self.instance.event_id
        self._original_has_spot = self.instance.has_spot
        self._event_changed = False
        raw_event_id = self.data.get("event") if self.is_bound else self.instance.event_id

        try:
            event_id = int(raw_event_id) if raw_event_id not in (None, "") else None
        except TypeError, ValueError:
            event_id = None

        self.fields["sessions"].queryset = (
            Session.objects.filter(event_id=event_id) if event_id else Session.objects.none()
        )

        if self.instance.pk:
            reqs = self.instance.dietary_requirements
            self.fields["dietary_diet"].initial = reqs.diet
            self.fields["dietary_other"].initial = reqs.other

    def save(self, commit: bool = True) -> Registration:
        """Pack the dietary fields and revalidate sessions and capacity."""
        instance = super().save(commit=False)
        instance.dietary = DietaryRequirements(
            diet=self.cleaned_data["dietary_diet"] or "normal",
            other=self.cleaned_data["dietary_other"],
        ).model_dump()
        event_changed = instance.event_id != self._original_event_id

        if event_changed:
            instance.has_spot = not instance.event.is_full if instance.event else True

        self._event_changed = event_changed

        if commit:
            instance.save()
            self._save_m2m()

        return instance

    def _save_m2m(self) -> None:
        """Save session membership, required sessions and old-event promotion."""
        super()._save_m2m()
        instance = self.instance
        if not self._event_changed:
            return

        if instance.event:
            required = instance.event.sessions.filter(visibility=Session.Visibility.REQUIRED)
            instance.sessions.add(*required)

        if self._original_event_id and self._original_has_spot:
            old_event = Event.objects.filter(pk=self._original_event_id).first()
            if old_event:
                old_event.promote_waitlist()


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
        (None, {"fields": ["uuid", "event", "sessions", "name", "email", "affiliation"]}),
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
        return format_html('<a href="{}">{}</a>', url, obj.event)

    def save_model(self, request: HttpRequest, obj: Registration, form: forms.ModelForm, change: bool) -> None:
        """Save the registration, locking the target event for capacity."""
        with transaction.atomic():
            if form._event_changed and obj.event_id:
                event = Event.objects.select_for_update().get(pk=obj.event_id)
                obj.has_spot = not event.is_full
            obj.save()

    def get_actions(self, request: HttpRequest, action_location: ActionLocation = ActionLocation.CHANGE_LIST) -> dict:
        """Remove the bulk delete action to prevent bypassing waitlist promotion.

        :param request: The current HTTP request.
        :param action_location: Where the actions are being rendered.
        :returns: Actions dict without the default delete_selected action.
        """
        actions = super().get_actions(request, action_location)
        actions.pop("delete_selected", None)
        return actions
