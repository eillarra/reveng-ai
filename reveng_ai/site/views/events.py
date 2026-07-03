"""Event views."""

import json
from typing import Any

from django.contrib.contenttypes.models import ContentType
from django.core import signing
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from reveng_ai.models import Event, File, Registration, Session
from reveng_ai.site.schemas.events import EventSchema, EventsCollectionSchema
from reveng_ai.site.views.files import REGISTRATION_FILE_ACCESS_SALT

from .base import WebView


EVENT_REGISTRATION_ACCESS_SALT = "event-registration-access"


class EventListView(WebView):
    """List of upcoming and past events."""

    template_name = "events/list.html"
    page_title = "Events — RevEngAI"
    schema_class = EventsCollectionSchema
    enable_dev_toggle = True
    llms_kind = "Events"
    llms_description = "Collection page listing upcoming and past RevEngAI events."
    llms_priority = 20

    def get_agent_metadata(self, request: HttpRequest, context: dict[str, Any]) -> dict[str, str]:
        """Build events-list metadata shared by markdown frontmatter and schema helpers.

        :param request: The incoming HTTP request.
        :param context: Context dictionary for the current response.
        :returns: Metadata dictionary for agent-oriented outputs.
        """
        metadata = super().get_agent_metadata(request, context)
        metadata["kind"] = "events"
        metadata.setdefault("description", "Upcoming and past RevEngAI events.")
        return metadata

    def get(self, request: HttpRequest) -> HttpResponse:
        """Display upcoming and past events."""
        today = timezone.now().date()
        upcoming = Event.objects.filter(end_date__gte=today).order_by("start_date")
        past = Event.objects.filter(end_date__lt=today).order_by("-start_date")
        return self.render(
            request,
            {"upcoming_events": upcoming, "past_events": past},
            upcoming_events=upcoming,
            past_events=past,
        )


class EventDetailView(WebView):
    """Detail page for a single event with JSON-LD schema."""

    template_name = "events/detail.html"
    enable_dev_toggle = True
    include_in_llms = False
    llms_kind = "Events"
    llms_description = "Detail page for a specific event."
    llms_priority = 30

    def get_agent_metadata(self, request: HttpRequest, context: dict[str, Any]) -> dict[str, str]:
        """Build event-detail metadata shared by markdown frontmatter and schema helpers.

        :param request: The incoming HTTP request.
        :param context: Context dictionary for the current response.
        :returns: Metadata dictionary for agent-oriented outputs.
        """
        metadata = super().get_agent_metadata(request, context)
        metadata["kind"] = "event"

        event = context.get("event")
        if isinstance(event, Event):
            metadata["title"] = event.title
            if event.summary:
                metadata["description"] = event.summary

        return metadata

    @method_decorator(never_cache)
    def dispatch(self, request, *args, **kwargs):
        """Disable per-site cache for permission-sensitive event detail responses."""
        return super().dispatch(request, *args, **kwargs)

    def get_event(self, uuid: Any) -> Event:
        """Fetch the event or raise 404.

        :param uuid: The event UUID.
        :returns: The Event instance.
        """
        return get_object_or_404(Event.objects.select_related("place").prefetch_related("sessions"), uuid=uuid)

    @staticmethod
    def _get_registration_from_token(request: HttpRequest, event: Event) -> Registration | None:
        """Resolve a registration from an optional signed event token.

        :param request: Incoming HTTP request.
        :param event: Event being viewed.
        :returns: Matching registration or None.
        """
        token = request.GET.get("rt", "")
        if not token:
            return None

        try:
            registration_uuid = signing.loads(token, salt=EVENT_REGISTRATION_ACCESS_SALT, max_age=7 * 24 * 3600)
        except signing.BadSignature:
            return None

        return (
            Registration.objects.filter(uuid=registration_uuid, event=event, is_confirmed=True, has_spot=True)
            .prefetch_related("sessions")
            .first()
        )

    @staticmethod
    def _registration_file_url(file_uuid: str, registration_uuid: str) -> str:
        """Build registration-token file URL for non-account participants."""
        token = signing.dumps(
            {
                "file": file_uuid,
                "registration": registration_uuid,
            },
            salt=REGISTRATION_FILE_ACCESS_SALT,
        )
        return reverse("registration_media_file", kwargs={"uuid": file_uuid}) + f"?t={token}"

    def get(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        """Display the event detail page."""
        event = self.get_event(uuid)
        registration = self._get_registration_from_token(request, event)
        sessions = list(event.sessions.all())
        session_files_by_id: dict[int, list[File]] = {}

        if sessions:
            session_content_type = ContentType.objects.get_for_model(Session)
            session_files = File.objects.filter(
                content_type=session_content_type,
                object_id__in=[session.pk for session in sessions],
            ).prefetch_related("allowed_groups")
            for file_obj in session_files:
                session_files_by_id.setdefault(file_obj.object_id, []).append(file_obj)

        for session in sessions:
            visible_files = []
            for file_obj in session_files_by_id.get(session.pk, []):
                file_obj.display_name = file_obj.label or file_obj.file.name.split("/")[-1]

                if file_obj.is_public or file_obj.is_accessible_by_user(request.user):
                    file_obj.programme_url = file_obj.url
                    visible_files.append(file_obj)
                    continue

                if registration and file_obj.is_accessible_by_registration(registration):
                    file_obj.programme_url = self._registration_file_url(str(file_obj.uuid), str(registration.uuid))
                    visible_files.append(file_obj)

            session.visible_files = visible_files

        contents = self.get_contents()
        schema = EventSchema(request, event)
        schema_graph = schema.to_graph(contents)
        return self.render(
            request,
            {
                "event": event,
                "sessions": sessions,
                "schema": schema_graph,
                "schema_json": json.dumps(schema_graph),
            },
        )

    def get_page_title(self) -> str:
        return "Event — RevEngAI"
