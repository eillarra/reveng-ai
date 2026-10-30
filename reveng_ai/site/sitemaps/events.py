"""Sitemap for events."""

from datetime import datetime

from django.contrib.sitemaps import Sitemap
from django.db.models import QuerySet

from reveng_ai.models import Event


class EventsSitemap(Sitemap):
    """Sitemap for event pages."""

    changefreq = "weekly"
    priority = 0.8

    def items(self) -> QuerySet[Event]:
        """Return all events ordered by start date.

        :returns: QuerySet of events.
        """
        return Event.objects.order_by("-start_date")

    def location(self, obj: Event) -> str:
        """Return the URL for an event.

        :param obj: An Event instance.
        :returns: The absolute URL path.
        """
        return obj.get_absolute_url()

    def lastmod(self, obj: Event) -> datetime:
        """Return the last modification date.

        :param obj: An Event instance.
        :returns: The updated_at timestamp.
        """
        return obj.updated_at
