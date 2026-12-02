"""Smoke tests for the Unfold-based Django admin: pages render without template errors."""

from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from unittest.mock import patch

import pytest
from django.conf import settings
from django.core import mail
from django.test import RequestFactory
from django.utils import timezone
from openpyxl import load_workbook

from reveng_ai.site.admin.dashboard import dashboard_callback
from reveng_ai.site.admin.events import EventForm
from tests import (
    EmailTemplateFactory,
    EventFactory,
    FolderFactory,
    PlaceFactory,
    PostFactory,
    RegistrationFactory,
    SessionFactory,
)


@pytest.mark.django_db
class TestAdminSmoke:
    """Behavioural smoke tests catching admin template/config errors that unit tests miss."""

    def test_dashboard_renders(self, admin_client):
        response = admin_client.get("/admin/")
        assert response.status_code == 200

    def test_event_change_form_renders_with_registrations_button(self, admin_client):
        event = EventFactory.create()

        response = admin_client.get(f"/admin/reveng_ai/event/{event.pk}/change/")

        assert response.status_code == 200
        assert b"Registrations" in response.content
        assert b"Notify" in response.content
        assert b"Documents available" in response.content

    def test_event_change_form_exposes_fee_currency(self, admin_client):
        event = EventFactory.create()

        response = admin_client.get(f"/admin/reveng_ai/event/{event.pk}/change/")

        assert response.status_code == 200
        assert b'name="fee_currency"' in response.content

    def test_dashboard_counts_events_by_end_date(self):
        today = timezone.localdate()
        event = EventFactory.create(
            title="In Progress",
            start_date=today - timedelta(days=1),
            end_date=today + timedelta(days=1),
        )
        RegistrationFactory.create(event=event, is_confirmed=False)

        context = dashboard_callback(RequestFactory().get("/"), {})

        assert context["kpi_upcoming_events"] == 1
        assert context["kpi_pending_registrations"] == 1
        assert any("In Progress" in row[0]["content"] for row in context["upcoming_events_table"]["rows"])

    def test_event_admin_tabs_filter_by_end_date(self):
        tabs = {item["title"]: item for item in settings.UNFOLD["TABS"][0]["items"]}

        with patch("django.utils.timezone.localdate", return_value=date(2026, 6, 2)):
            assert "end_date__gte=2026-06-02" in tabs["Upcoming"]["link"](None)
            assert "end_date__lt=2026-06-02" in tabs["Past"]["link"](None)

    def test_event_change_form_is_multipart(self, admin_client):
        """Guard multipart encoding for FileFields nested under SessionInline -> SessionFileInline.

        Unfold used to only inspect direct inlines, rendering the event
        change form without ``enctype="multipart/form-data"`` and silently
        dropping any file the user attaches to a session. Fixed upstream in
        django-unfold (#1960, #2319); this test guards against regressions
        in future Unfold upgrades.
        """
        event = EventFactory.create()

        response = admin_client.get(f"/admin/reveng_ai/event/{event.pk}/change/")

        assert b'enctype="multipart/form-data"' in response.content

    def test_view_registrations_action_redirects_to_filtered_changelist(self, admin_client):
        event = EventFactory.create()
        registration = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)

        response = admin_client.get(f"/admin/reveng_ai/event/{event.pk}/view_registrations_action/")
        assert response.status_code == 302
        assert f"event__id__exact={event.pk}" in response.url

        response = admin_client.get(response.url)
        assert response.status_code == 200
        assert registration.email in response.content.decode()

    def test_notify_action_via_bulk_select_sends_email(self, admin_client, email_templates):
        """Guard against Unfold's ``dialog=`` wrapper breaking classic checkbox bulk actions.

        A dialog-decorated action renders a confirmation fragment instead of
        running when submitted through the classic multi-select "Run" button,
        since that flow never supplies the dialog's confirmation POST data.
        """
        event = EventFactory.create()
        registration = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)

        response = admin_client.post(
            "/admin/reveng_ai/event/",
            {
                "action": "notify_documents_available_action",
                "_selected_action": [str(event.pk)],
                "index": "0",
            },
        )

        assert response.status_code == 302
        assert len(mail.outbox) == 1
        assert registration.email in mail.outbox[0].to

    def test_notify_detail_action_requires_dialog_confirmation(self, admin_client, email_templates):
        """The header-button version, reachable from the Event change form."""
        event = EventFactory.create()
        registration = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)
        url = f"/admin/reveng_ai/event/{event.pk}/notify_documents_available_detail_action/"

        response = admin_client.get(url)
        assert response.status_code == 200
        assert len(mail.outbox) == 0

        response = admin_client.post(url, {"_form_submitted": "True"})
        assert response.status_code == 302
        assert response.url == f"/admin/reveng_ai/event/{event.pk}/change/"
        assert len(mail.outbox) == 1
        assert registration.email in mail.outbox[0].to

    def test_registration_changelist_links_to_event(self, admin_client):
        event = EventFactory.create()
        RegistrationFactory.create(event=event)

        response = admin_client.get("/admin/reveng_ai/registration/")

        assert response.status_code == 200
        assert f'href="/admin/reveng_ai/event/{event.pk}/change/"' in response.content.decode()

    def test_event_changelist_links_to_venue(self, admin_client):
        place = PlaceFactory.create()
        EventFactory.create(place=place)

        response = admin_client.get("/admin/reveng_ai/event/")

        assert response.status_code == 200
        assert f'href="/admin/reveng_ai/place/{place.pk}/change/"' in response.content.decode()

    def test_registration_change_form_uses_shared_diet_choices(self, admin_client):
        registration = RegistrationFactory.create()

        response = admin_client.get(f"/admin/reveng_ai/registration/{registration.pk}/change/")

        assert response.status_code == 200
        assert b"No preference" in response.content

    @pytest.mark.parametrize(
        ("action_name", "expected_sheets"),
        [
            ("export_registrations_action", ["Registrations"]),
            ("export_sessions_action", ["Morning Session (0900–1100)"]),
            ("export_full_action", ["Registrations", "Morning Session (0900–1100)"]),
        ],
    )
    def test_export_actions_return_excel(self, admin_client, action_name, expected_sheets):
        event = EventFactory.create()
        registration = RegistrationFactory.create(event=event, name="Test User")
        start_at = datetime(2026, 1, 15, 8, 0, tzinfo=UTC)
        session = SessionFactory.create(
            event=event, title="Morning Session", start_at=start_at, end_at=start_at + timedelta(hours=2)
        )
        registration.sessions.add(session)

        response = admin_client.get(f"/admin/reveng_ai/event/{event.pk}/{action_name}/")

        assert response.status_code == 200
        assert response["Content-Type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        sheetnames = load_workbook(BytesIO(response.content)).sheetnames
        assert sheetnames == expected_sheets

    def test_export_actions_require_staff(self, client):
        event = EventFactory.create()

        response = client.get(f"/admin/reveng_ai/event/{event.pk}/export_registrations_action/")

        assert response.status_code == 302

    def test_export_action_404_for_unknown_event(self, admin_client):
        response = admin_client.get("/admin/reveng_ai/event/99999/export_registrations_action/")

        assert response.status_code == 404

    def test_export_action_redirects_when_nothing_to_export(self, admin_client):
        event = EventFactory.create()

        response = admin_client.get(f"/admin/reveng_ai/event/{event.pk}/export_registrations_action/")

        assert response.status_code == 302
        assert response.url == f"/admin/reveng_ai/event/{event.pk}/change/"

    def test_post_change_form_renders_with_sortable_file_inline(self, admin_client):
        post = PostFactory.create()

        response = admin_client.get(f"/admin/reveng_ai/post/{post.pk}/change/")

        assert response.status_code == 200

    def test_folder_change_form_renders_with_file_inline(self, admin_client):
        folder = FolderFactory.create()

        response = admin_client.get(f"/admin/reveng_ai/folder/{folder.pk}/change/")

        assert response.status_code == 200
        assert b"reveng_ai-file-content_type-object_id-TOTAL_FORMS" in response.content

    def test_email_template_change_form_has_no_markdown_preview(self, admin_client):
        email_template = EmailTemplateFactory.create()

        response = admin_client.get(f"/admin/reveng_ai/emailtemplate/{email_template.pk}/change/")

        assert response.status_code == 200
        assert b"md-preview" not in response.content

    def test_event_changelist_shows_computed_registration_status(self, admin_client):
        """The list shows the real, deadline-aware status, not just the raw is_open toggle."""
        today = timezone.localdate()
        still_open = EventFactory.create(
            is_open=True,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=6),
            registration_deadline=None,
        )
        closed_by_end_date = EventFactory.create(
            is_open=True,
            start_date=today - timedelta(days=10),
            end_date=today - timedelta(days=9),
            registration_deadline=None,
        )
        closed_by_deadline = EventFactory.create(
            is_open=True,
            start_date=today + timedelta(days=5),
            end_date=today + timedelta(days=6),
            registration_deadline=timezone.now() - timedelta(hours=1),
        )
        assert still_open.is_registration_open is True
        assert closed_by_end_date.is_registration_open is False
        assert closed_by_deadline.is_registration_open is False

        response = admin_client.get("/admin/reveng_ai/event/")

        body = response.content.decode()

        def status_near(title: str) -> str:
            start = body.find("field-registration_open_display", body.find(title))
            return body[start : start + 600]

        assert 'title="True"' in status_near(still_open.title)
        assert 'title="False"' in status_near(closed_by_end_date.title)
        assert 'title="False"' in status_near(closed_by_deadline.title)


@pytest.mark.django_db
class TestEventForm:
    """Tests for the admin event form's fee packing."""

    def test_form_packs_the_submitted_currency(self):
        event = EventFactory.create()
        form = EventForm(
            data={
                "type": event.type,
                "title": event.title,
                "start_date": event.start_date.isoformat(),
                "end_date": event.end_date.isoformat(),
                "max_participants": event.max_participants,
                "fee_regular": 50,
                "fee_student": 25,
                "fee_currency": "USD",
            },
            instance=event,
        )

        assert form.is_valid(), form.errors
        form.save()
        event.refresh_from_db()

        assert event.fees.currency == "USD"


@pytest.mark.django_db
class TestAdminLinkEscaping:
    """Staff-entered titles and venue names stay escaped in admin links."""

    def test_event_venue_registration_and_dashboard_links_escape_html(self, admin_client):
        payload = '<script>alert("xss")</script>'
        place = PlaceFactory.create(name=payload, city="")
        event = EventFactory.create(title=payload, place=place)
        RegistrationFactory.create(event=event)

        event_changelist = admin_client.get("/admin/reveng_ai/event/")
        dashboard = admin_client.get("/admin/")
        registration_changelist = admin_client.get("/admin/reveng_ai/registration/")

        for response in (event_changelist, dashboard, registration_changelist):
            assert response.status_code == 200
            assert b"<script>alert" not in response.content
            assert b"&lt;script&gt;alert" in response.content

        assert f'href="/admin/reveng_ai/place/{place.pk}/change/"'.encode() in event_changelist.content
        assert f'href="/admin/reveng_ai/event/{event.pk}/change/"'.encode() in dashboard.content


@pytest.mark.django_db
class TestChangelistTabs:
    """Tests for the UNFOLD["TABS"] shortcut filters configured in settings/base.py."""

    def test_event_upcoming_tab_includes_event_in_progress(self, admin_client):
        today = timezone.localdate()
        in_progress = EventFactory.create(
            title="In Progress",
            start_date=today - timedelta(days=1),
            end_date=today + timedelta(days=1),
        )
        past = EventFactory.create(
            title="Past Event",
            start_date=today - timedelta(days=3),
            end_date=today - timedelta(days=2),
        )

        response = admin_client.get("/admin/reveng_ai/event/", {"end_date__gte": today.isoformat()})

        body = response.content.decode()
        assert in_progress.title in body
        assert past.title not in body

    def test_event_past_tab_excludes_event_in_progress(self, admin_client):
        today = timezone.localdate()
        in_progress = EventFactory.create(
            title="In Progress",
            start_date=today - timedelta(days=1),
            end_date=today + timedelta(days=1),
        )
        past = EventFactory.create(
            title="Past Event",
            start_date=today - timedelta(days=3),
            end_date=today - timedelta(days=2),
        )

        response = admin_client.get("/admin/reveng_ai/event/", {"end_date__lt": today.isoformat()})

        body = response.content.decode()
        assert past.title in body
        assert in_progress.title not in body

    def test_registration_confirmed_tab_preserves_event_filter(self, admin_client):
        event = EventFactory.create()
        confirmed = RegistrationFactory.create(event=event, is_confirmed=True, name="Confirmed Person")
        pending = RegistrationFactory.create(event=event, is_confirmed=False, name="Pending Person")
        other_event_confirmed = RegistrationFactory.create(is_confirmed=True, name="Other Event Person")

        response = admin_client.get(
            "/admin/reveng_ai/registration/",
            {"event__id__exact": str(event.pk), "is_confirmed__exact": "1"},
        )

        body = response.content.decode()
        assert confirmed.name in body
        assert pending.name not in body
        assert other_event_confirmed.name not in body
