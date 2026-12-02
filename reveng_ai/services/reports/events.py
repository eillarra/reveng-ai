"""Excel reports for event registrations and sessions."""

from typing import Any

from django.utils import timezone

from reveng_ai.models import Event, Registration, Session
from reveng_ai.services.excel import SHEET_NAME_MAX_LENGTH, ExcelReport, ExcelSheet, sanitize_sheet_name


def _session_sheet_name(session: Session, used: set[str]) -> str:
    """Build a unique sheet name that keeps the local time range.

    :param session: The session being exported.
    :param used: Sanitized names already assigned in the workbook.
    :returns: Sheet name of at most 31 characters.
    """
    start = timezone.localtime(session.start_at).strftime("%H:%M")
    end = timezone.localtime(session.end_at).strftime("%H:%M")
    time_suffix = f" ({start}–{end})"

    counter = 1
    while True:
        counter_suffix = "" if counter == 1 else f" {counter}"
        title_budget = max(0, SHEET_NAME_MAX_LENGTH - len(time_suffix) - len(counter_suffix))
        name = f"{session.title[:title_budget]}{time_suffix}{counter_suffix}"
        sanitized = sanitize_sheet_name(name)
        if sanitized.casefold() not in used:
            used.add(sanitized.casefold())
            return sanitized
        counter += 1


def _dietary_summary(registration: Registration) -> str:
    """Format dietary requirements as a short string.

    :param registration: The registration instance.
    :returns: Human-readable dietary summary, or empty string.
    """
    dietary = registration.dietary_requirements
    parts: list[str] = []

    if dietary.diet != "normal":
        parts.append(dietary.diet.capitalize())
    if dietary.other:
        parts.append(dietary.other)

    return ", ".join(parts)


def _status_label(registration: Registration) -> str:
    """Return a human-readable status label.

    :param registration: The registration instance.
    :returns: Status string: Confirmed, Waitlisted, or Pending.
    """
    if registration.is_waitlisted:
        return "Waitlisted"
    if registration.is_confirmed:
        return "Confirmed"
    return "Pending"


def _registration_row(registration: Registration, session_names: list[str] | None = None) -> list[Any]:
    """Build a row of data for a registration.

    :param registration: The registration instance.
    :param session_names: Optional list of session names to include as columns.
    :returns: List of cell values.
    """
    row: list[Any] = [
        registration.name,
        registration.email,
        registration.affiliation,
        _status_label(registration),
        _dietary_summary(registration),
        timezone.localtime(registration.created_at).strftime("%Y-%m-%d %H:%M"),
    ]

    if session_names is not None:
        registered_sessions = {s.title for s in registration.sessions.all()}
        for name in session_names:
            row.append("Yes" if name in registered_sessions else "")

    return row


class _EventReport(ExcelReport):
    """Base class for reports scoped to a single event."""

    filename_suffix: str

    def __init__(self, event: Event) -> None:
        self.event = event

    def get_filename(self) -> str:
        """Return filename based on the event title.

        :returns: Sanitized filename stem.
        """
        slug = self.event.title.lower().replace(" ", "-")[:40]
        return f"{slug}-{self.filename_suffix}"


class EventRegistrationsReport(_EventReport):
    """Excel report with all registrations for an event.

    Produces a single sheet with registrant details and, when the
    event has sessions, additional columns showing per-session attendance.
    """

    filename_suffix = "registrations"

    def get_sheets(self) -> list[ExcelSheet]:
        """Build the registrations sheet.

        :returns: List containing one ExcelSheet.
        """
        registrations = (
            self.event.registrations.select_related("event").prefetch_related("sessions").order_by("created_at")
        )

        sessions = list(self.event.sessions.order_by("start_at"))
        session_names = [s.title for s in sessions] if sessions else None

        headers = ["Name", "Email", "Affiliation", "Status", "Dietary", "Registered at"]
        if session_names:
            headers.extend(session_names)

        rows = [_registration_row(reg, session_names) for reg in registrations]

        return [ExcelSheet(name="Registrations", headers=headers, rows=rows)]


class EventSessionsReport(_EventReport):
    """Excel report with per-session attendance details.

    Produces one sheet per session listing the registrants who
    opted into that session.
    """

    filename_suffix = "sessions"

    def _build_session_sheet(self, session: Session, name: str) -> ExcelSheet:
        """Build a sheet for a single session.

        :param session: The session instance.
        :param name: Pre-computed unique sheet name.
        :returns: ExcelSheet with registrant data for this session.
        """
        registrations = sorted(session.registrations.all(), key=lambda registration: registration.created_at)

        headers = ["Name", "Email", "Affiliation", "Status", "Dietary"]
        rows = [
            [
                reg.name,
                reg.email,
                reg.affiliation,
                _status_label(reg),
                _dietary_summary(reg),
            ]
            for reg in registrations
        ]

        return ExcelSheet(name=name, headers=headers, rows=rows)

    def get_sheets(self) -> list[ExcelSheet]:
        """Build one sheet per session.

        :returns: List of ExcelSheet instances, one per session.
        """
        sessions = self.event.sessions.prefetch_related("registrations").order_by("start_at")
        used: set[str] = set()
        return [self._build_session_sheet(session, _session_sheet_name(session, used)) for session in sessions]


class EventFullReport(_EventReport):
    """Combined report with registrations overview and per-session sheets.

    Merges the output of :class:`EventRegistrationsReport` and
    :class:`EventSessionsReport` into a single workbook.
    """

    filename_suffix = "full-report"

    def get_sheets(self) -> list[ExcelSheet]:
        """Combine registration overview and per-session sheets.

        :returns: List of ExcelSheet instances.
        """
        registrations_report = EventRegistrationsReport(self.event)
        sessions_report = EventSessionsReport(self.event)
        return registrations_report.get_sheets() + sessions_report.get_sheets()
