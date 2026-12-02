"""Tests for email service helpers."""

import re
from unittest.mock import patch

import pytest
from django.conf import settings
from django.core import mail, signing
from django.test import RequestFactory

from reveng_ai.models import EmailTemplate
from reveng_ai.models.event_registrations import EVENT_REGISTRATION_ACCESS_SALT
from reveng_ai.services.email import (
    send_documents_available_emails,
    send_registration_confirmation,
    send_registration_promoted,
)
from tests import EventFactory, RegistrationFactory


pytestmark = pytest.mark.usefixtures("email_templates")


@pytest.mark.django_db
class TestEmailService:
    """Tests for transactional email senders."""

    def test_send_documents_available_emails(self):
        event = EventFactory.create()
        registration = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)

        sent = send_documents_available_emails([registration])

        assert sent == 1
        assert len(mail.outbox) == 1
        email = mail.outbox[0]
        assert registration.email in email.to
        assert email.from_email
        assert any(content_type == "text/html" for _content, content_type in email.alternatives)
        assert "documents" in email.subject.lower()
        assert settings.SITE_URL in email.body
        assert registration.event.get_absolute_url() in email.body
        assert registration.get_manage_url() in email.body

        # The emailed token must be verifiable with the salt the event view uses.
        match = re.search(r"\?rt=([^\s\"')]+)", email.body)
        assert match is not None
        assert signing.loads(match.group(1), salt=EVENT_REGISTRATION_ACCESS_SALT) == str(registration.uuid)

    def test_send_documents_available_emails_isolates_failures(self):
        event = EventFactory.create()
        failing = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)
        succeeding = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)

        with patch("reveng_ai.services.email.send_mail", side_effect=[RuntimeError("smtp down"), None]) as send_mail:
            sent = send_documents_available_emails([failing, succeeding])

        assert sent == 1
        assert send_mail.call_count == 2
        assert send_mail.call_args.kwargs["recipient_list"] == [succeeding.email]

    def test_template_is_loaded_once_for_batch(self, django_assert_num_queries):
        event = EventFactory.create()
        registrations = [RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True) for _ in range(2)]

        with django_assert_num_queries(1):
            sent = send_documents_available_emails(registrations)

        assert sent == 2

    def test_send_registration_promoted(self):
        event = EventFactory.create()
        registration = RegistrationFactory.create(event=event, has_spot=True)

        send_registration_promoted(registration)

        assert len(mail.outbox) == 1
        assert "spot" in mail.outbox[0].subject.lower()
        assert registration.get_manage_url() in mail.outbox[0].body

    def test_template_cannot_call_registration_methods(self):
        registration = RegistrationFactory.create()
        EmailTemplate.objects.filter(code="registration.confirmation").update(
            subject="Confirmation", body="{{ registration.delete }}"
        )

        send_registration_confirmation(registration, RequestFactory().get("/"))

        assert registration.__class__.objects.filter(pk=registration.pk).exists()
        assert len(mail.outbox) == 1

    def test_template_can_read_registration_event(self):
        event = EventFactory.create(title="Nested Event")
        registration = RegistrationFactory.create(event=event)
        EmailTemplate.objects.filter(code="registration.confirmation").update(
            subject="Confirmation", body="Event: {{ registration.event.title }}"
        )

        send_registration_confirmation(registration, RequestFactory().get("/"))

        assert "Nested Event" in mail.outbox[0].body

    def test_subject_newlines_are_sanitized(self):
        registration = RegistrationFactory.create(name="Jane\nDoe")
        EmailTemplate.objects.filter(code="registration.confirmation").update(
            subject="Hello {{ registration.name }}", body="Body"
        )

        send_registration_confirmation(registration, RequestFactory().get("/"))

        assert mail.outbox[0].subject == "Hello Jane Doe"
        assert "\n" not in mail.outbox[0].subject
