"""Event JSON-LD schemas."""

from typing import Any

from django.db.models import QuerySet

from reveng_ai.models import Event

from .base import BaseSchemaSerializer


class EventsCollectionSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema graph for the events list page."""

    def _get_item_list(self, events: QuerySet[Event]) -> list[dict[str, Any]]:
        """Build a schema.org ListItem array from an event queryset.

        :param events: Queryset of events to serialize.
        :returns: List of ListItem dicts.
        """
        return [
            {
                "@type": "ListItem",
                "position": i + 1,
                "item": {
                    "@type": "Event",
                    "name": event.title,
                    "startDate": event.start_date.isoformat(),
                    "url": self._absolute_url(event.get_absolute_url()),
                },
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
        upcoming_items = self._get_item_list(upcoming_events) if upcoming_events else []
        past_items = self._get_item_list(past_events) if past_events else []

        itemlist_node: dict[str, Any] = {
            "@type": "ItemList",
            "@id": self._reverse("event_list") + "#event-list",
            "name": "RevEng AI events",
            "numberOfItems": len(upcoming_items) + len(past_items),
            "itemListElement": upcoming_items + past_items,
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


class EventSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema graph for an event detail page."""

    def __init__(self, request, event: Event) -> None:
        super().__init__(request)
        self.event = event

    def to_graph(self, contents: dict[str, dict[str, str]] | None = None) -> dict[str, Any]:
        """Build the full JSON-LD graph for an event page.

        :param contents: Unused, kept for interface compatibility.
        :returns: Complete JSON-LD object with @context and @graph.
        """
        event_node = self.event.to_schema_org()
        event_node["@id"] = self._absolute_url(self.event.get_absolute_url())
        event_node["url"] = event_node["@id"]

        if not self.event.is_external:
            event_node["organizer"] = self.get_organization_stub()

        breadcrumbs = self.get_webpage_breadcrumb_list(
            [
                ("Home", "/"),
                ("Events", "/events/"),
                (self.event.title, None),
            ]
        )

        return {
            "@context": "https://schema.org",
            "@graph": [event_node, breadcrumbs],
        }
