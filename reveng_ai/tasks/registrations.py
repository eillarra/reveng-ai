"""Background tasks related to registrations."""

import logging
from datetime import timedelta

from django.utils import timezone
from huey import crontab
from huey.contrib.djhuey import db_periodic_task, db_task

from reveng_ai.models import Registration
from reveng_ai.services.email import (
    send_documents_available_emails,
    send_registration_expired,
    send_registration_promoted,
)


logger = logging.getLogger(__name__)


@db_task()
def send_documents_available_emails_task(registration_ids: list[int]) -> None:
    """Huey task that emails the documents-available message to each registration.

    Membership is re-checked here because a queued registration may have been
    unconfirmed or waitlisted before the worker runs.

    :param registration_ids: Primary keys of the registrations to notify.
    """
    registrations = Registration.objects.select_related("event").filter(
        pk__in=registration_ids, is_confirmed=True, has_spot=True
    )
    sent = send_documents_available_emails(registrations)
    logger.info("Documents-available email sent to %s of %s registrations", sent, len(registration_ids))


@db_task()
def send_promotion_email_task(registration_id: int) -> None:
    """Huey task that tells a promoted registrant they now hold a spot.

    :param registration_id: Primary key of the promoted registration.
    """
    registration = Registration.objects.select_related("event").filter(pk=registration_id).first()
    if registration is None:
        return

    try:
        send_registration_promoted(registration)
    except Exception:
        # Best-effort: the promotion is committed; mail failure must not retry it.
        logger.exception("Failed to send promotion email to registration %s", registration_id)


@db_periodic_task(crontab(hour="*/2", minute="0"))
def expire_unconfirmed_registrations_task() -> None:
    """Huey periodic task that runs every two hours to expire unconfirmed registrations."""
    expire_unconfirmed_registrations()


def expire_unconfirmed_registrations(hours: int = 24) -> int:
    """Delete unconfirmed registrations older than ``hours`` and promote waitlisted entries.

    Each expired registration receives a notification email (queued as a
    separate Huey task) before deletion.  Deleting a spot-holding registration
    automatically triggers waitlist promotion via
    :meth:`~reveng_ai.models.event_registrations.Registration.delete`.

    :param hours: Age threshold in hours. Registrations older than this are expired.
    :returns: Number of registrations deleted.
    """
    threshold = timezone.now() - timedelta(hours=hours)
    expired = list(Registration.objects.filter(is_confirmed=False, created_at__lte=threshold))

    for registration in expired:
        can_register_again = registration.event.is_registration_open if registration.event else False
        try:
            send_registration_expired(registration, can_register_again=can_register_again)
        except Exception:
            logger.exception("Failed to send expiry email for registration %s", registration.pk)
        registration.delete()

    return len(expired)
