"""Tests for Excel report generation and admin exports."""

from datetime import UTC, datetime, timedelta
from io import BytesIO

import pytest
from django.test import Client
from django.urls import reverse
from openpyxl import load_workbook

from reveng_ai.models import Registration, Session
from reveng_ai.services.excel import ExcelSheet, build_workbook
from reveng_ai.services.reports.events import EventFullReport, EventRegistrationsReport, EventSessionsReport
from tests import EventFactory, RegistrationFactory, SessionFactory


class TestExcelUtilities:
    """Tests for the base Excel workbook builder."""

    def test_build_workbook_single_sheet(self):
        sheet = ExcelSheet(name="Test", headers=["A", "B"], rows=[["1", "2"]])
        wb = build_workbook([sheet])
        ws = wb.active
        assert ws.title == "Test"
        assert ws.cell(row=1, column=1).value == "A"
        assert ws.cell(row=2, column=1).value == "1"

    def test_build_workbook_multiple_sheets(self):
        sheets = [
            ExcelSheet(name="First", headers=["X"], rows=[]),
            ExcelSheet(name="Second", headers=["Y"], rows=[]),
        ]
        wb = build_workbook(sheets)
        assert len(wb.sheetnames) == 2
        assert wb.sheetnames == ["First", "Second"]

    def test_sanitize_sheet_name_removes_colons(self):
        sheet = ExcelSheet(name="Session (09:00–11:00)", headers=["A"], rows=[])
        wb = build_workbook([sheet])
        assert ":" not in wb.active.title

    def test_sanitize_sheet_name_truncates_to_31_chars(self):
        long_name = "A" * 50
        sheet = ExcelSheet(name=long_name, headers=["A"], rows=[])
        wb = build_workbook([sheet])
        assert len(wb.active.title) == 31

    def test_auto_filter_applied(self):
        sheet = ExcelSheet(name="Test", headers=["A", "B"], rows=[["1", "2"]])
        wb = build_workbook([sheet])
        assert wb.active.auto_filter.ref is not None


@pytest.mark.django_db
class TestEventRegistrationsReport:
    """Tests for the registrations Excel report."""

    def test_report_single_sheet(self):
        event = EventFactory.create(title="Test Event")
        RegistrationFactory.create(event=event, name="Alice", email="alice@example.com", is_confirmed=True)

        report = EventRegistrationsReport(event)
        sheets = report.get_sheets()
        assert len(sheets) == 1
        assert sheets[0].name == "Registrations"

    def test_report_contains_registrant_data(self):
        event = EventFactory.create()
        RegistrationFactory.create(event=event, name="Bob", email="bob@example.com", affiliation="MIT")

        sheets = EventRegistrationsReport(event).get_sheets()
        row = sheets[0].rows[0]
        assert row[0] == "Bob"
        assert row[1] == "bob@example.com"
        assert row[2] == "MIT"

    def test_report_includes_session_columns(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Workshop A")
        reg = RegistrationFactory.create(event=event)
        reg.sessions.add(session)

        sheets = EventRegistrationsReport(event).get_sheets()
        headers = sheets[0].headers
        row = sheets[0].rows[0]

        assert "Workshop A" in headers
        assert row[headers.index("Workshop A")] == "Yes"

    def test_report_filename(self):
        event = EventFactory.create(title="My Event")
        assert EventRegistrationsReport(event).get_filename() == "my-event-registrations"

    def test_report_to_response(self):
        event = EventFactory.create()
        RegistrationFactory.create(event=event)
        response = EventRegistrationsReport(event).to_response()
        assert response["Content-Type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        assert "attachment" in response["Content-Disposition"]

        wb = load_workbook(BytesIO(response.content))
        assert wb.sheetnames == ["Registrations"]

    def test_report_status_labels(self):
        event = EventFactory.create(max_participants=10)
        RegistrationFactory.create(event=event, is_confirmed=True)
        RegistrationFactory.create(event=event, is_confirmed=False)

        full_event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=full_event, is_confirmed=True)
        RegistrationFactory.create(event=full_event, is_confirmed=True)

        confirmed_sheets = EventRegistrationsReport(event).get_sheets()
        statuses = [row[3] for row in confirmed_sheets[0].rows]
        assert "Confirmed" in statuses
        assert "Pending" in statuses

        waitlisted_sheets = EventRegistrationsReport(full_event).get_sheets()
        statuses = [row[3] for row in waitlisted_sheets[0].rows]
        assert "Waitlisted" in statuses

    def test_report_dietary_summary(self):
        event = EventFactory.create()
        RegistrationFactory.create(event=event, dietary={"diet": "vegetarian", "other": "nut allergy"})

        sheets = EventRegistrationsReport(event).get_sheets()
        assert sheets[0].rows[0][4] == "Vegetarian, nut allergy"

    @pytest.mark.parametrize(
        ("created_at", "expected"),
        [
            (datetime(2026, 1, 15, 8, 0, tzinfo=UTC), "2026-01-15 09:00"),
            (datetime(2026, 7, 15, 8, 0, tzinfo=UTC), "2026-07-15 10:00"),
        ],
    )
    def test_registered_at_uses_brussels_time(self, created_at, expected):
        event = EventFactory.create()
        registration = RegistrationFactory.create(event=event)
        Registration.objects.filter(pk=registration.pk).update(created_at=created_at)

        sheets = EventRegistrationsReport(event).get_sheets()

        assert sheets[0].rows[0][5] == expected


@pytest.mark.django_db
class TestEventSessionsReport:
    """Tests for the per-session Excel report."""

    def test_one_sheet_per_session(self):
        event = EventFactory.create()
        SessionFactory.create(event=event, title="Morning")
        SessionFactory.create(event=event, title="Afternoon")

        sheets = EventSessionsReport(event).get_sheets()
        assert len(sheets) == 2

    def test_session_sheet_contains_registrants(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Workshop")
        reg = RegistrationFactory.create(event=event, name="Carol")
        reg.sessions.add(session)

        sheets = EventSessionsReport(event).get_sheets()
        assert len(sheets[0].rows) == 1
        assert sheets[0].rows[0][0] == "Carol"

    def test_session_filename(self):
        event = EventFactory.create(title="Big Conference")
        assert EventSessionsReport(event).get_filename() == "big-conference-sessions"

    @pytest.mark.parametrize(
        ("start_at", "expected"),
        [
            (datetime(2026, 1, 15, 8, 0, tzinfo=UTC), "Morning (0900–1100)"),
            (datetime(2026, 7, 15, 8, 0, tzinfo=UTC), "Morning (1000–1200)"),
        ],
    )
    def test_session_sheet_name_uses_brussels_time(self, start_at, expected):
        event = EventFactory.create()
        SessionFactory.create(event=event, title="Morning", start_at=start_at, end_at=start_at + timedelta(hours=2))

        sheets = EventSessionsReport(event).get_sheets()

        assert sheets[0].name == expected

    def test_long_session_titles_keep_time_and_are_unique(self):
        event = EventFactory.create()
        start_at = datetime(2026, 1, 15, 8, 0, tzinfo=UTC)
        title = "A very long session title that does not fit in an Excel tab"
        for _ in range(2):
            SessionFactory.create(event=event, title=title, start_at=start_at, end_at=start_at + timedelta(hours=2))

        sheets = EventSessionsReport(event).get_sheets()
        names = [sheet.name for sheet in sheets]

        assert len(names) == 2
        assert len(set(names)) == 2
        assert all("0900–1100" in name for name in names)
        assert all(len(name) <= 31 for name in names)

        sheetnames = build_workbook(sheets).sheetnames
        assert len(set(sheetnames)) == 2
        assert all("0900–1100" in name for name in sheetnames)

    def test_sheet_names_are_case_insensitively_unique(self):
        event = EventFactory.create()
        start_at = datetime(2026, 1, 15, 8, 0, tzinfo=UTC)
        SessionFactory.create(event=event, title="Session", start_at=start_at, end_at=start_at + timedelta(hours=2))
        SessionFactory.create(event=event, title="session", start_at=start_at, end_at=start_at + timedelta(hours=2))

        sheetnames = build_workbook(EventSessionsReport(event).get_sheets()).sheetnames

        assert len(set(name.casefold() for name in sheetnames)) == 2

    def test_report_does_not_query_per_session(self, django_assert_num_queries):
        event = EventFactory.create()
        session_a = SessionFactory.create(event=event)
        session_b = SessionFactory.create(event=event)
        registration_a = RegistrationFactory.create(event=event)
        registration_a.sessions.add(session_a)
        registration_b = RegistrationFactory.create(event=event)
        registration_b.sessions.add(session_b)

        with django_assert_num_queries(2):
            sheets = EventSessionsReport(event).get_sheets()

        assert len(sheets) == 2


@pytest.mark.django_db
class TestEventFullReport:
    """Tests for the combined full report."""

    def test_combines_registrations_and_sessions(self):
        event = EventFactory.create()
        SessionFactory.create(event=event, title="Session 1")
        RegistrationFactory.create(event=event)

        sheets = EventFullReport(event).get_sheets()
        assert len(sheets) == 2
        assert sheets[0].name == "Registrations"

    def test_full_report_without_sessions_has_only_registrations_sheet(self):
        event = EventFactory.create()
        RegistrationFactory.create(event=event)

        sheets = EventFullReport(event).get_sheets()

        assert [sheet.name for sheet in sheets] == ["Registrations"]

    def test_full_report_filename(self):
        event = EventFactory.create(title="Demo Day")
        assert EventFullReport(event).get_filename() == "demo-day-full-report"


@pytest.mark.django_db
class TestManageFormSessionPersistence:
    """Tests for session pre-population on the manage page."""

    def test_optional_sessions_prefilled(self):
        event = EventFactory.create(is_open=True)
        optional = SessionFactory.create(event=event, visibility=Session.Visibility.OPTIONAL, title="Optional One")
        reg = RegistrationFactory.create(event=event, is_confirmed=True)
        reg.sessions.add(optional)

        client = Client()
        response = client.get(reverse("registration_manage", kwargs={"uuid": reg.uuid}))
        content = response.content.decode()

        assert response.status_code == 200
        # The checkbox must be present with the session's PK value and pre-checked
        assert f'value="{optional.pk}"' in content
        assert b"checked" in response.content

    def test_private_session_code_prefilled(self):
        event = EventFactory.create(is_open=True)
        private = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE, title="Secret")
        reg = RegistrationFactory.create(event=event, is_confirmed=True)
        reg.sessions.add(private)

        client = Client()
        response = client.get(reverse("registration_manage", kwargs={"uuid": reg.uuid}))
        content = response.content.decode()

        assert private.invite_code in content

    def test_private_session_removed_when_code_cleared(self):
        event = EventFactory.create(is_open=True)
        required = SessionFactory.create(event=event, visibility=Session.Visibility.REQUIRED)
        private = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE)
        reg = RegistrationFactory.create(event=event, is_confirmed=True)
        reg.sessions.add(required, private)

        client = Client()
        client.post(
            reverse("registration_manage", kwargs={"uuid": reg.uuid}),
            {
                "name": "Updated Name",
                "email": reg.email,
                "affiliation": reg.affiliation,
                f"invite_code_{private.pk}": "",
            },
        )

        reg.refresh_from_db()
        assert reg.name == "Updated Name"
        assert private not in reg.sessions.all()
        assert required in reg.sessions.all()

    def test_private_session_preserved_when_code_kept(self):
        event = EventFactory.create(is_open=True)
        required = SessionFactory.create(event=event, visibility=Session.Visibility.REQUIRED)
        private = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE)
        reg = RegistrationFactory.create(event=event, is_confirmed=True)
        reg.sessions.add(required, private)

        client = Client()
        client.post(
            reverse("registration_manage", kwargs={"uuid": reg.uuid}),
            {
                "name": "Updated Name",
                "email": reg.email,
                "affiliation": reg.affiliation,
                f"invite_code_{private.pk}": private.invite_code,
            },
        )

        reg.refresh_from_db()
        assert reg.name == "Updated Name"
        assert private in reg.sessions.all()
        assert required in reg.sessions.all()

    def test_new_private_session_added_on_update(self):
        event = EventFactory.create(is_open=True)
        private_a = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE)
        private_b = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE)
        reg = RegistrationFactory.create(event=event, is_confirmed=True)
        reg.sessions.add(private_a)

        client = Client()
        client.post(
            reverse("registration_manage", kwargs={"uuid": reg.uuid}),
            {
                "name": reg.name,
                "email": reg.email,
                "affiliation": reg.affiliation,
                f"invite_code_{private_a.pk}": private_a.invite_code,
                f"invite_code_{private_b.pk}": private_b.invite_code,
            },
        )

        reg.refresh_from_db()
        assert private_a in reg.sessions.all()
        assert private_b in reg.sessions.all()
