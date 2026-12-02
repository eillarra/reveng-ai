"""Registration views."""

import logging
from datetime import timedelta
from typing import Any, Literal
from uuid import UUID

from django.core import signing
from django.core.cache import cache
from django.db import IntegrityError
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.text import slugify
from django.views import View
from ical.calendar import Calendar
from ical.calendar_stream import IcsCalendarStream
from ical.event import Event as IcsEvent

from reveng_ai.models import Event, Registration
from reveng_ai.models.event_registrations import RESEND_CONFIRMATION_SALT
from reveng_ai.services.email import send_registration_confirmation
from reveng_ai.site.forms import RegistrationForm

from .base import WebView


RESEND_COOLDOWN_SECONDS = 300
DeliveryStatus = Literal["sent", "throttled", "failed"]

logger = logging.getLogger(__name__)


def _release_resend_throttle(cache_key: str) -> None:
    """Clear the resend cooldown after a failed send so the user can retry.

    :param cache_key: The cooldown cache key.
    """
    try:
        cache.delete(cache_key)
    except Exception:
        logger.warning("Could not release resend throttle for %s", cache_key, exc_info=True)


def _registration_success_url(registration: Registration, *, status: DeliveryStatus = "sent") -> str:
    """Build the registration success URL.

    :param registration: The registration shown on the success page.
    :param status: Delivery status: ``sent``, ``throttled`` or ``failed``.
    :returns: Success-page URL, optionally carrying the delivery status.
    """
    url = reverse("registration_success", kwargs={"uuid": registration.uuid})
    if status == "throttled":
        return f"{url}?resent=0"
    if status == "failed":
        return f"{url}?sent=failed"
    return url


def _send_confirmation_email(registration: Registration, request: HttpRequest) -> DeliveryStatus:
    """Send a confirmation email unless the registration is in a resend cooldown.

    A throttled request is a no-op. Failures to reach the cache fail open, so
    the email is still sent when the throttle backend is unavailable. SMTP
    failures are logged and reported as ``failed`` without breaking the request.

    :param registration: The registration to confirm.
    :param request: The current HTTP request, used to build absolute URLs.
    :returns: ``sent``, ``throttled`` or ``failed``.
    """
    cache_key = f"registration-resend:{registration.uuid}"

    try:
        if not cache.add(cache_key, True, timeout=RESEND_COOLDOWN_SECONDS):
            return "throttled"
    except Exception:
        logger.warning("Resend throttle unavailable for registration %s", registration.uuid, exc_info=True)

    try:
        send_registration_confirmation(registration, request)
    except Exception:
        logger.exception("Failed to send confirmation email for registration %s", registration.uuid)
        _release_resend_throttle(cache_key)
        return "failed"

    return "sent"


class RegistrationCreateView(WebView):
    """View for creating a new event registration.

    Scoped to a specific event via its UUID in the URL.  Returns a 404
    when the event does not exist, and a 410 Gone when registration is
    no longer open (closed manually, past deadline, or external event).
    """

    template_name = "registration/form.html"
    page_title = "Registration — RevEngAI"
    contents_startswith = "registration."

    def get_event(self, uuid: UUID) -> Event:
        """Fetch the event, raising 404 only when it does not exist.

        :param uuid: The event UUID.
        :returns: The Event instance.
        :raises Http404: If no event with this UUID exists.
        """
        return get_object_or_404(Event.objects.select_related("place").prefetch_related("sessions"), uuid=uuid)

    def _registration_closed_response(self, request: HttpRequest, event: Event) -> HttpResponse:
        """Render the 410 Gone page shown when registration is no longer available.

        :param request: The HTTP request.
        :param event: The event whose registration is closed.
        :returns: HTTP 410 response with the closed template.
        """
        context = self.get_context_data(request)
        context["event"] = event
        return render(request, "registration/closed.html", context, status=410)

    def get(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        """Display the registration form, or the closed page if not open."""
        event = self.get_event(uuid)
        if not event.is_registration_open or event.is_external:
            return self._registration_closed_response(request, event)
        form = RegistrationForm(event=event)
        return self.render(request, {"form": form, "event": event})

    def post(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        """Process the registration form submission, or return 410 if not open."""
        event = self.get_event(uuid)
        if not event.is_registration_open or event.is_external:
            return self._registration_closed_response(request, event)
        form = RegistrationForm(request.POST, event=event)

        if not form.is_valid():
            return self.render(request, {"form": form, "event": event})

        try:
            registration = form.save()
        except IntegrityError:
            # Race condition: another submission with the same email slipped through
            # between the form validation and the DB write.
            existing = event.registrations.filter(email=form.cleaned_data["email"]).first()
            if existing:
                status = _send_confirmation_email(existing, request)
                return redirect(_registration_success_url(existing, status=status))
            raise

        status = _send_confirmation_email(registration, request)
        return redirect(_registration_success_url(registration, status=status))


class RegistrationSuccessView(WebView):
    """Confirmation page shown after successful registration."""

    template_name = "registration/success.html"
    page_title = "Registration Sent — RevEngAI"
    contents_startswith = "registration."

    def get(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        registration = get_object_or_404(Registration.objects.select_related("event"), uuid=uuid)
        return self.render(
            request,
            {
                "registration": registration,
                "resend_throttled": request.GET.get("resent") == "0",
                "resend_failed": request.GET.get("sent") == "failed",
            },
        )


class ResendConfirmationView(WebView):
    """Resend a registration confirmation via a short-lived signed token.

    The token is generated in ``RegistrationForm.clean_email`` when a duplicate
    is detected, and embedded as a query-string parameter in the error message
    link.  It encodes the registration UUID and expires after one hour.
    Sends are throttled per registration through the cache. An invalid, expired
    or mismatched token sends the visitor back to the registration form.
    """

    def get(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        token = request.GET.get("t", "")

        try:
            registration_uuid = signing.loads(token, salt=RESEND_CONFIRMATION_SALT, max_age=3600)
        except signing.BadSignature:
            return redirect("registration_create", uuid=uuid)

        registration = (
            Registration.objects.select_related("event").filter(uuid=registration_uuid, event__uuid=uuid).first()
        )

        if registration is None:
            # A token that is valid but belongs to another event (or to no registration) is not a
            # valid resend link for this URL; send the visitor back to the form per the spec.
            return redirect("registration_create", uuid=uuid)

        status = _send_confirmation_email(registration, request)
        return redirect(_registration_success_url(registration, status=status))


class RegistrationManageView(WebView):
    """View for managing a registration via its unique link."""

    template_name = "registration/manage.html"
    page_title = "Manage Registration — RevEngAI"
    contents_startswith = "registration."

    def _get_registration(self, uuid: UUID) -> Registration:
        """Fetch a registration with its event and sessions prefetched.

        :param uuid: The registration UUID.
        :returns: The Registration instance.
        :raises Http404: If no registration with this UUID exists.
        """
        return get_object_or_404(Registration.objects.select_related("event").prefetch_related("sessions"), uuid=uuid)

    def _manage_context(self, registration: Registration, form: RegistrationForm, **extra: Any) -> dict[str, Any]:
        """Build the shared manage-page context.

        :param registration: The registration being managed.
        :param form: The bound or unbound management form.
        :param extra: Additional context values.
        :returns: Template context for the manage page.
        """
        return {
            "registration": registration,
            "form": form,
            "event_access_token": registration.get_event_access_token(),
            **extra,
        }

    def get(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        """Display the management form for a registration."""
        registration = self._get_registration(uuid)

        if not registration.is_confirmed:
            registration.is_confirmed = True
            registration.save(update_fields=["is_confirmed"])

        form = RegistrationForm(instance=registration)
        return self.render(request, self._manage_context(registration, form))

    def post(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        """Update a registration from the management form."""
        registration = self._get_registration(uuid)
        form = RegistrationForm(request.POST, instance=registration)

        updated = form.is_valid()
        if updated:
            form.save()

        return self.render(request, self._manage_context(registration, form, updated=updated))


class RegistrationDeleteView(WebView):
    """View for deleting a registration."""

    def post(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        registration = get_object_or_404(Registration, uuid=uuid)
        registration.delete()
        return redirect("registration_deleted")


class RegistrationDeletedView(WebView):
    """Static page confirming a registration has been deleted."""

    template_name = "registration/deleted.html"
    page_title = "Registration Deleted — RevEngAI"
    contents_startswith = "registration."
    include_in_llms = False

    def get(self, request: HttpRequest) -> HttpResponse:
        return self.render(request)


class RegistrationCalendarView(View):
    """Download an iCal (.ics) file for a registration's event sessions."""

    def get(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        """Generate and return an .ics file with the registrant's sessions.

        :param request: The HTTP request.
        :param uuid: The registration UUID.
        :returns: An .ics file download response.
        """
        registration = get_object_or_404(
            Registration.objects.select_related("event__place").prefetch_related("sessions"),
            uuid=uuid,
            event__isnull=False,
        )
        event = registration.event

        calendar = Calendar()
        location = event.location_display
        description = event.summary or event.description[:200]

        if event.sessions.exists():
            for session in registration.sessions.all():
                calendar.events.append(
                    IcsEvent(
                        uid=f"{event.uuid}-{session.pk}",
                        summary=f"{event.title}: {session.title}",
                        dtstart=session.start_at,
                        dtend=session.end_at,
                        location=location,
                        description=description,
                    )
                )
        else:
            calendar.events.append(
                IcsEvent(
                    uid=str(event.uuid),
                    summary=event.title,
                    dtstart=event.start_date,
                    dtend=event.end_date + timedelta(days=1),
                    location=location,
                    description=description,
                )
            )

        ics_content = IcsCalendarStream.calendar_to_ics(calendar)
        filename = f"{(slugify(event.title)[:100].strip('-') or 'event')}.ics"

        response = HttpResponse(ics_content, content_type="text/calendar")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
