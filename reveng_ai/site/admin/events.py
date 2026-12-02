"""Django admin configuration for Event and Place models."""

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.db.models import QuerySet
from django.forms.models import BaseInlineFormSet
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin, StackedInline
from unfold.dataclasses import ActionDialog
from unfold.decorators import action
from unfold.forms import BaseDialogForm

from reveng_ai.models import Event, FeeConfig, Place, Session
from reveng_ai.services.excel import ExcelReport
from reveng_ai.services.reports.events import EventFullReport, EventRegistrationsReport, EventSessionsReport
from reveng_ai.tasks.registrations import send_documents_available_emails_task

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
    """Inline for files attached to a session."""

    ordering_field = "position"


class SessionInlineFormSet(BaseInlineFormSet):
    """Inline formset that validates sessions against unsaved event dates."""

    def _construct_form(self, i: int, **kwargs: object) -> forms.ModelForm:
        """Attach the edited parent event to each inline session.

        :param i: Form index in the formset.
        :param kwargs: Extra form keyword arguments.
        :returns: The constructed inline form.
        """
        form = super()._construct_form(i, **kwargs)
        form.instance.event = self.instance
        return form


class SessionInline(StackedInline):
    """Inline admin for sessions within an event."""

    tab = True
    model = Session
    extra = 0
    formset = SessionInlineFormSet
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
        self._original_max_participants = self.instance.max_participants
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
            "title": "Waitlist",
            "icon": "how_to_reg",
            "items": [
                "promote_waitlisted_action",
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
                "fields": ["fee_regular", "fee_student", "fee_currency", "fee_early_regular", "fee_early_student"],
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
        :returns: Count label, or an em dash when there are no registrations.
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
            return format_html('<a href="{}">{}</a>', url, obj.place)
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

    def _export_action(self, request: HttpRequest, object_id: int, report_class: type[ExcelReport]) -> HttpResponse:
        """Shared logic for export admin actions.

        Only works for a single selected event. Shows an error message and
        redirects back to the change form when there are no registrations.

        :param request: The HTTP request.
        :param object_id: The selected event ID.
        :param report_class: The report class to instantiate.
        :returns: Excel file response, or a redirect when there is nothing to export.
        """
        event = get_object_or_404(Event, pk=object_id)

        if event.registrations.count() == 0:
            self.message_user(request, f'No registrations to export for "{event.title}".', messages.WARNING)
            return HttpResponseRedirect(reverse("admin:reveng_ai_event_change", args=[object_id]))

        if report_class is EventSessionsReport and not event.sessions.exists():
            self.message_user(request, f'No sessions to export for "{event.title}".', messages.WARNING)
            return HttpResponseRedirect(reverse("admin:reveng_ai_event_change", args=[object_id]))

        return report_class(event).to_response()

    @action(description="Registrations report")
    def export_registrations_action(self, request: HttpRequest, object_id: int) -> HttpResponse:
        """Admin action to download the registrations report.

        :param request: The HTTP request.
        :param object_id: The selected event ID.
        :returns: Excel file response, or a redirect when there is nothing to export.
        """
        return self._export_action(request, object_id, EventRegistrationsReport)

    @action(description="Sessions report")
    def export_sessions_action(self, request: HttpRequest, object_id: int) -> HttpResponse:
        """Admin action to download the per-session report.

        :param request: The HTTP request.
        :param object_id: The selected event ID.
        :returns: Excel file response, or a redirect when there is nothing to export.
        """
        return self._export_action(request, object_id, EventSessionsReport)

    @action(description="Full report")
    def export_full_action(self, request: HttpRequest, object_id: int) -> HttpResponse:
        """Admin action to download the combined report.

        :param request: The HTTP request.
        :param object_id: The selected event ID.
        :returns: Excel file response, or a redirect when there is nothing to export.
        """
        return self._export_action(request, object_id, EventFullReport)

    @action(
        description="Promote waitlisted participants",
        icon="how_to_reg",
        dialog=ActionDialog(
            title="Promote waitlisted participants",
            description="Give free spots to the earliest waitlisted registrations. This cannot be undone.",
            form_class=None,
            form_submit_text="Promote",
        ),
    )
    def promote_waitlisted_action(
        self, request: HttpRequest, form: BaseDialogForm, object_id: int
    ) -> HttpResponseRedirect:
        """Give free spots to the earliest waitlisted registrations.

        :param request: The HTTP request.
        :param form: The confirmation dialog form.
        :param object_id: The selected event ID.
        :returns: Redirect back to the event change page.
        """
        if not request.user.has_perm("reveng_ai.change_event"):
            raise PermissionDenied

        event = get_object_or_404(Event, pk=object_id)
        promoted = event.promote_waitlist()

        if promoted:
            self.message_user(request, f"Promoted {len(promoted)} waitlisted participant(s).", messages.SUCCESS)
        elif event.registrations.filter(has_spot=False).exists():
            self.message_user(request, "No free spots to promote waitlisted participants.", messages.WARNING)
        else:
            self.message_user(request, "No waitlisted participants to promote.", messages.WARNING)

        return HttpResponseRedirect(reverse("admin:reveng_ai_event_change", args=[object_id]))

    def save_related(self, request: HttpRequest, form: forms.ModelForm, formsets: list, change: bool) -> None:
        """Save inlines, then fill newly available spots from the waitlist."""
        super().save_related(request, form, formsets, change)
        event = form.instance
        original_limit = form._original_max_participants
        if original_limit > 0 and (event.max_participants == 0 or event.max_participants > original_limit):
            event.promote_waitlist()

    def _notify_documents_available(self, queryset: QuerySet[Event]) -> int:
        """Queue documents-available emails to confirmed, spot-holding registrants.

        :param queryset: The events whose confirmed participants should be notified.
        :returns: Number of participants queued for notification.
        """
        registration_ids = [
            registration.pk
            for event in queryset.prefetch_related("registrations")
            for registration in event.registrations.all()
            if registration.is_confirmed and registration.has_spot
        ]

        if registration_ids:
            send_documents_available_emails_task(registration_ids)

        return len(registration_ids)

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
        total_queued = self._notify_documents_available(queryset)

        if total_queued == 0:
            self.message_user(request, "No confirmed participants to notify.", messages.WARNING)
            return

        self.message_user(
            request, f"Documents notification queued for {total_queued} participant(s).", messages.SUCCESS
        )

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
        total_queued = self._notify_documents_available(Event.objects.filter(pk=object_id))

        if total_queued == 0:
            self.message_user(request, "No confirmed participants to notify.", messages.WARNING)
        else:
            self.message_user(
                request, f"Documents notification queued for {total_queued} participant(s).", messages.SUCCESS
            )

        return HttpResponseRedirect(reverse("admin:reveng_ai_event_change", args=[object_id]))
