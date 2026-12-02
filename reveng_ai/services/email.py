"""Email service for RevEngAI."""

import logging
from collections.abc import Iterable
from typing import Any

from django.conf import settings
from django.core.mail import send_mail
from django.http import HttpRequest
from django.urls import reverse

from reveng_ai.models.emails import EmailTemplate
from reveng_ai.models.event_registrations import Registration


logger = logging.getLogger(__name__)


def _registration_context(registration: Registration, **extra: Any) -> dict[str, Any]:
    """Build a primitive-only template context for a registration.

    Passing model instances would let staff-editable templates call model
    methods such as ``registration.delete``. Only plain values are exposed.

    :param registration: The Registration the email is for.
    :param extra: Additional primitive context values.
    :returns: Template context dictionary.
    """
    event = registration.event
    event_data = {
        "title": event.title if event else "",
        "start_date": event.start_date if event else None,
        "end_date": event.end_date if event else None,
    }
    return {
        "registration": {
            "uuid": str(registration.uuid),
            "name": registration.name,
            "email": registration.email,
            "affiliation": registration.affiliation,
            "event": event_data,
        },
        "event": event_data,
        **extra,
    }


def _send_template_email(template_code: str, registration: Registration, context: dict[str, Any]) -> None:
    """Render an email template and send it to the registrant.

    :param template_code: The ``EmailTemplate.code`` to render.
    :param registration: The Registration whose address receives the email.
    :param context: Template context passed to ``EmailTemplate.render``.
    """
    template = EmailTemplate.objects.get(code=template_code)
    _send_rendered_email(template, registration, context)


def _send_rendered_email(template: EmailTemplate, registration: Registration, context: dict[str, Any]) -> None:
    """Render an already-loaded template and send it to the registrant.

    :param template: The template to render.
    :param registration: The Registration whose address receives the email.
    :param context: Template context passed to ``EmailTemplate.render``.
    """
    subject, body, html_body = template.render(context)
    subject = " ".join(subject.splitlines()).strip()

    send_mail(
        subject=subject,
        message=body,
        from_email=None,
        recipient_list=[registration.email],
        html_message=html_body,
    )


def send_registration_confirmation(registration: Registration, request: HttpRequest) -> None:
    """Send a confirmation email with a unique management link.

    :param registration: The Registration instance to send confirmation for.
    :param request: The current HTTP request, used to build absolute URLs.
    """
    _send_template_email(
        "registration.confirmation",
        registration,
        _registration_context(
            registration,
            manage_url=request.build_absolute_uri(registration.get_manage_url()),
        ),
    )


def send_registration_expired(registration: Registration, can_register_again: bool = False) -> None:
    """Notify a registrant that their unconfirmed registration has been removed.

    Called before each unconfirmed registration is deleted by the expiry task.

    :param registration: The Registration instance about to be deleted.
    :param can_register_again: Whether the event is still open for re-registration.
    """
    event = registration.event
    registration_url = settings.SITE_URL + reverse("registration_create", kwargs={"uuid": event.uuid}) if event else ""
    _send_template_email(
        "registration.expired",
        registration,
        _registration_context(
            registration,
            can_register_again=can_register_again,
            registration_url=registration_url,
        ),
    )


def send_documents_available_emails(registrations: Iterable[Registration]) -> int:
    """Notify several registrants, isolating per-recipient failures.

    The template is loaded once for the whole batch.

    :param registrations: Registrations to notify.
    :returns: Number of emails sent successfully.
    """
    registrations = list(registrations)
    if not registrations:
        return 0

    template = EmailTemplate.objects.get(code="registration.documents_available")
    sent = 0

    for registration in registrations:
        try:
            _send_rendered_email(template, registration, _documents_available_context(registration))
        except Exception:
            logger.exception("Failed to send documents email to registration %s", registration.pk)
        else:
            sent += 1

    return sent


def send_registration_promoted(registration: Registration) -> None:
    """Notify a promoted registrant that they now hold a spot.

    :param registration: The promoted Registration.
    """
    _send_template_email(
        "registration.promoted",
        registration,
        _registration_context(
            registration,
            manage_url=settings.SITE_URL + registration.get_manage_url(),
        ),
    )


def _documents_available_context(registration: Registration) -> dict[str, Any]:
    """Build the documents-available template context with absolute links.

    :param registration: The Registration the email is for.
    :returns: Template context with participant and manage links.
    """
    return _registration_context(
        registration,
        manage_url=settings.SITE_URL + registration.get_manage_url(),
        event_documents_url=(
            settings.SITE_URL + registration.event.get_absolute_url() + f"?rt={registration.get_event_access_token()}"
        ),
    )
