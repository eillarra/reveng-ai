"""Tests for the registration flow."""

import re
import time
from datetime import date, timedelta
from unittest.mock import patch

import pytest
from django.core import mail, signing
from django.core.cache import cache
from django.db import IntegrityError
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from reveng_ai.models import Registration, Session
from reveng_ai.models.event_registrations import EVENT_REGISTRATION_ACCESS_SALT, RESEND_CONFIRMATION_SALT
from reveng_ai.site.views.registration import RESEND_COOLDOWN_SECONDS
from tests import EventFactory, RegistrationFactory, SessionFactory


pytestmark = pytest.mark.usefixtures("email_templates")


def registration_payload(**overrides: object) -> dict[str, object]:
    """Build a registration POST payload with reusable defaults."""
    payload: dict[str, object] = {
        "name": "Jane Doe",
        "email": "jane@example.com",
        "affiliation": "Stanford",
    }
    payload.update(overrides)
    return payload


@pytest.mark.django_db
class TestRegistrationFlow:
    """Tests for the full registration workflow."""

    def _open_event(self):
        return EventFactory.create(is_open=True, max_participants=50)

    def _register_url(self, event):
        return reverse("registration_create", kwargs={"uuid": event.uuid})

    def test_registration_form_loads(self):
        event = self._open_event()
        client = Client()
        response = client.get(self._register_url(event))
        assert response.status_code == 200
        assert event.title.encode() in response.content

    def test_registration_form_404_for_unknown_event(self):
        response = Client().get(reverse("registration_create", kwargs={"uuid": "00000000-0000-0000-0000-000000000000"}))

        assert response.status_code == 404

    def test_registration_form_410_when_closed(self):
        event = EventFactory.create(is_open=False)
        client = Client()
        response = client.get(reverse("registration_create", kwargs={"uuid": event.uuid}))

        assert response.status_code == 410
        assert b"Registration is closed" in response.content
        assert reverse("event_list").encode() in response.content

    def test_registration_post_410_when_closed(self):
        event = EventFactory.create(is_open=False)
        client = Client()
        response = client.post(
            reverse("registration_create", kwargs={"uuid": event.uuid}),
            registration_payload(name="Eve", email="eve@example.com", affiliation="EPFL"),
        )
        assert response.status_code == 410
        assert Registration.objects.count() == 0

    def test_registration_form_410_after_deadline(self):
        event = EventFactory.create(is_open=True, registration_deadline=timezone.now() - timedelta(hours=1))
        client = Client()
        response = client.get(reverse("registration_create", kwargs={"uuid": event.uuid}))
        assert response.status_code == 410

    def test_registration_form_loads_before_deadline(self):
        event = EventFactory.create(is_open=True, registration_deadline=timezone.now() + timedelta(hours=24))
        client = Client()
        response = client.get(reverse("registration_create", kwargs={"uuid": event.uuid}))
        assert response.status_code == 200

    def test_registration_submission(self):
        event = self._open_event()
        client = Client()
        response = client.post(
            self._register_url(event),
            registration_payload(email="Jane.Doe@Example.COM"),
        )

        assert Registration.objects.count() == 1

        registration = Registration.objects.first()
        assert registration.name == "Jane Doe"
        assert registration.email == "jane.doe@example.com"
        assert registration.event == event
        assert registration.is_confirmed is False
        assert registration.dietary_requirements.diet == "normal"
        assert response.status_code == 302
        assert str(registration.uuid) in response.url

    def test_registration_sends_email(self):
        event = self._open_event()
        client = Client()
        client.post(
            self._register_url(event),
            registration_payload(),
        )

        assert len(mail.outbox) == 1
        email = mail.outbox[0]
        assert "jane@example.com" in email.to
        assert "confirmation" in email.subject.lower()

        registration = Registration.objects.first()
        assert str(registration.uuid) in email.body

    def test_registration_submission_handles_confirmation_email_failure(self):
        event = self._open_event()
        client = Client()

        with patch(
            "reveng_ai.site.views.registration.send_registration_confirmation",
            side_effect=RuntimeError("smtp down"),
        ):
            response = client.post(self._register_url(event), registration_payload())

        assert response.status_code == 302
        assert Registration.objects.count() == 1
        assert "sent=failed" in response.url
        page = client.get(response.url)
        assert b"We could not send the confirmation email." in page.content

    def test_registration_form_validation(self):
        event = self._open_event()
        client = Client()
        response = client.post(
            self._register_url(event),
            registration_payload(name="", email="invalid", affiliation=""),
        )
        assert response.status_code == 200
        assert {"name", "email", "affiliation"} <= set(response.context["form"].errors)
        assert Registration.objects.count() == 0

    def test_duplicate_email_registration_rejected(self):
        event = self._open_event()
        client = Client()
        client.post(
            self._register_url(event),
            registration_payload(),
        )
        assert Registration.objects.count() == 1

        response = client.post(
            self._register_url(event),
            registration_payload(name="Jane Doe Again"),
        )
        assert response.status_code == 200
        assert Registration.objects.count() == 1
        body = response.content.decode()
        assert "This email address is already registered for this event." in body
        assert "receive your confirmation email again" in body

    def test_duplicate_email_registration_is_case_insensitive(self):
        event = self._open_event()
        RegistrationFactory.create(event=event, email="ana@example.org")

        response = Client().post(
            self._register_url(event),
            registration_payload(name="Ana", email="Ana@Example.org", affiliation="Example"),
        )

        assert response.status_code == 200
        assert Registration.objects.count() == 1
        assert b"This email address is already registered for this event." in response.content

    def test_duplicate_submission_race_resends_existing_confirmation(self):
        event = self._open_event()
        existing = RegistrationFactory.create(event=event, email="jane@example.com", is_confirmed=False)
        client = Client()

        with (
            patch("reveng_ai.site.forms.RegistrationForm.clean_email", return_value=existing.email),
            patch("reveng_ai.site.views.registration.RegistrationForm.save", side_effect=IntegrityError),
            patch("reveng_ai.site.views.registration.send_registration_confirmation") as send_confirmation,
        ):
            response = client.post(
                self._register_url(event),
                registration_payload(email=existing.email),
            )

        assert response.status_code == 302
        assert response.url == reverse("registration_success", kwargs={"uuid": existing.uuid})
        send_confirmation.assert_called_once_with(existing, response.wsgi_request)

    def test_duplicate_submission_race_respects_cooldown(self, settings):
        settings.CACHES = {
            "default": {
                "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                "LOCATION": "race-cooldown-test",
            }
        }
        cache.clear()
        event = self._open_event()
        existing = RegistrationFactory.create(event=event, email="jane@example.com", is_confirmed=False)
        cache.add(f"registration-resend:{existing.uuid}", True, timeout=RESEND_COOLDOWN_SECONDS)
        client = Client()

        with (
            patch("reveng_ai.site.forms.RegistrationForm.clean_email", return_value=existing.email),
            patch("reveng_ai.site.views.registration.RegistrationForm.save", side_effect=IntegrityError),
            patch("reveng_ai.site.views.registration.send_registration_confirmation") as send_confirmation,
        ):
            response = client.post(
                self._register_url(event),
                registration_payload(email=existing.email),
            )

        assert response.status_code == 302
        assert "resent=0" in response.url
        send_confirmation.assert_not_called()

    def test_manage_page_confirms_registration(self):
        registration = RegistrationFactory.create(is_confirmed=False)
        client = Client()

        response = client.get(reverse("registration_manage", kwargs={"uuid": registration.uuid}))

        assert response.status_code == 200
        registration.refresh_from_db()
        assert registration.is_confirmed is True
        assert b"Your registration has been updated." not in response.content

    def test_manage_page_update(self):
        registration = RegistrationFactory.create(name="Original Name")
        client = Client()

        response = client.post(
            reverse("registration_manage", kwargs={"uuid": registration.uuid}),
            {"name": "Updated Name", "email": registration.email, "affiliation": registration.affiliation},
        )

        assert response.status_code == 200
        registration.refresh_from_db()
        assert registration.name == "Updated Name"
        assert b"Your registration has been updated." in response.content

    def test_manage_page_shows_waitlist_notice_and_links(self):
        event = EventFactory.create(is_open=True, max_participants=1)
        RegistrationFactory.create(event=event, is_confirmed=True)
        registration = RegistrationFactory.create(event=event, name="Waitlisted Person", is_confirmed=True)
        assert registration.has_spot is False
        client = Client()

        response = client.get(reverse("registration_manage", kwargs={"uuid": registration.uuid}))

        body = response.content.decode()
        assert response.status_code == 200
        assert "You are currently on the waiting list. We will notify you if a spot becomes available." in body
        assert event.get_absolute_url() in body
        assert reverse("registration_calendar", kwargs={"uuid": registration.uuid}) in body
        match = re.search(r"\?rt=([^\s\"')]+)", body)
        assert match is not None
        assert signing.loads(match.group(1), salt=EVENT_REGISTRATION_ACCESS_SALT) == str(registration.uuid)

    def test_registration_deletion(self, django_capture_on_commit_callbacks):
        event = EventFactory.create(max_participants=1)
        registration = RegistrationFactory.create(event=event, is_confirmed=True)
        waitlisted = RegistrationFactory.create(event=event, is_confirmed=True)
        assert waitlisted.has_spot is False
        client = Client()

        with django_capture_on_commit_callbacks(execute=True):
            response = client.post(reverse("registration_delete", kwargs={"uuid": registration.uuid}))

        assert response.status_code == 302
        assert response.url == reverse("registration_deleted")
        assert not Registration.objects.filter(pk=registration.pk).exists()
        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is True
        promotion_mail = [email for email in mail.outbox if email.to == [waitlisted.email]]
        assert len(promotion_mail) == 1
        assert "spot" in promotion_mail[0].subject.lower()

    def test_success_page(self):
        registration = RegistrationFactory.create()
        client = Client()

        response = client.get(reverse("registration_success", kwargs={"uuid": registration.uuid}))

        assert response.status_code == 200
        assert registration.name.encode() in response.content
        assert b"Registration pending confirmation" in response.content

    def test_deleted_page(self):
        client = Client()
        response = client.get(reverse("registration_deleted"))
        assert response.status_code == 200

    def test_resend_confirmation_redirects_back_when_token_invalid(self):
        event = self._open_event()
        client = Client()

        response = client.get(reverse("registration_resend", kwargs={"uuid": event.uuid}), {"t": "bad-token"})

        assert response.status_code == 302
        assert response.url == reverse("registration_create", kwargs={"uuid": event.uuid})

    def test_resend_confirmation_sends_email_for_valid_token(self):
        registration = RegistrationFactory.create(is_confirmed=False)
        client = Client()
        token = signing.dumps(str(registration.uuid), salt=RESEND_CONFIRMATION_SALT)

        with patch("reveng_ai.site.views.registration.send_registration_confirmation") as send_confirmation:
            response = client.get(
                reverse("registration_resend", kwargs={"uuid": registration.event.uuid}),
                {"t": token},
            )

        assert response.status_code == 302
        assert response.url == reverse("registration_success", kwargs={"uuid": registration.uuid})
        send_confirmation.assert_called_once_with(registration, response.wsgi_request)

    def test_resend_confirmation_is_throttled(self, settings):
        settings.CACHES = {
            "default": {
                "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                "LOCATION": "resend-throttle-test",
            }
        }
        cache.clear()
        registration = RegistrationFactory.create()
        client = Client()
        token = signing.dumps(str(registration.uuid), salt=RESEND_CONFIRMATION_SALT)
        url = reverse("registration_resend", kwargs={"uuid": registration.event.uuid})

        with patch("reveng_ai.site.views.registration.send_registration_confirmation") as send_confirmation:
            first = client.get(url, {"t": token})
            second = client.get(url, {"t": token})

        assert send_confirmation.call_count == 1
        assert first.status_code == 302
        assert "resent=0" in second.url
        assert b"sent recently" in client.get(second.url).content

    def test_resend_throttle_is_per_registration(self, settings):
        settings.CACHES = {
            "default": {
                "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                "LOCATION": "resend-throttle-scope-test",
            }
        }
        cache.clear()
        first_registration = RegistrationFactory.create()
        second_registration = RegistrationFactory.create()
        client = Client()

        with patch("reveng_ai.site.views.registration.send_registration_confirmation") as send_confirmation:
            for registration in (first_registration, second_registration):
                token = signing.dumps(str(registration.uuid), salt=RESEND_CONFIRMATION_SALT)
                client.get(reverse("registration_resend", kwargs={"uuid": registration.event.uuid}), {"t": token})

        assert send_confirmation.call_count == 2

    def test_resend_confirmation_fails_open_when_cache_is_unavailable(self):
        registration = RegistrationFactory.create()
        client = Client()
        token = signing.dumps(str(registration.uuid), salt=RESEND_CONFIRMATION_SALT)
        url = reverse("registration_resend", kwargs={"uuid": registration.event.uuid})

        with (
            patch("reveng_ai.site.views.registration.cache.add", side_effect=RuntimeError("cache down")),
            patch("reveng_ai.site.views.registration.send_registration_confirmation") as send_confirmation,
        ):
            response = client.get(url, {"t": token})

        assert response.status_code == 302
        send_confirmation.assert_called_once()

    def test_resend_confirmation_releases_throttle_when_send_fails(self, settings):
        settings.CACHES = {
            "default": {
                "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                "LOCATION": "resend-release-test",
            }
        }
        cache.clear()
        registration = RegistrationFactory.create()
        client = Client()
        token = signing.dumps(str(registration.uuid), salt=RESEND_CONFIRMATION_SALT)
        url = reverse("registration_resend", kwargs={"uuid": registration.event.uuid})

        with patch(
            "reveng_ai.site.views.registration.send_registration_confirmation",
            side_effect=[RuntimeError("smtp down"), None],
        ) as send_confirmation:
            first = client.get(url, {"t": token})
            second = client.get(url, {"t": token})

        assert first.status_code == 302
        assert "sent=failed" in first.url
        assert second.status_code == 302
        assert send_confirmation.call_count == 2

    def test_resend_confirmation_redirects_back_when_token_for_other_event(self):
        registration = RegistrationFactory.create()
        other_event = EventFactory.create()
        client = Client()
        token = signing.dumps(str(registration.uuid), salt=RESEND_CONFIRMATION_SALT)

        response = client.get(reverse("registration_resend", kwargs={"uuid": other_event.uuid}), {"t": token})

        assert response.status_code == 302
        assert response.url == reverse("registration_create", kwargs={"uuid": other_event.uuid})

    def test_resend_confirmation_redirects_back_when_registration_is_missing(self):
        event = self._open_event()
        client = Client()
        token = signing.dumps("00000000-0000-0000-0000-000000000000", salt=RESEND_CONFIRMATION_SALT)

        response = client.get(reverse("registration_resend", kwargs={"uuid": event.uuid}), {"t": token})

        assert response.status_code == 302
        assert response.url == reverse("registration_create", kwargs={"uuid": event.uuid})

    def test_resend_confirmation_redirects_back_when_token_expired(self):
        registration = RegistrationFactory.create()
        client = Client()
        token = signing.dumps(str(registration.uuid), salt=RESEND_CONFIRMATION_SALT)

        with patch("django.core.signing.time.time", return_value=time.time() + 3601):
            response = client.get(
                reverse("registration_resend", kwargs={"uuid": registration.event.uuid}), {"t": token}
            )

        assert response.status_code == 302
        assert response.url == reverse("registration_create", kwargs={"uuid": registration.event.uuid})

    def test_resend_cooldown_is_five_minutes(self):
        assert RESEND_COOLDOWN_SECONDS == 5 * 60


@pytest.mark.django_db
class TestDietaryRequirementsForm:
    """Tests for dietary requirements in the registration form."""

    def test_dietary_saved_on_registration(self):
        event = EventFactory.create(is_open=True)
        client = Client()
        client.post(
            reverse("registration_create", kwargs={"uuid": event.uuid}),
            registration_payload(
                name="Alice",
                email="alice@example.com",
                affiliation="MIT",
                diet="vegetarian",
                dietary_other="gluten-free, nut allergy",
            ),
        )

        registration = Registration.objects.first()
        dietary = registration.dietary_requirements
        assert dietary.diet == "vegetarian"
        assert dietary.other == "gluten-free, nut allergy"

    def test_dietary_updated_on_manage(self):
        registration = RegistrationFactory.create(dietary={"diet": "vegetarian", "other": ""})
        client = Client()
        client.post(
            reverse("registration_manage", kwargs={"uuid": registration.uuid}),
            registration_payload(
                name=registration.name,
                email=registration.email,
                affiliation=registration.affiliation,
                diet="vegan",
            ),
        )

        registration.refresh_from_db()
        dietary = registration.dietary_requirements
        assert dietary.diet == "vegan"


@pytest.mark.django_db
class TestSessionSelection:
    """Tests for optional session selection during registration."""

    def test_optional_sessions_shown_in_form(self):
        event = EventFactory.create(is_open=True)
        SessionFactory.create(event=event, visibility=Session.Visibility.OPTIONAL, title="Advisory Board")
        SessionFactory.create(event=event, visibility=Session.Visibility.REQUIRED, title="Main Session")
        client = Client()

        response = client.get(reverse("registration_create", kwargs={"uuid": event.uuid}))

        assert response.status_code == 200
        assert b"Advisory Board" in response.content

    def test_required_sessions_shown_as_checked_disabled(self):
        event = EventFactory.create(is_open=True)
        SessionFactory.create(event=event, visibility=Session.Visibility.REQUIRED, title="Main Session")
        client = Client()

        response = client.get(reverse("registration_create", kwargs={"uuid": event.uuid}))

        assert response.status_code == 200
        assert b"Main Session" in response.content
        assert b"checked disabled" in response.content

    def test_required_sessions_auto_assigned(self):
        event = EventFactory.create(is_open=True)
        required = SessionFactory.create(event=event, visibility=Session.Visibility.REQUIRED)
        client = Client()

        client.post(
            reverse("registration_create", kwargs={"uuid": event.uuid}),
            registration_payload(name="Bob", email="bob@example.com", affiliation="ETH"),
        )

        registration = Registration.objects.first()
        assert required in registration.sessions.all()

    def test_session_selection_saved(self):
        event = EventFactory.create(is_open=True)
        optional = SessionFactory.create(event=event, visibility=Session.Visibility.OPTIONAL)
        client = Client()

        client.post(
            reverse("registration_create", kwargs={"uuid": event.uuid}),
            registration_payload(
                name="Bob",
                email="bob@example.com",
                affiliation="ETH",
                sessions=[optional.pk],
            ),
        )

        registration = Registration.objects.first()
        assert optional in registration.sessions.all()

    def test_private_session_lists_without_revealing_invite_code(self):
        event = EventFactory.create(is_open=True)
        private = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE, title="Secret Session")
        client = Client()

        response = client.get(reverse("registration_create", kwargs={"uuid": event.uuid}))

        assert response.status_code == 200
        assert b"Secret Session" in response.content
        assert b"Invitation-only sessions" in response.content
        assert private.invite_code not in response.content.decode()

    def test_private_session_registered_with_code(self):
        event = EventFactory.create(is_open=True)
        private = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE, title="Secret Session")
        client = Client()

        client.post(
            reverse("registration_create", kwargs={"uuid": event.uuid}),
            registration_payload(
                name="Charlie",
                email="charlie@example.com",
                affiliation="EPFL",
                **{f"invite_code_{private.pk}": private.invite_code},
            ),
        )

        registration = Registration.objects.first()
        assert private in registration.sessions.all()

    def test_private_session_not_registered_with_wrong_code(self):
        event = EventFactory.create(is_open=True)
        private = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE, title="Secret Session")
        client = Client()

        client.post(
            reverse("registration_create", kwargs={"uuid": event.uuid}),
            registration_payload(
                name="Charlie",
                email="charlie@example.com",
                affiliation="EPFL",
                **{f"invite_code_{private.pk}": "WRONGCODE"},
            ),
        )

        registration = Registration.objects.first()
        assert private not in registration.sessions.all()

    def test_multiple_private_sessions_independent_codes(self):
        event = EventFactory.create(is_open=True)
        private_a = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE, title="Session A")
        private_b = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE, title="Session B")
        client = Client()

        client.post(
            reverse("registration_create", kwargs={"uuid": event.uuid}),
            registration_payload(
                name="Dana",
                email="dana@example.com",
                affiliation="TU Delft",
                **{
                    f"invite_code_{private_a.pk}": private_a.invite_code,
                    f"invite_code_{private_b.pk}": "WRONGCODE",
                },
            ),
        )

        registration = Registration.objects.first()
        assert private_a in registration.sessions.all()
        assert private_b not in registration.sessions.all()

    def test_private_session_shown_in_event_detail(self):
        event = EventFactory.create(is_open=True)
        private = SessionFactory.create(event=event, visibility=Session.Visibility.PRIVATE, title="Secret Session")
        SessionFactory.create(event=event, visibility=Session.Visibility.REQUIRED, title="Public Session")
        client = Client()

        response = client.get(reverse("event_detail", kwargs={"uuid": event.uuid}))

        assert b"Public Session" in response.content
        assert b"Secret Session" in response.content
        assert b"(invitation only)" in response.content
        assert private.invite_code not in response.content.decode()

    def test_no_sessions_fieldset_when_none_selectable(self):
        event = EventFactory.create(is_open=True)
        SessionFactory.create(event=event, visibility=Session.Visibility.REQUIRED)
        client = Client()

        response = client.get(reverse("registration_create", kwargs={"uuid": event.uuid}))

        assert response.status_code == 200
        assert b"Select any additional sessions" not in response.content


@pytest.mark.django_db
class TestHomepage:
    """Tests for the homepage view."""

    def test_homepage_loads(self):
        client = Client()
        response = client.get(reverse("homepage"))
        assert response.status_code == 200

    def test_homepage_has_schema(self):
        client = Client()
        response = client.get(reverse("homepage"))
        assert b"application/ld+json" in response.content


@pytest.mark.django_db
class TestRegistrationCalendar:
    """Tests for the iCal calendar download."""

    def test_calendar_download_returns_ics(self):
        event = EventFactory.create(is_open=True, title="Kick-off", summary="Event summary")
        session = SessionFactory.create(event=event, title="Morning Workshop")
        registration = RegistrationFactory.create(event=event, is_confirmed=True)
        registration.sessions.add(session)

        client = Client()
        response = client.get(reverse("registration_calendar", kwargs={"uuid": registration.uuid}))

        assert response.status_code == 200
        assert response["Content-Type"] == "text/calendar"
        assert "attachment" in response["Content-Disposition"]
        assert response.content.count(b"BEGIN:VEVENT") == 1
        assert b"SUMMARY:Kick-off: Morning Workshop" in response.content
        assert b"LOCATION:Online" in response.content
        assert b"DESCRIPTION:Event summary" in response.content

    def test_calendar_download_contains_all_sessions(self):
        event = EventFactory.create(is_open=True, title="Kick-off")
        session_a = SessionFactory.create(event=event, title="Session A")
        session_b = SessionFactory.create(event=event, title="Session B")
        registration = RegistrationFactory.create(event=event, is_confirmed=True)
        registration.sessions.add(session_a, session_b)

        client = Client()
        response = client.get(reverse("registration_calendar", kwargs={"uuid": registration.uuid}))

        assert response.content.count(b"BEGIN:VEVENT") == 2
        assert b"SUMMARY:Kick-off: Session A" in response.content
        assert b"SUMMARY:Kick-off: Session B" in response.content

    def test_calendar_download_404_for_invalid_uuid(self):
        client = Client()
        response = client.get(reverse("registration_calendar", kwargs={"uuid": "00000000-0000-0000-0000-000000000000"}))
        assert response.status_code == 404

    def test_calendar_falls_back_to_event_dates_without_sessions(self):
        event = EventFactory.create(
            title="Session-less Event", start_date=date(2026, 5, 20), end_date=date(2026, 5, 21)
        )
        registration = RegistrationFactory.create(event=event, is_confirmed=True)

        response = Client().get(reverse("registration_calendar", kwargs={"uuid": registration.uuid}))

        text = response.content.decode()
        assert response.status_code == 200
        assert text.count("BEGIN:VEVENT") == 1
        assert "SUMMARY:Session-less Event" in text
        assert "DTSTART;VALUE=DATE:20260520" in text
        assert "DTEND;VALUE=DATE:20260522" in text

    def test_calendar_returns_404_for_registration_without_event(self):
        registration = RegistrationFactory.create(event=None)

        response = Client().get(reverse("registration_calendar", kwargs={"uuid": registration.uuid}))

        assert response.status_code == 404

    def test_calendar_has_no_entries_when_registration_has_no_sessions(self):
        event = EventFactory.create(title="Event With Sessions")
        SessionFactory.create(event=event, title="Available Session")
        registration = RegistrationFactory.create(event=event, is_confirmed=True)

        response = Client().get(reverse("registration_calendar", kwargs={"uuid": registration.uuid}))

        assert response.status_code == 200
        assert response.content.count(b"BEGIN:VEVENT") == 0

    def test_calendar_uid_is_stable_across_downloads(self):
        event = EventFactory.create(title="Stable Event")
        session = SessionFactory.create(event=event, title="Stable Session")
        registration = RegistrationFactory.create(event=event, is_confirmed=True)
        registration.sessions.add(session)
        client = Client()
        url = reverse("registration_calendar", kwargs={"uuid": registration.uuid})

        first = client.get(url).content.decode()
        second = client.get(url).content.decode()

        expected_uid = f"UID:{event.uuid}-{session.pk}"
        assert expected_uid in first
        assert expected_uid in second

    def test_calendar_filename_is_sanitized(self):
        event = EventFactory.create(title="Kick-off / Demo")
        session = SessionFactory.create(event=event)
        registration = RegistrationFactory.create(event=event, is_confirmed=True)
        registration.sessions.add(session)

        client = Client()
        response = client.get(reverse("registration_calendar", kwargs={"uuid": registration.uuid}))

        assert response["Content-Disposition"] == 'attachment; filename="kick-off-demo.ics"'

    def test_calendar_filename_is_truncated(self):
        event = EventFactory.create(title="x" * 200)
        session = SessionFactory.create(event=event)
        registration = RegistrationFactory.create(event=event, is_confirmed=True)
        registration.sessions.add(session)

        client = Client()
        response = client.get(reverse("registration_calendar", kwargs={"uuid": registration.uuid}))

        filename = response["Content-Disposition"].split('filename="', 1)[1].rstrip('"')
        assert filename == f"{'x' * 100}.ics"

    def test_calendar_filename_falls_back_when_title_has_no_slug(self):
        event = EventFactory.create(title="***")
        session = SessionFactory.create(event=event)
        registration = RegistrationFactory.create(event=event, is_confirmed=True)
        registration.sessions.add(session)

        client = Client()
        response = client.get(reverse("registration_calendar", kwargs={"uuid": registration.uuid}))

        assert response["Content-Disposition"] == 'attachment; filename="event.ics"'
