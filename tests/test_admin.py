"""Smoke tests for the Unfold-based Django admin: pages render without template errors."""

from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from django.conf import settings
from django.contrib import admin
from django.core import mail
from django.test import RequestFactory
from django.utils import timezone
from openpyxl import load_workbook

from reveng_ai.models import Event, Registration, Session
from reveng_ai.site.admin.dashboard import dashboard_callback
from reveng_ai.site.admin.events import EventForm, SessionInline
from tests import (
    EmailTemplateFactory,
    EventFactory,
    FolderFactory,
    PlaceFactory,
    PostFactory,
    RegistrationFactory,
    SessionFactory,
    UserFactory,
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

    def test_session_file_inline_exposes_visibility_and_groups(self, admin_client):
        event = EventFactory.create()
        SessionFactory.create(event=event)

        response = admin_client.get(f"/admin/reveng_ai/event/{event.pk}/change/")

        assert response.status_code == 200
        assert b"is_public" in response.content
        assert b"allowed_groups" in response.content

    def test_dashboard_counts_events_by_end_date(self):
        today = timezone.localdate()
        event = EventFactory.create(
            title="In Progress",
            start_date=today - timedelta(days=1),
            end_date=today + timedelta(days=1),
        )
        RegistrationFactory.create(event=event, is_confirmed=False)
        past = EventFactory.create(
            title="Past Event",
            start_date=today - timedelta(days=10),
            end_date=today - timedelta(days=9),
        )
        RegistrationFactory.create(event=past, is_confirmed=False)
        PostFactory.create(is_published=False)

        context = dashboard_callback(RequestFactory().get("/"), {})

        assert context["kpi_upcoming_events"] == 1
        assert context["kpi_pending_registrations"] == 1
        assert context["kpi_draft_posts"] == 1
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
            follow=True,
        )

        assert response.status_code == 200
        assert len(mail.outbox) == 1
        assert registration.email in mail.outbox[0].to
        assert b"Documents notification queued for 1 participant(s)." in response.content

    def test_notify_with_no_confirmed_participants_warns(self, admin_client):
        event = EventFactory.create()

        response = admin_client.post(
            "/admin/reveng_ai/event/",
            {
                "action": "notify_documents_available_action",
                "_selected_action": [str(event.pk)],
                "index": "0",
            },
            follow=True,
        )

        assert response.status_code == 200
        assert b"No confirmed participants to notify." in response.content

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

    def test_registration_change_form_exposes_sessions(self, admin_client):
        event = EventFactory.create()
        session = SessionFactory.create(event=event, title="Members Session")
        registration = RegistrationFactory.create(event=event)
        registration.sessions.add(session)

        response = admin_client.get(f"/admin/reveng_ai/registration/{registration.pk}/change/")

        body = response.content.decode()
        assert response.status_code == 200
        assert 'name="sessions"' in body
        assert session.title in body

    def test_moving_registration_to_full_event_waitlists_and_saves_sessions(self, admin_client):
        old_event = EventFactory.create()
        old_session = SessionFactory.create(event=old_event)
        registration = RegistrationFactory.create(event=old_event)
        registration.sessions.add(old_session)

        new_event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=new_event, is_confirmed=True)
        new_session = SessionFactory.create(event=new_event)

        response = admin_client.post(
            f"/admin/reveng_ai/registration/{registration.pk}/change/",
            {
                "event": new_event.pk,
                "sessions": [new_session.pk],
                "name": registration.name,
                "email": registration.email,
                "affiliation": registration.affiliation,
                "is_confirmed": "on",
                "dietary_diet": "normal",
                "dietary_other": "",
                "_save": "Save",
            },
        )

        assert response.status_code == 302
        registration.refresh_from_db()
        assert registration.event == new_event
        assert set(registration.sessions.all()) == {new_session}
        assert registration.has_spot is False

    def test_moving_registration_rejects_sessions_from_previous_event(self, admin_client):
        old_event = EventFactory.create()
        old_session = SessionFactory.create(event=old_event)
        registration = RegistrationFactory.create(event=old_event)
        registration.sessions.add(old_session)
        new_event = EventFactory.create()

        response = admin_client.post(
            f"/admin/reveng_ai/registration/{registration.pk}/change/",
            {
                "event": new_event.pk,
                "sessions": [old_session.pk],
                "name": registration.name,
                "email": registration.email,
                "affiliation": registration.affiliation,
                "is_confirmed": "on",
                "dietary_diet": "normal",
                "dietary_other": "",
                "_save": "Save",
            },
        )

        assert response.status_code == 200
        registration.refresh_from_db()
        assert registration.event == old_event

    def test_registration_move_with_invalid_event_id_does_not_crash(self, admin_client):
        event = EventFactory.create()
        registration = RegistrationFactory.create(event=event)

        response = admin_client.post(
            f"/admin/reveng_ai/registration/{registration.pk}/change/",
            {
                "event": "not-an-event-id",
                "name": registration.name,
                "email": registration.email,
                "affiliation": registration.affiliation,
                "is_confirmed": "on",
                "dietary_diet": "normal",
                "dietary_other": "",
                "_save": "Save",
            },
        )

        assert response.status_code == 200
        registration.refresh_from_db()
        assert registration.event == event

    def test_moving_registration_promotes_old_event_waitlist(self, admin_client, django_capture_on_commit_callbacks):
        old_event = EventFactory.create(max_participants=1)
        registration = RegistrationFactory.create(event=old_event, is_confirmed=True)
        waitlisted = RegistrationFactory.create(event=old_event, is_confirmed=True)
        assert waitlisted.has_spot is False

        new_event = EventFactory.create()

        with django_capture_on_commit_callbacks(execute=True):
            response = admin_client.post(
                f"/admin/reveng_ai/registration/{registration.pk}/change/",
                {
                    "event": new_event.pk,
                    "name": registration.name,
                    "email": registration.email,
                    "affiliation": registration.affiliation,
                    "is_confirmed": "on",
                    "dietary_diet": "normal",
                    "dietary_other": "",
                    "_save": "Save",
                },
            )

        assert response.status_code == 302
        registration.refresh_from_db()
        assert registration.event == new_event
        assert not old_event.registrations.filter(pk=registration.pk, has_spot=True).exists()
        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is True

    def test_moving_registration_to_free_event_keeps_spot(self, admin_client):
        old_event = EventFactory.create()
        registration = RegistrationFactory.create(event=old_event, is_confirmed=True)
        new_event = EventFactory.create(max_participants=2)

        response = admin_client.post(
            f"/admin/reveng_ai/registration/{registration.pk}/change/",
            {
                "event": new_event.pk,
                "name": registration.name,
                "email": registration.email,
                "affiliation": registration.affiliation,
                "is_confirmed": "on",
                "dietary_diet": "normal",
                "dietary_other": "",
                "_save": "Save",
            },
        )

        assert response.status_code == 302
        registration.refresh_from_db()
        assert registration.event == new_event
        assert registration.has_spot is True

    def test_moving_registration_adds_required_sessions(self, admin_client):
        old_event = EventFactory.create()
        registration = RegistrationFactory.create(event=old_event)
        new_event = EventFactory.create()
        required = SessionFactory.create(event=new_event, visibility=Session.Visibility.REQUIRED)

        response = admin_client.post(
            f"/admin/reveng_ai/registration/{registration.pk}/change/",
            {
                "event": new_event.pk,
                "name": registration.name,
                "email": registration.email,
                "affiliation": registration.affiliation,
                "is_confirmed": "on",
                "dietary_diet": "normal",
                "dietary_other": "",
                "_save": "Save",
            },
        )

        assert response.status_code == 302
        registration.refresh_from_db()
        assert required in registration.sessions.all()

    def test_registration_changelist_search_filters_by_name_email_and_affiliation(self, admin_client):
        event = EventFactory.create()
        alice = RegistrationFactory.create(
            event=event, name="Alice Smith", email="alice@example.com", affiliation="MIT"
        )
        bob = RegistrationFactory.create(event=event, name="Bob Jones", email="bob@example.com", affiliation="EPFL")

        for query in ("Alice", "alice@example.com", "MIT"):
            response = admin_client.get("/admin/reveng_ai/registration/", {"q": query})
            body = response.content.decode()
            assert alice.name in body
            assert bob.name not in body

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

    def test_event_form_rejects_sessions_outside_edited_event_dates(self):
        event = EventFactory.create(start_date=date(2026, 5, 1), end_date=date(2026, 5, 5))
        event.end_date = date(2026, 5, 3)
        request = RequestFactory().get("/")
        request.user = UserFactory.create(is_staff=True, is_superuser=True)
        formset_class = SessionInline(Event, admin.site).get_formset(request, event)
        formset = formset_class(
            data={
                "sessions-TOTAL_FORMS": "1",
                "sessions-INITIAL_FORMS": "0",
                "sessions-MIN_NUM_FORMS": "0",
                "sessions-MAX_NUM_FORMS": "1000",
                "sessions-0-title": "Late Session",
                "sessions-0-start_at": "2026-05-04 09:00:00",
                "sessions-0-end_at": "2026-05-04 11:00:00",
                "sessions-0-visibility": "required",
                "sessions-0-program": "",
            },
            instance=event,
            prefix="sessions",
        )

        assert formset.is_valid() is False
        assert "start_at" in formset.forms[0].errors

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

    def test_export_sessions_action_without_sessions_warns(self, admin_client):
        event = EventFactory.create()
        RegistrationFactory.create(event=event, name="Test User")

        response = admin_client.get(f"/admin/reveng_ai/event/{event.pk}/export_sessions_action/", follow=True)

        assert response.status_code == 200
        assert b"No sessions to export" in response.content

    def test_export_action_redirects_when_nothing_to_export(self, admin_client):
        event = EventFactory.create()

        response = admin_client.get(f"/admin/reveng_ai/event/{event.pk}/export_registrations_action/", follow=True)

        assert response.status_code == 200
        assert response.redirect_chain[-1][0] == f"/admin/reveng_ai/event/{event.pk}/change/"
        assert b"No registrations to export" in response.content

    def test_registration_admin_disallows_bulk_delete(self):
        model_admin = admin.site._registry[Registration]
        request = RequestFactory().get("/")
        request.user = SimpleNamespace(has_perm=lambda *_: True)

        actions = model_admin.get_actions(request)

        assert "delete_selected" not in actions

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
    """Tests for the admin event form's fee packing and waitlist promotion."""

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

    def test_increasing_max_participants_promotes_waitlisted(self, email_templates, django_capture_on_commit_callbacks):
        event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=True)
        waitlisted = RegistrationFactory.create(event=event, is_confirmed=True)
        assert waitlisted.has_spot is False

        form = EventForm(
            data={
                "type": event.type,
                "title": event.title,
                "start_date": event.start_date.isoformat(),
                "end_date": event.end_date.isoformat(),
                "max_participants": 2,
                "fee_regular": 0,
                "fee_student": 0,
                "fee_currency": "EUR",
            },
            instance=event,
        )

        assert form.is_valid(), form.errors
        model_admin = admin.site._registry[Event]
        request = RequestFactory().post("/")
        instance = form.save(commit=False)
        model_admin.save_model(request, instance, form, change=True)

        with django_capture_on_commit_callbacks(execute=True):
            model_admin.save_related(request, form, [], True)

        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is True
        assert waitlisted.email in mail.outbox[-1].to

    def test_setting_unlimited_participants_promotes_waitlisted(
        self, email_templates, django_capture_on_commit_callbacks
    ):
        event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=True)
        waitlisted = RegistrationFactory.create(event=event, is_confirmed=True)

        form = EventForm(
            data={
                "type": event.type,
                "title": event.title,
                "start_date": event.start_date.isoformat(),
                "end_date": event.end_date.isoformat(),
                "max_participants": 0,
                "fee_regular": 0,
                "fee_student": 0,
                "fee_currency": "EUR",
            },
            instance=event,
        )

        assert form.is_valid(), form.errors
        model_admin = admin.site._registry[Event]
        request = RequestFactory().post("/")
        instance = form.save(commit=False)
        model_admin.save_model(request, instance, form, change=True)

        with django_capture_on_commit_callbacks(execute=True):
            model_admin.save_related(request, form, [], True)

        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is True

    def test_admin_change_form_promotes_waitlisted_when_limit_increases(self, admin_client):
        event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=True)
        waitlisted = RegistrationFactory.create(event=event, is_confirmed=True)

        response = admin_client.post(
            f"/admin/reveng_ai/event/{event.pk}/change/",
            {
                "type": event.type,
                "title": event.title,
                "start_date": event.start_date.isoformat(),
                "end_date": event.end_date.isoformat(),
                "max_participants": 2,
                "fee_regular": 0,
                "fee_student": 0,
                "fee_currency": "EUR",
                "sessions-TOTAL_FORMS": "0",
                "sessions-INITIAL_FORMS": "0",
                "sessions-MIN_NUM_FORMS": "0",
                "sessions-MAX_NUM_FORMS": "1000",
                "_save": "Save",
            },
        )

        assert response.status_code == 302
        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is True

    def test_growing_from_unlimited_does_not_promote(self, admin_client):
        event = EventFactory.create(max_participants=0)
        waitlisted = RegistrationFactory.create(event=event, has_spot=False)

        response = admin_client.post(
            f"/admin/reveng_ai/event/{event.pk}/change/",
            {
                "type": event.type,
                "title": event.title,
                "start_date": event.start_date.isoformat(),
                "end_date": event.end_date.isoformat(),
                "max_participants": 2,
                "fee_regular": 0,
                "fee_student": 0,
                "fee_currency": "EUR",
                "sessions-TOTAL_FORMS": "0",
                "sessions-INITIAL_FORMS": "0",
                "sessions-MIN_NUM_FORMS": "0",
                "sessions-MAX_NUM_FORMS": "1000",
                "_save": "Save",
            },
        )

        assert response.status_code == 302
        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is False

    def test_promote_waitlisted_admin_action(self, admin_client, django_capture_on_commit_callbacks):
        event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=True)
        waitlisted = RegistrationFactory.create(event=event, is_confirmed=True)
        Event.objects.filter(pk=event.pk).update(max_participants=2)
        url = f"/admin/reveng_ai/event/{event.pk}/promote_waitlisted_action/"

        dialog = admin_client.get(url)
        assert dialog.status_code == 200
        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is False

        with django_capture_on_commit_callbacks(execute=True):
            response = admin_client.post(url, {"_form_submitted": "True"})

        assert response.status_code == 302
        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is True

    def test_promote_waitlisted_action_requires_change_permission(self, client):
        event = EventFactory.create(max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=True)
        RegistrationFactory.create(event=event, is_confirmed=True)
        user = UserFactory.create(email="staff@example.com", is_staff=True)
        client.force_login(user)

        response = client.post(
            f"/admin/reveng_ai/event/{event.pk}/promote_waitlisted_action/", {"_form_submitted": "True"}
        )

        assert response.status_code == 403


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
