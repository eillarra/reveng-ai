"""Email service for RevEngAI."""

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.http import HttpRequest
from django.urls import reverse

from reveng_ai.models.emails import EmailTemplate
from reveng_ai.models.event_registrations import Registration


EVENT_REGISTRATION_ACCESS_SALT = "event-registration-access"


def send_registration_confirmation(registration: Registration, request: HttpRequest) -> None:
    """Send a confirmation email with a unique management link.

    :param registration: The Registration instance to send confirmation for.
    :param request: The current HTTP request, used to build absolute URLs.
    """
    template = EmailTemplate.objects.get(code="registration.confirmation")
    subject, body, html_body = template.render(
        {
            "registration": registration,
            "manage_url": request.build_absolute_uri(registration.get_manage_url()),
        }
    )

    send_mail(
        subject=subject,
        message=body,
        from_email=None,
        recipient_list=[registration.email],
        html_message=html_body,
    )


def send_registration_expired(registration: Registration, can_register_again: bool = False) -> None:
    """Notify a registrant that their unconfirmed registration has been removed.

    Called before each unconfirmed registration is deleted by the expiry task.

    :param registration: The Registration instance about to be deleted.
    :param can_register_again: Whether the event is still open for re-registration.
    """
    registration_url = settings.SITE_URL + reverse("registration_create", kwargs={"uuid": registration.event.uuid})
    template = EmailTemplate.objects.get(code="registration.expired")
    subject, body, html_body = template.render(
        {
            "registration": registration,
            "can_register_again": can_register_again,
            "registration_url": registration_url,
        }
    )

    send_mail(
        subject=subject,
        message=body,
        from_email=None,
        recipient_list=[registration.email],
        html_message=html_body,
    )


def send_registration_documents_available(registration: Registration, request: HttpRequest) -> None:
    """Notify a registrant that new event documents are available.

    Sends a participant-specific event link that includes a short-lived signed
    token, plus the management link for profile/session updates.

    :param registration: The Registration instance to notify.
    :param request: The current HTTP request, used to build absolute URLs.
    """
    template = EmailTemplate.objects.get(code="registration.documents_available")
    event_access_token = signing.dumps(str(registration.uuid), salt=EVENT_REGISTRATION_ACCESS_SALT)
    event_documents_url = (
        request.build_absolute_uri(registration.event.get_absolute_url()) + f"?rt={event_access_token}"
    )

    subject, body, html_body = template.render(
        {
            "registration": registration,
            "manage_url": request.build_absolute_uri(registration.get_manage_url()),
            "event_documents_url": event_documents_url,
        }
    )

    send_mail(
        subject=subject,
        message=body,
        from_email=None,
        recipient_list=[registration.email],
        html_message=html_body,
    )
