"""Base schema.org serializer class for JSON-LD output."""

from typing import Any

from django.http import HttpRequest
from django.urls import reverse


class BaseSchemaSerializer:
    """Base class for generating schema.org JSON-LD structures."""

    def __init__(self, request: HttpRequest) -> None:
        self.request = request

    def _absolute_url(self, path: str) -> str:
        """Build an absolute URL from a relative path.

        :param path: Relative URL path.
        :returns: Full absolute URL.
        """
        return self.request.build_absolute_uri(path)

    def _reverse(self, name: str, *args: Any, **kwargs: Any) -> str:
        """Reverse a URL name and return as absolute URL.

        :param name: URL pattern name.
        :returns: Full absolute URL for the named route.
        """
        return self.request.build_absolute_uri(reverse(name, args=args, kwargs=kwargs))

    def get_organization_node(self) -> dict[str, Any]:
        """Get the RevEng AI organization schema node.

        :returns: Schema.org Organization node.
        """
        return {
            "@type": "ResearchOrganization",
            "@id": self._absolute_url("/#organization"),
            "name": "RevEng AI",
            "url": self._absolute_url("/"),
        }

    def get_webpage_breadcrumb_list(self, items: list[tuple[str, str | None]]) -> dict[str, Any]:
        """Build a BreadcrumbList from a list of (name, url) tuples.

        :param items: List of (name, url) tuples; url may be None for the current page.
        :returns: Schema.org BreadcrumbList node.
        """
        breadcrumbs: list[dict[str, Any]] = []

        for i, (name, url) in enumerate(items):
            item: dict[str, Any] = {"@type": "ListItem", "position": i + 1, "name": name}
            if isinstance(url, str):
                item["item"] = self.request.build_absolute_uri(url)
            breadcrumbs.append(item)

        return {
            "@type": "BreadcrumbList",
            "itemListElement": breadcrumbs,
        }
