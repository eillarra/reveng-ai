"""Tests for background tasks."""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from reveng_ai.models import Registration
from reveng_ai.tasks import (
    expire_unconfirmed_registrations,
    send_documents_available_emails_task,
    send_promotion_email_task,
)
from tests import EventFactory, RegistrationFactory


pytestmark = pytest.mark.usefixtures("email_templates")


def _make_old(registration: Registration, hours: int = 25) -> None:
    """Back-date a registration's created_at to simulate aging.

    :param registration: The Registration to age.
    :param hours: How many hours in the past to set created_at.
    """
    Registration.objects.filter(pk=registration.pk).update(created_at=timezone.now() - timedelta(hours=hours))


@pytest.mark.django_db
class TestExpireUnconfirmedRegistrations:
    """Tests for the expire_unconfirmed_registrations task function."""

    def test_deletes_old_unconfirmed_registration(self):
        reg = RegistrationFactory.create(is_confirmed=False)
        _make_old(reg)

        expire_unconfirmed_registrations()

        assert Registration.objects.count() == 0

    def test_keeps_recently_unconfirmed_registration(self):
        RegistrationFactory.create(is_confirmed=False)

        expire_unconfirmed_registrations()

        assert Registration.objects.count() == 1

    def test_keeps_registration_just_under_24_hours(self):
        reg = RegistrationFactory.create(is_confirmed=False)
        _make_old(reg, hours=23)

        expire_unconfirmed_registrations()

        assert Registration.objects.filter(pk=reg.pk).exists()

    def test_keeps_confirmed_registration_regardless_of_age(self):
        reg = RegistrationFactory.create(is_confirmed=True)
        _make_old(reg, hours=200)

        expire_unconfirmed_registrations()

        assert Registration.objects.count() == 1

    def test_sends_expiry_email(self):
        event = EventFactory.create(is_open=True)
        reg = RegistrationFactory.create(is_confirmed=False, event=event)
        _make_old(reg)

        expire_unconfirmed_registrations()

        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == [reg.email]
        assert "expired" in mail.outbox[0].subject.lower()
        assert reverse("registration_create", kwargs={"uuid": event.uuid}) in mail.outbox[0].body

    def test_expiry_email_omits_registration_link_when_event_is_closed(self):
        event = EventFactory.create(is_open=False)
        reg = RegistrationFactory.create(is_confirmed=False, event=event)
        _make_old(reg)

        expire_unconfirmed_registrations()

        assert reverse("registration_create", kwargs={"uuid": event.uuid}) not in mail.outbox[0].body

    def test_failed_expiry_email_does_not_prevent_deletion(self):
        reg = RegistrationFactory.create(is_confirmed=False, event=EventFactory.create())
        _make_old(reg)

        with patch("reveng_ai.tasks.registrations.send_registration_expired", side_effect=RuntimeError("smtp down")):
            deleted = expire_unconfirmed_registrations()

        assert deleted == 1
        assert not Registration.objects.filter(pk=reg.pk).exists()

    def test_eventless_expiry_does_not_crash(self):
        reg = RegistrationFactory.create(is_confirmed=False, event=None)
        _make_old(reg)

        deleted = expire_unconfirmed_registrations()

        assert deleted == 1
        assert not Registration.objects.filter(pk=reg.pk).exists()
        assert len(mail.outbox) == 1

    def test_custom_hours_threshold(self):
        reg_old = RegistrationFactory.create(is_confirmed=False)
        _make_old(reg_old, hours=10)
        reg_recent = RegistrationFactory.create(is_confirmed=False)

        expire_unconfirmed_registrations(hours=8)

        assert Registration.objects.count() == 1
        assert Registration.objects.filter(pk=reg_recent.pk).exists()

    def test_promotes_waitlisted_when_spot_holder_expires(self, django_capture_on_commit_callbacks):
        event = EventFactory.create(max_participants=1)
        spot_holder = RegistrationFactory.create(event=event, is_confirmed=False)
        waitlisted = RegistrationFactory.create(event=event, is_confirmed=True)

        assert spot_holder.has_spot is True
        assert waitlisted.has_spot is False

        _make_old(spot_holder)

        with django_capture_on_commit_callbacks(execute=True):
            expire_unconfirmed_registrations()

        waitlisted.refresh_from_db()
        assert waitlisted.has_spot is True

        promotion_mail = [email for email in mail.outbox if email.to == [waitlisted.email]]
        assert len(promotion_mail) == 1
        assert "spot" in promotion_mail[0].subject.lower()

    def test_returns_zero_when_nothing_to_expire(self):
        RegistrationFactory.create(is_confirmed=False)

        count = expire_unconfirmed_registrations()

        assert count == 0


@pytest.mark.django_db
class TestSendDocumentsAvailableEmailsTask:
    """Tests for the documents-available batch task."""

    def test_only_emails_confirmed_spot_holders(self):
        event = EventFactory.create()
        confirmed = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)
        unconfirmed = RegistrationFactory.create(event=event, is_confirmed=False, has_spot=True)
        waitlisted = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=False)

        send_documents_available_emails_task([confirmed.pk, unconfirmed.pk, waitlisted.pk])

        assert len(mail.outbox) == 1
        assert mail.outbox[0].to == [confirmed.email]

    def test_missing_registration_is_ignored(self):
        send_documents_available_emails_task([999999])

        assert len(mail.outbox) == 0

    def test_promotion_for_missing_registration_is_ignored(self):
        send_promotion_email_task(999999)

        assert len(mail.outbox) == 0
