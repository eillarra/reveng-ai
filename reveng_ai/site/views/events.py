"""Event views."""

import json
from typing import Any

from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone

from reveng_ai.models import Event
from reveng_ai.site.schemas.events import EventSchema, EventsCollectionSchema

from .base import WebView


class EventListView(WebView):
    """List of upcoming and past events."""

    template_name = "events/list.html"
    page_title = "Events — RevEng AI"
    schema_class = EventsCollectionSchema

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

    def get_event(self, uuid: Any) -> Event:
        """Fetch the event or raise 404.

        :param uuid: The event UUID.
        :returns: The Event instance.
        """
        return get_object_or_404(Event.objects.select_related("place").prefetch_related("sessions"), uuid=uuid)

    def get(self, request: HttpRequest, uuid: Any) -> HttpResponse:
        """Display the event detail page."""
        event = self.get_event(uuid)
        contents = self.get_contents()
        schema = EventSchema(request, event)
        return self.render(
            request,
            {
                "event": event,
                "sessions": event.sessions.all(),
                "schema_json": json.dumps(schema.to_graph(contents)),
            },
        )

    def get_page_title(self) -> str:
        return "Event — RevEng AI"
