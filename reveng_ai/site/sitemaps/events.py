"""Sitemap for events."""

from typing import Any

from django.contrib.sitemaps import Sitemap

from reveng_ai.models import Event


class EventsSitemap(Sitemap):
    """Sitemap for event pages."""

    changefreq = "weekly"
    priority = 0.8

    def items(self) -> Any:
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

    def lastmod(self, obj: Event) -> Any:
        """Return the last modification date.

        :param obj: An Event instance.
        :returns: The updated_at timestamp.
        """
        return obj.updated_at
