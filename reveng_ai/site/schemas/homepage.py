"""Homepage JSON-LD schema."""

from typing import Any

from .base import BaseSchemaSerializer


class HomepageSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema graph for the homepage."""

    def to_graph(self, contents: dict[str, dict[str, str]], **kwargs: Any) -> dict[str, Any]:
        """Build the full JSON-LD graph for the homepage.

        :param contents: Nested dictionary of content values.
        :returns: Complete JSON-LD object with @context and @graph.
        """
        project_info = contents.get("reveng_ai", {})
        organization_node = self.get_organization_node(project_info)

        website_node: dict[str, Any] = {
            "@type": "WebSite",
            "@id": self._absolute_url("/"),
            "url": self._absolute_url("/"),
            "name": project_info.get("alternateName", "RevEng AI"),
            "mainEntity": {"@id": organization_node["@id"]},
            "hasPart": [
                {
                    "@type": "CollectionPage",
                    "@id": self._reverse("event_list"),
                    "name": "Events",
                },
            ],
        }

        if project_info.get("summary"):
            website_node["description"] = project_info["summary"]

        return {
            "@context": "https://schema.org",
            "@graph": [website_node, organization_node],
        }
