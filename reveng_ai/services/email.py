"""Email service for RevEngAI."""

from typing import Any

from django.conf import settings
from django.core.mail import send_mail
from django.http import HttpRequest
from django.urls import reverse

from reveng_ai.models.emails import EmailTemplate
from reveng_ai.models.event_registrations import Registration


def _send_template_email(template_code: str, registration: Registration, context: dict[str, Any]) -> None:
    """Render an email template and send it to the registrant.

    :param template_code: The ``EmailTemplate.code`` to render.
    :param registration: The Registration whose address receives the email.
    :param context: Template context passed to ``EmailTemplate.render``.
    """
    template = EmailTemplate.objects.get(code=template_code)
    subject, body, html_body = template.render(context)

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
        {
            "registration": registration,
            "manage_url": request.build_absolute_uri(registration.get_manage_url()),
        },
    )


def send_registration_expired(registration: Registration, can_register_again: bool = False) -> None:
    """Notify a registrant that their unconfirmed registration has been removed.

    Called before each unconfirmed registration is deleted by the expiry task.

    :param registration: The Registration instance about to be deleted.
    :param can_register_again: Whether the event is still open for re-registration.
    """
    registration_url = settings.SITE_URL + reverse("registration_create", kwargs={"uuid": registration.event.uuid})
    _send_template_email(
        "registration.expired",
        registration,
        {
            "registration": registration,
            "can_register_again": can_register_again,
            "registration_url": registration_url,
        },
    )


def send_registration_documents_available(registration: Registration, request: HttpRequest) -> None:
    """Notify a registrant that new event documents are available.

    Sends a participant-specific event link that includes a short-lived signed
    token, plus the management link for profile/session updates.

    :param registration: The Registration instance to notify.
    :param request: The current HTTP request, used to build absolute URLs.
    """
    event_documents_url = (
        request.build_absolute_uri(registration.event.get_absolute_url())
        + f"?rt={registration.get_event_access_token()}"
    )
    _send_template_email(
        "registration.documents_available",
        registration,
        {
            "registration": registration,
            "manage_url": request.build_absolute_uri(registration.get_manage_url()),
            "event_documents_url": event_documents_url,
        },
    )
