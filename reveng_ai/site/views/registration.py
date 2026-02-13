"""Registration views."""

from typing import Any

from django.conf import settings
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect

from reveng_ai.models import Registration
from reveng_ai.services.email import send_registration_confirmation
from reveng_ai.site.forms import RegistrationForm

from .base import WebView


def _validate_registration_code(request: HttpRequest) -> None:
    """Raise Http404 if the registration code in the query string is missing or invalid."""
    if request.GET.get("code") != settings.REGISTRATION_CODE:
        raise Http404


class RegistrationCreateView(WebView):
    """View for creating a new kick-off registration (requires a valid code)."""

    template_name = "registration/form.html"
    page_title = "Kick-off Registration — RevEng AI"
    contents_startswith = "registration."

    def get(self, request: HttpRequest) -> HttpResponse:
        _validate_registration_code(request)
        return self.render(request, {"form": RegistrationForm()})

    def post(self, request: HttpRequest) -> HttpResponse:
        _validate_registration_code(request)
        form = RegistrationForm(request.POST)

        if not form.is_valid():
            return self.render(request, {"form": form})

        registration = form.save()
        send_registration_confirmation(registration)
        return redirect("registration_success", uuid=registration.uuid)


class RegistrationSuccessView(WebView):
    """Confirmation page shown after successful registration."""

    template_name = "registration/success.html"
    page_title = "Registration Sent — RevEng AI"
    contents_startswith = "registration."

    def get(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        registration = get_object_or_404(Registration, uuid=uuid)
        return self.render(request, {"registration": registration})


class RegistrationManageView(WebView):
    """View for managing a registration via its unique link."""

    template_name = "registration/manage.html"
    page_title = "Manage Registration — RevEng AI"
    contents_startswith = "registration."

    def get(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        registration = get_object_or_404(Registration, uuid=uuid)

        if not registration.is_confirmed:
            registration.is_confirmed = True
            registration.save(update_fields=["is_confirmed"])

        form = RegistrationForm(instance=registration)
        return self.render(request, {"registration": registration, "form": form})

    def post(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        registration = get_object_or_404(Registration, uuid=uuid)
        form = RegistrationForm(request.POST, instance=registration)

        if form.is_valid():
            form.save()

        return self.render(
            request,
            {
                "registration": registration,
                "form": form,
                "updated": form.is_valid(),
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
