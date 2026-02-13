"""Homepage JSON-LD schema."""

from typing import Any

from .base import BaseSchemaSerializer


class HomepageSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema graph for the homepage."""

    def to_graph(self, contents: dict[str, dict[str, str]]) -> dict[str, Any]:
        """Build the full JSON-LD graph for the homepage.

        :param contents: Nested dictionary of content values.
        :returns: Complete JSON-LD object with @context and @graph.
        """
        organization_node = self.get_organization_node()
        homepage_contents = contents.get("homepage", {})

        website_node: dict[str, Any] = {
            "@type": "WebSite",
            "@id": self._absolute_url("/"),
            "url": self._absolute_url("/"),
            "name": "RevEng AI",
            "mainEntity": {"@id": organization_node["@id"]},
            "description": homepage_contents.get("description", ""),
        }

        return {
            "@context": "https://schema.org",
            "@graph": [website_node, organization_node],
        }
