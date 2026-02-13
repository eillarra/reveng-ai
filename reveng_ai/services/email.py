"""Email service for RevEng AI."""

from django.conf import settings
from django.core.mail import send_mail
from django.template.loader import render_to_string

from reveng_ai.models.registrations import Registration


def send_registration_confirmation(registration: Registration) -> None:
    """Send a confirmation email with a unique management link.

    :param registration: The Registration instance to send confirmation for.
    """
    manage_url = f"{settings.REVENG_AI_SITE_URL}{registration.get_manage_url()}"

    context = {
        "registration": registration,
        "manage_url": manage_url,
        "site_name": settings.REVENG_AI_SITE_NAME,
    }

    subject = f"Registration confirmation — {settings.REVENG_AI_SITE_NAME}"
    text_body = render_to_string("emails/registration_confirmation.txt", context)
    html_body = render_to_string("emails/registration_confirmation.html", context)

    send_mail(
        subject=subject,
        message=text_body,
        from_email=None,
        recipient_list=[registration.email],
        html_message=html_body,
    )
