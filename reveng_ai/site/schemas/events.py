"""Event JSON-LD schemas."""

from typing import Any

from django.db.models import QuerySet
from django.http import HttpRequest

from reveng_ai.models import Event

from .base import BaseSchemaSerializer


class EventSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema graph for an event detail page."""

    def __init__(self, request: HttpRequest, event: Event) -> None:
        super().__init__(request)
        self.event = event

    def to_stub(self) -> dict[str, Any]:
        """Build a minimal Event node suitable for use in list contexts.

        :returns: Schema.org Event dict with @id, url, name, and startDate.
        """
        return {
            "@type": "Event",
            "@id": self._absolute_url(self.event.get_permanent_id_url()),
            "url": self._absolute_url(self.event.get_absolute_url()),
            "name": self.event.title,
            "startDate": self.event.start_date.isoformat(),
        }

    def to_graph(self, contents: dict[str, dict[str, str]] | None = None) -> dict[str, Any]:
        """Build the full JSON-LD graph for an event page.

        :param contents: Unused, kept for interface compatibility.
        :returns: Complete JSON-LD object with @context and @graph.
        """
        event_node = self.event.to_schema_org()
        event_node.update(self.to_stub())

        if not self.event.is_external:
            event_node["organizer"] = self.get_organization_stub()

        return {
            "@context": "https://schema.org",
            "@graph": [
                event_node,
                self.get_webpage_breadcrumb_list([("Home", "/"), ("Events", "/events/"), (self.event.title, None)]),
            ],
        }


class EventsCollectionSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema graph for the events list page."""

    def _to_list_items(self, events: QuerySet[Event], offset: int = 0) -> list[dict[str, Any]]:
        """Build a schema.org ListItem array from an event queryset.

        :param events: Queryset of events to serialize.
        :param offset: Starting position offset for numbering.
        :returns: List of ListItem dicts.
        """
        return [
            {
                "@type": "ListItem",
                "position": offset + i + 1,
                "item": EventSchema(self.request, event).to_stub(),
            }
            for i, event in enumerate(events)
        ]

    def to_graph(
        self,
        contents: dict[str, dict[str, str]],
        upcoming_events: QuerySet[Event] | None = None,
        past_events: QuerySet[Event] | None = None,
    ) -> dict[str, Any]:
        """Build the full JSON-LD graph for the events collection page.

        :param contents: Nested dictionary of content values.
        :param upcoming_events: Queryset of upcoming events.
        :param past_events: Queryset of past events.
        :returns: Complete JSON-LD object with @context and @graph.
        """
        upcoming_items = self._to_list_items(upcoming_events) if upcoming_events else []
        past_items = self._to_list_items(past_events, offset=len(upcoming_items)) if past_events else []
        all_items = upcoming_items + past_items

        itemlist_node: dict[str, Any] = {
            "@type": "ItemList",
            "@id": self._reverse("event_list") + "#event-list",
            "name": "RevEngAI events",
            "numberOfItems": len(all_items),
            "itemListElement": all_items,
        }

        collectionpage_node: dict[str, Any] = {
            "@type": "CollectionPage",
            "@id": self._reverse("event_list"),
            "url": self._reverse("event_list"),
            "name": "Events",
            "mainEntity": {"@id": itemlist_node["@id"]},
            "isPartOf": {"@id": self._absolute_url("/")},
            "breadcrumb": self.get_webpage_breadcrumb_list([("Home", "/"), ("Events", None)]),
        }

        return {
            "@context": "https://schema.org",
            "@graph": [collectionpage_node, itemlist_node],
        }
