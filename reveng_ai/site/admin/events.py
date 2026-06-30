"""Django admin configuration for Event and Place models."""

from django import forms
from django.contrib import admin, messages
from django.contrib.contenttypes.models import ContentType
from django.db.models import Count, QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import path, reverse
from django.utils.safestring import mark_safe

from reveng_ai.models import Event, FeeConfig, File, Place, Session
from reveng_ai.services.email import send_registration_documents_available
from reveng_ai.services.reports.events import EventFullReport, EventRegistrationsReport, EventSessionsReport

from .inlines import FileInline


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    """Admin interface for Place entries."""

    list_display = ("name", "city", "country")
    search_fields = ("name", "city")
    readonly_fields = ("uuid", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("name", "description")}),
        ("Address", {"fields": ("address", "postal_code", "city", "country")}),
        ("Schema.org", {"fields": ("schema_org_type",), "classes": ("collapse",)}),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )


class SessionInline(admin.StackedInline):
    """Inline admin for sessions within an event."""

    model = Session
    extra = 0
    fields = ("title", "start_at", "end_at", "visibility", "invite_code", "program")
    readonly_fields = ("invite_code",)
    show_change_link = True


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    """Admin interface for Session entries, including session-specific files."""

    inlines = [FileInline]
    list_display = ("title", "event", "start_at", "end_at", "visibility")
    list_filter = ("visibility", "event")
    search_fields = ("title", "event__title")
    readonly_fields = ("uuid", "invite_code", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("event", "title", "program", "start_at", "end_at", "visibility", "invite_code")}),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )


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


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    """Admin interface for Event entries with registration reports."""

    form = EventForm
    inlines = [SessionInline]
    list_display = ("title", "type", "start_date", "end_date", "is_open", "registration_summary", "location_display")
    list_filter = ("type", "is_open")
    search_fields = ("title",)
    readonly_fields = (
        "uuid",
        "created_at",
        "updated_at",
        "registration_stats",
        "export_links",
        "session_files_overview",
    )
    date_hierarchy = "start_date"
    actions = [
        "notify_documents_available_action",
        "export_registrations_action",
        "export_sessions_action",
        "export_full_action",
    ]
    fieldsets = (
        (None, {"fields": ("type", "title", "summary", "description")}),
        ("Schedule", {"fields": ("start_date", "end_date")}),
        ("Location", {"fields": ("place", "external_url", "external_location")}),
        ("Registration", {"fields": ("is_open", "registration_deadline", "max_participants")}),
        (
            "Fees",
            {
                "fields": (
                    ("fee_regular", "fee_student", "fee_currency"),
                    ("fee_early_deadline", "fee_early_regular", "fee_early_student"),
                )
            },
        ),
        (
            "Reports",
            {
                "fields": ("registration_stats", "export_links"),
                "description": "Registration overview and downloadable reports.",
            },
        ),
        (
            "Session Files",
            {
                "fields": ("session_files_overview",),
                "description": "Quick links to each session with its current file count.",
            },
        ),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )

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

    @admin.display(description="Registration overview")
    def registration_stats(self, obj: Event) -> str:
        """Show registration statistics on the change form.

        :param obj: The event instance.
        :returns: HTML summary of registration data.
        """
        if not obj.pk:
            return "Save the event first to see registration data."

        total = obj.registrations.count()
        if total == 0:
            return "No registrations yet."

        confirmed = obj.registrations.filter(is_confirmed=True, has_spot=True).count()
        pending = obj.registrations.filter(is_confirmed=False).count()
        waitlisted = obj.registrations.filter(has_spot=False).count()

        lines = [f"<strong>{total}</strong> total registrations"]
        lines.append(f"<strong>{confirmed}</strong> confirmed")
        if pending:
            lines.append(f"<strong>{pending}</strong> pending confirmation")
        if waitlisted:
            lines.append(f"<strong>{waitlisted}</strong> on waiting list")
        if obj.has_participant_limit:
            spots = obj.available_spots
            lines.append(f"<strong>{spots}</strong> spots remaining (max {obj.max_participants})")

        return mark_safe("<br>".join(lines))

    @admin.display(description="Download reports")
    def export_links(self, obj: Event) -> str:
        """Show download links for Excel reports.

        :param obj: The event instance.
        :returns: HTML with download links.
        """
        if not obj.pk:
            return "Save the event first."

        if obj.registrations.count() == 0:
            return "No registrations to export."

        base = reverse("admin:reveng_ai_event_changelist")
        links = [
            f'<a href="{base}{obj.pk}/export/registrations/">&#x1f4cb; Registrations</a>',
            f'<a href="{base}{obj.pk}/export/sessions/">&#x1f4c5; Sessions</a>',
            f'<a href="{base}{obj.pk}/export/full/">&#x1f4e6; Full report</a>',
        ]
        return mark_safe("&nbsp;&nbsp;|&nbsp;&nbsp;".join(links))

    @admin.display(description="Session files")
    def session_files_overview(self, obj: Event) -> str:
        """Show per-session file counts with links to session admin pages.

        :param obj: The event instance.
        :returns: HTML list of sessions and file counts.
        """
        if not obj.pk:
            return "Save the event first."

        sessions = list(obj.sessions.all())
        if not sessions:
            return "No sessions yet."

        content_type = ContentType.objects.get_for_model(Session)
        file_counts: dict[int, int] = {session.pk: 0 for session in sessions}
        rows = (
            File.objects.filter(content_type=content_type, object_id__in=[session.pk for session in sessions])
            .values("object_id")
            .order_by()
            .annotate(total=Count("id"))
        )
        for row in rows:
            file_counts[row["object_id"]] = row["total"]

        links = []
        for session in sessions:
            url = reverse("admin:reveng_ai_session_change", args=[session.pk])
            count = file_counts.get(session.pk, 0)
            label = f"{session.title} ({count} file{'s' if count != 1 else ''})"
            links.append(f'<a href="{url}">{label}</a>')

        return mark_safe("<br>".join(links))

    def _export_action(
        self, request: HttpRequest, queryset: QuerySet[Event], report_class: type
    ) -> HttpResponse | None:
        """Shared logic for export admin actions.

        Only works for a single selected event. Shows an error message
        when multiple events are selected or when there are no registrations.

        :param request: The HTTP request.
        :param queryset: The selected events.
        :param report_class: The report class to instantiate.
        :returns: Excel file response, or None on error.
        """
        if queryset.count() != 1:
            self.message_user(request, "Please select exactly one event to export.", messages.WARNING)
            return None

        event = queryset.prefetch_related("sessions", "registrations").first()

        if event.registrations.count() == 0:
            self.message_user(request, f'No registrations to export for "{event.title}".', messages.WARNING)
            return None

        return report_class(event).to_response()

    @admin.action(description="Notify participants: documents available")
    def notify_documents_available_action(self, request: HttpRequest, queryset: QuerySet[Event]) -> None:
        """Send a documents-available email to confirmed participants.

        :param request: The HTTP request.
        :param queryset: The selected events.
        """
        total_sent = 0
        for event in queryset.prefetch_related("registrations"):
            recipients = event.registrations.filter(is_confirmed=True, has_spot=True)
            for registration in recipients:
                send_registration_documents_available(registration, request)
                total_sent += 1

        if total_sent == 0:
            self.message_user(request, "No confirmed participants to notify.", messages.WARNING)
            return

        self.message_user(request, f"Documents notification sent to {total_sent} participant(s).", messages.SUCCESS)

    @admin.action(description="Export registrations (Excel)")
    def export_registrations_action(self, request: HttpRequest, queryset: QuerySet[Event]) -> HttpResponse | None:
        """Admin action to download the registrations report.

        :param request: The HTTP request.
        :param queryset: The selected events.
        :returns: Excel file response, or None on error.
        """
        return self._export_action(request, queryset, EventRegistrationsReport)

    @admin.action(description="Export sessions (Excel)")
    def export_sessions_action(self, request: HttpRequest, queryset: QuerySet[Event]) -> HttpResponse | None:
        """Admin action to download the per-session report.

        :param request: The HTTP request.
        :param queryset: The selected events.
        :returns: Excel file response, or None on error.
        """
        return self._export_action(request, queryset, EventSessionsReport)

    @admin.action(description="Export full report (Excel)")
    def export_full_action(self, request: HttpRequest, queryset: QuerySet[Event]) -> HttpResponse | None:
        """Admin action to download the combined report.

        :param request: The HTTP request.
        :param queryset: The selected events.
        :returns: Excel file response, or None on error.
        """
        return self._export_action(request, queryset, EventFullReport)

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
