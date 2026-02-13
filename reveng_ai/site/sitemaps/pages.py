"""Sitemap for static pages."""

from typing import Any

from django.contrib.sitemaps import Sitemap
from django.urls import reverse


class PagesSitemap(Sitemap):
    """Sitemap for static pages."""

    changefreq = "weekly"
    priority = 1.0

    def items(self) -> list[str]:
        """Return a list of named URL patterns for static pages.

        :returns: List of URL pattern names.
        """
        return ["homepage"]

    def location(self, obj: Any) -> str:
        """Return the URL for a sitemap item.

        :param obj: A named URL pattern.
        :returns: The resolved URL path.
        """
        return reverse(obj)
