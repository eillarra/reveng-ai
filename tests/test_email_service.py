"""Tests for email service helpers."""

import re

import pytest
from django.core import mail, signing
from django.test import RequestFactory

from reveng_ai.services.email import send_registration_documents_available
from tests import EventFactory, RegistrationFactory


pytestmark = pytest.mark.usefixtures("email_templates")


@pytest.mark.django_db
class TestEmailService:
    """Tests for transactional email senders."""

    def test_send_registration_documents_available(self):
        event = EventFactory.create()
        registration = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)
        request = RequestFactory().get("/")

        send_registration_documents_available(registration, request)

        assert len(mail.outbox) == 1
        email = mail.outbox[0]
        assert registration.email in email.to
        assert "documents" in email.subject.lower()
        assert registration.event.get_absolute_url() in email.body
        assert registration.get_manage_url() in email.body

        # The emailed token must be verifiable with the salt the event view uses.
        match = re.search(r"\?rt=([^\s\"')]+)", email.body)
        assert match is not None
        assert signing.loads(match.group(1), salt="event-registration-access") == str(registration.uuid)
