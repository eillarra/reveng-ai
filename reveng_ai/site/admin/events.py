"""Django admin configuration for Event and Place models."""

from django import forms
from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.safestring import mark_safe
from unfold.admin import ModelAdmin, StackedInline
from unfold.dataclasses import ActionDialog
from unfold.decorators import action
from unfold.forms import BaseDialogForm

from reveng_ai.models import Event, FeeConfig, Place, Session
from reveng_ai.services.email import send_registration_documents_available
from reveng_ai.services.reports.events import EventFullReport, EventRegistrationsReport, EventSessionsReport

from .base import metadata_tab
from .inlines import FileInline


@admin.register(Place)
class PlaceAdmin(ModelAdmin):
    """Admin interface for Place entries."""

    list_display = ("name", "city", "country")
    search_fields = ("name", "city")
    readonly_fields = ("uuid", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ["uuid", "name", "description"]}),
        ("Address", {"classes": ["tab"], "fields": ["address", "postal_code", "city", "country"]}),
        ("Schema.org", {"classes": ["tab"], "fields": ["schema_org_type"]}),
        metadata_tab,
    )


class SessionFileInline(FileInline):
    """Generic inline for file attachments."""

    fields = ("file", "label")
    ordering_field = "position"


class SessionInline(StackedInline):
    """Inline admin for sessions within an event."""

    tab = True
    model = Session
    extra = 0
    fields = ("uuid", "title", "start_at", "end_at", "visibility", "invite_code", "program")
    readonly_fields = (
        "uuid",
        "invite_code",
    )

    inlines = [SessionFileInline]


class EventForm(forms.ModelForm):
    """Admin form that exposes FeeConfig fields as native form fields."""

    fee_regular = forms.IntegerField(required=False, min_value=0, initial=0, label="Regular fee")
    fee_student = forms.IntegerField(required=False, min_value=0, initial=0, label="Student fee")
    fee_currency = forms.CharField(required=False, max_length=3, initial="EUR", label="Currency")
    fee_early_deadline = forms.DateField(
        required=False, label="Early-bird deadline", widget=forms.DateInput(attrs={"type": "date"})
    )
    fee_early_regular = forms.IntegerField(required=False, min_value=0, label="Early-bird regular fee")
    fee_early_student = forms.IntegerField(required=False, min_value=0, label="Early-bird student fee")

    class Meta:
        model = Event
        fields = [
            "type",
            "title",
            "summary",
            "description",
            "start_date",
            "end_date",
            "place",
            "external_url",
            "external_location",
            "is_open",
            "registration_deadline",
            "max_participants",
        ]

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            fees = self.instance.fees
            self.fields["fee_regular"].initial = fees.regular
            self.fields["fee_student"].initial = fees.student
            self.fields["fee_currency"].initial = fees.currency
            self.fields["fee_early_deadline"].initial = fees.early_deadline
            self.fields["fee_early_regular"].initial = fees.early_regular
            self.fields["fee_early_student"].initial = fees.early_student

    def save(self, commit: bool = True) -> Event:
        """Pack the fee fields back into JSON before saving."""
        instance = super().save(commit=False)
        instance.fee_config = FeeConfig(
            regular=self.cleaned_data["fee_regular"] or 0,
            student=self.cleaned_data["fee_student"] or 0,
            currency=self.cleaned_data["fee_currency"] or "EUR",
            early_deadline=self.cleaned_data["fee_early_deadline"],
            early_regular=self.cleaned_data["fee_early_regular"],
            early_student=self.cleaned_data["fee_early_student"],
        ).model_dump(mode="json")
        if commit:
            instance.save()
        return instance

    def is_multipart(self) -> bool:
        """Force multipart encoding.

        Unfold only checks direct inlines for file fields, missing the
        FileField nested under SessionInline -> SessionFileInline. Without
        this, the change form renders without enctype="multipart/form-data"
        and browsers silently drop uploaded files.
        See https://github.com/unfoldadmin/django-unfold/issues/1960.
        """
        return True


@admin.register(Event)
class EventAdmin(ModelAdmin):
    """Admin interface for Event entries with registration reports."""

    form = EventForm
    inlines = [SessionInline]
    list_display = (
        "title",
        "type",
        "start_date",
        "end_date",
        "registration_open_display",
        "registration_summary",
        "location_display",
    )
    list_filter = ("type", "is_open")
    search_fields = ("title",)
    readonly_fields = (
        "uuid",
        "created_at",
        "updated_at",
    )
    date_hierarchy = "start_date"
    actions = ["notify_documents_available_action"]
    actions_detail = [
        "view_registrations_action",
        {
            "title": "Notify",
            "icon": "forward_to_inbox",
            "items": [
                "notify_documents_available_detail_action",
            ],
        },
        {
            "title": "Export",
            "icon": "file_export",
            "items": [
                "export_registrations_action",
                "export_sessions_action",
                "export_full_action",
            ],
        },
    ]

    fieldsets = (
        (
            None,
            {
                "fields": ["uuid", "type", "title", "description", "summary"],
            },
        ),
        (
            None,
            {
                "fields": ["start_date", "end_date", "place", "external_url", "external_location"],
            },
        ),
        (
            "Registration",
            {
                "classes": ["tab"],
                "fields": ["is_open", "registration_deadline", "fee_early_deadline", "max_participants"],
            },
        ),
        (
            "Fees",
            {
                "classes": ["tab"],
                "fields": ["fee_regular", "fee_student", "fee_early_regular", "fee_early_student"],
            },
        ),
        metadata_tab,
    )

    @admin.display(description="Registration open", boolean=True, ordering="is_open")
    def registration_open_display(self, obj: Event) -> bool:
        """Show whether registration is actually accepting submissions right now.

        Unlike the raw ``is_open`` toggle, this factors in the registration
        deadline and the event's end date.

        :param obj: The event instance.
        :returns: True if registration is currently open.
        """
        return obj.is_registration_open

    @admin.display(description="Registrations")
    def registration_summary(self, obj: Event) -> str:
        """Show confirmed/total registration count in the list view.

        :param obj: The event instance.
        :returns: HTML string with registration counts.
        """
        total = obj.registrations.count()
        if total == 0:
            return "—"
        confirmed = obj.confirmed_count
        label = f"{confirmed}/{total}"
        if obj.has_participant_limit:
            label += f" (max {obj.max_participants})"
        return label

    @admin.display(description="Location", ordering="place")
    def location_display(self, obj: Event) -> str:
        """Show the event location, linking to the venue admin page when set.

        :param obj: The event instance.
        :returns: HTML link to the venue, or plain location text.
        """
        if obj.place_id:
            url = reverse("admin:reveng_ai_place_change", args=[obj.place_id])
            return mark_safe(f'<a href="{url}">{obj.place}</a>')
        return obj.location_display

    @action(description="Registrations", icon="group")
    def view_registrations_action(self, request: HttpRequest, object_id: int) -> HttpResponseRedirect:
        """Redirect to the Registration changelist, pre-filtered to this event.

        Shown as a button at the top of the change form, next to "View on
        site". The changelist has working filters (confirmed, has_spot) and
        search, unlike an embedded Unfold dataset tab, which disables filters.

        :param request: The HTTP request.
        :param object_id: The selected event ID.
        :returns: Redirect to the filtered registrations changelist.
        """
        url = reverse("admin:reveng_ai_registration_changelist")
        return HttpResponseRedirect(f"{url}?event__id__exact={object_id}")

    def _export_action(self, request: HttpRequest, object_id: int, report_class: type) -> HttpResponse | None:
        """Shared logic for export admin actions.

        Only works for a single selected event. Shows an error message
        when multiple events are selected or when there are no registrations.

        :param request: The HTTP request.
        :param object_id: The selected event ID.
        :param report_class: The report class to instantiate.
        :returns: Excel file response, or None on error.
        """
        event = Event.objects.prefetch_related("sessions", "registrations").get(pk=object_id)

        if event.registrations.count() == 0:
            self.message_user(request, f'No registrations to export for "{event.title}".', messages.WARNING)
            return None

        return report_class(event).to_response()

    @action(description="Registrations report")
    def export_registrations_action(self, request: HttpRequest, object_id: int) -> HttpResponse | None:
        """Admin action to download the registrations report.

        :param request: The HTTP request.
        :param object_id: The selected event ID.
        :returns: Excel file response, or None on error.
        """
        return self._export_action(request, object_id, EventRegistrationsReport)

    @action(description="Sessions report")
    def export_sessions_action(self, request: HttpRequest, object_id: int) -> HttpResponse | None:
        """Admin action to download the per-session report.

        :param request: The HTTP request.
        :param object_id: The selected event ID.
        :returns: Excel file response, or None on error.
        """
        return self._export_action(request, object_id, EventSessionsReport)

    @action(description="Full report")
    def export_full_action(self, request: HttpRequest, object_id: int) -> HttpResponse | None:
        """Admin action to download the combined report.

        :param request: The HTTP request.
        :param object_id: The selected event ID.
        :returns: Excel file response, or None on error.
        """
        return self._export_action(request, object_id, EventFullReport)

    def _notify_documents_available(self, request: HttpRequest, queryset: QuerySet[Event]) -> int:
        """Send documents-available emails to confirmed, spot-holding registrants.

        :param request: The HTTP request.
        :param queryset: The events whose confirmed participants should be notified.
        :returns: Number of emails sent.
        """
        total_sent = 0

        for event in queryset.prefetch_related("registrations"):
            recipients = event.registrations.filter(is_confirmed=True, has_spot=True)
            for registration in recipients:
                send_registration_documents_available(registration, request)
                total_sent += 1

        return total_sent

    @action(description="Notify participants: documents available", icon="forward_to_inbox")
    def notify_documents_available_action(self, request: HttpRequest, queryset: QuerySet[Event]) -> None:
        """Bulk-notify confirmed participants across the selected events.

        Reached via the classic checkbox multi-select on the changelist -
        Unfold's dialog confirmation doesn't work with that flow (only with
        actions_detail/actions_row/actions_list), so this has no dialog.
        See ``notify_documents_available_detail_action`` for the single-event,
        dialog-confirmed equivalent.

        :param request: The HTTP request.
        :param queryset: The selected events.
        """
        total_sent = self._notify_documents_available(request, queryset)

        if total_sent == 0:
            self.message_user(request, "No confirmed participants to notify.", messages.WARNING)
            return

        self.message_user(request, f"Documents notification sent to {total_sent} participant(s).", messages.SUCCESS)

    @action(
        description="Documents available",
        dialog=ActionDialog(
            title="Send documents-available email",
            description=("This emails every confirmed participant with a spot for this event. This cannot be undone."),
            form_class=None,
            form_submit_text="Send emails",
        ),
    )
    def notify_documents_available_detail_action(
        self, request: HttpRequest, form: BaseDialogForm, object_id: int
    ) -> HttpResponseRedirect:
        """Notify this event's confirmed participants. Shown as a button on the change form.

        :param request: The HTTP request.
        :param form: The confirmation dialog form.
        :param object_id: The selected event ID.
        :returns: Redirect back to the event change page.
        """
        total_sent = self._notify_documents_available(request, Event.objects.filter(pk=object_id))

        if total_sent == 0:
            self.message_user(request, "No confirmed participants to notify.", messages.WARNING)
        else:
            self.message_user(request, f"Documents notification sent to {total_sent} participant(s).", messages.SUCCESS)

        return HttpResponseRedirect(reverse("admin:reveng_ai_event_change", args=[object_id]))

    def get_urls(self) -> list:
        """Add custom export URLs to the admin.

        :returns: Extended URL patterns.
        """
        custom_urls = [
            path(
                "<int:event_id>/export/registrations/",
                self.admin_site.admin_view(self.export_registrations_view),
                name="event_export_registrations",
            ),
            path(
                "<int:event_id>/export/sessions/",
                self.admin_site.admin_view(self.export_sessions_view),
                name="event_export_sessions",
            ),
            path(
                "<int:event_id>/export/full/",
                self.admin_site.admin_view(self.export_full_view),
                name="event_export_full",
            ),
        ]
        return custom_urls + super().get_urls()

    def export_registrations_view(self, request: HttpRequest, event_id: int) -> HttpResponse:
        """Download the registrations Excel report.

        :param request: The HTTP request.
        :param event_id: The event primary key.
        :returns: Excel file response.
        """
        event = get_object_or_404(Event.objects.prefetch_related("sessions", "registrations"), pk=event_id)
        return EventRegistrationsReport(event).to_response()

    def export_sessions_view(self, request: HttpRequest, event_id: int) -> HttpResponse:
        """Download the per-session Excel report.

        :param request: The HTTP request.
        :param event_id: The event primary key.
        :returns: Excel file response.
        """
        event = get_object_or_404(Event.objects.prefetch_related("sessions"), pk=event_id)
        return EventSessionsReport(event).to_response()

    def export_full_view(self, request: HttpRequest, event_id: int) -> HttpResponse:
        """Download the combined full Excel report.

        :param request: The HTTP request.
        :param event_id: The event primary key.
        :returns: Excel file response.
        """
        event = get_object_or_404(Event.objects.prefetch_related("sessions", "registrations"), pk=event_id)
        return EventFullReport(event).to_response()
