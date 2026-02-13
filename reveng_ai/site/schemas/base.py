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

    def get_organization_stub(self) -> dict[str, str]:
        """Get a minimal @id-only reference to the RevEng AI organization.

        :returns: Schema.org node with only @id.
        """
        return {"@id": self._absolute_url("/#organization")}

    def get_organization_node(self, project_info: dict[str, str] | None = None) -> dict[str, Any]:
        """Get the RevEng AI organization/project schema node.

        :param project_info: Optional dict with project metadata (name, alternateName, summary, description).
        :returns: Schema.org node with dual Organization + ResearchProject type.
        """
        info = project_info or {}
        node: dict[str, Any] = {
            "@type": ["ResearchOrganization", "ResearchProject"],
            "@id": self._absolute_url("/#organization"),
            "name": info.get("name", "RevEng AI"),
            "url": self._absolute_url("/"),
            "funder": {
                "@type": "Organization",
                "name": "Agentschap Innoveren & Ondernemen",
                "alternateName": "VLAIO",
                "url": "https://www.vlaio.be/",
                "sameAs": [
                    "https://www.wikidata.org/entity/Q59677883",
                    "https://www.linkedin.com/company/agentschap-innoveren-ondernemen/",
                ],
            },
            "funding": {
                "@type": "Grant",
                "name": "COOCK",
                "identifier": "HBC.2025.0619",
                "funder": {"@type": "Organization", "name": "VLAIO", "url": "https://www.vlaio.be/"},
            },
            "member": [
                {
                    "@type": ["CollegeOrUniversity", "Organization"],
                    "name": "Ghent University",
                    "alternateName": "UGent",
                    "url": "https://www.ugent.be/",
                    "sameAs": [
                        "https://www.wikidata.org/entity/Q1137665",
                        "https://www.linkedin.com/school/ghent-university/",
                    ],
                },
                {
                    "@type": ["CollegeOrUniversity", "Organization"],
                    "name": "KU Leuven",
                    "url": "https://www.kuleuven.be/",
                    "sameAs": [
                        "https://www.wikidata.org/entity/Q170770",
                        "https://www.linkedin.com/school/ku-leuven/",
                    ],
                },
            ],
        }

        if info.get("alternateName"):
            node["alternateName"] = info["alternateName"]
        if info.get("description"):
            node["description"] = info["description"]

        return node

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
