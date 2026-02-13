"""Registration views."""

from typing import Any

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from ical.calendar import Calendar
from ical.calendar_stream import IcsCalendarStream
from ical.event import Event as IcsEvent

from reveng_ai.models import Event, Registration
from reveng_ai.services.email import send_registration_confirmation
from reveng_ai.site.forms import RegistrationForm

from .base import WebView


class RegistrationCreateView(WebView):
    """View for creating a new event registration.

    Scoped to a specific event via its UUID in the URL.  Validates that
    registration is currently open before accepting submissions.
    """

    template_name = "registration/form.html"
    page_title = "Registration — RevEng AI"
    contents_startswith = "registration."

    def get_event(self, uuid: Any) -> Event:
        """Fetch the event and verify registration is open.

        :param uuid: The event UUID.
        :returns: The Event instance.
        :raises Http404: If the event does not exist or is not open.
        """
        event = get_object_or_404(Event.objects.select_related("place").prefetch_related("sessions"), uuid=uuid)
        if not event.is_open or event.is_external:
            raise Http404
        return event

    def get(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        """Display the registration form for the event."""
        event = self.get_event(uuid)
        form = RegistrationForm(event=event)
        return self.render(request, {"form": form, "event": event})

    def post(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        """Process the registration form submission."""
        event = self.get_event(uuid)
        form = RegistrationForm(request.POST, event=event)

        if not form.is_valid():
            return self.render(request, {"form": form, "event": event})

        registration = form.save()
        send_registration_confirmation(registration, request)
        return redirect("registration_success", uuid=registration.uuid)


class RegistrationSuccessView(WebView):
    """Confirmation page shown after successful registration."""

    template_name = "registration/success.html"
    page_title = "Registration Sent — RevEng AI"
    contents_startswith = "registration."

    def get(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        registration = get_object_or_404(Registration.objects.select_related("event"), uuid=uuid)
        return self.render(request, {"registration": registration})


class RegistrationManageView(WebView):
    """View for managing a registration via its unique link."""

    template_name = "registration/manage.html"
    page_title = "Manage Registration — RevEng AI"
    contents_startswith = "registration."

    def get(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        registration = get_object_or_404(
            Registration.objects.select_related("event").prefetch_related("sessions"), uuid=uuid
        )

        if not registration.is_confirmed:
            registration.is_confirmed = True
            registration.save(update_fields=["is_confirmed"])

        form = RegistrationForm(instance=registration)
        return self.render(request, {"registration": registration, "form": form})

    def post(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        registration = get_object_or_404(
            Registration.objects.select_related("event").prefetch_related("sessions"), uuid=uuid
        )
        form = RegistrationForm(request.POST, instance=registration)

        updated = form.is_valid()
        if updated:
            form.save()

        return self.render(
            request,
            {
                "registration": registration,
                "form": form,
                "updated": updated,
            },
        )


class RegistrationDeleteView(WebView):
    """View for deleting a registration."""

    def post(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        registration = get_object_or_404(Registration, uuid=uuid)
        registration.delete()
        return redirect("registration_deleted")


class RegistrationDeletedView(WebView):
    """Static page confirming a registration has been deleted."""

    template_name = "registration/deleted.html"
    page_title = "Registration Deleted — RevEng AI"
    contents_startswith = "registration."

    def get(self, request: HttpRequest) -> HttpResponse:
        return self.render(request)


class RegistrationCalendarView(View):
    """Download an iCal (.ics) file for a registration's event sessions."""

    def get(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        """Generate and return an .ics file with the registrant's sessions.

        :param request: The HTTP request.
        :param uuid: The registration UUID.
        :returns: An .ics file download response.
        """
        registration = get_object_or_404(
            Registration.objects.select_related("event__place").prefetch_related("sessions"),
            uuid=uuid,
        )
        event = registration.event

        calendar = Calendar()
        location = event.location_display

        for session in registration.sessions.all():
            ics_event = IcsEvent(
                summary=f"{event.title}: {session.title}",
                dtstart=session.start_at,
                dtend=session.end_at,
                location=location,
                description=event.summary or event.description[:200],
            )
            calendar.events.append(ics_event)

        ics_content = IcsCalendarStream.calendar_to_ics(calendar)
        filename = f"{event.title.lower().replace(' ', '-')}.ics"

        response = HttpResponse(ics_content, content_type="text/calendar")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
