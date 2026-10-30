"""Publication JSON-LD schemas."""

from typing import Any

from django.db.models import QuerySet
from django.http import HttpRequest

from reveng_ai.models import Publication

from .base import BaseSchemaSerializer


class PublicationSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema for a single publication."""

    def __init__(self, request: HttpRequest, publication: Publication) -> None:
        super().__init__(request)
        self.publication = publication

    def to_stub(self) -> dict[str, Any]:
        """Build a minimal ScholarlyArticle node suitable for use in list contexts.

        :returns: Schema.org ScholarlyArticle dict with @id, name, author, and optional fields.
        """
        list_url = self._reverse("publication_list")
        pub = self.publication
        node: dict[str, Any] = {
            "@type": "ScholarlyArticle",
            "@id": f"{list_url}#publication-{pub.pk}",
            "name": pub.title,
            "author": [{"@type": "Person", "name": name.strip()} for name in pub.authors.split(",") if name.strip()],
        }

        if pub.year:
            node["datePublished"] = str(pub.year)
        if pub.venue:
            node["isPartOf"] = {"@type": "Periodical", "name": pub.venue}
        if pub.doi_url:
            node["url"] = pub.doi_url
            node["identifier"] = {"@type": "PropertyValue", "propertyID": "DOI", "value": pub.doi}
        elif pub.url:
            node["url"] = pub.url

        return node

    def to_graph(self, contents: dict[str, dict[str, str]] | None = None) -> dict[str, Any]:
        """Build the full JSON-LD graph for a publication (embedded in collection page).

        :param contents: Unused, kept for interface compatibility.
        :returns: Complete JSON-LD object with @context and @graph.
        """
        node = self.to_stub()

        if self.publication.abstract:
            node["description"] = self.publication.abstract

        node["publisher"] = self.get_organization_stub()

        return {
            "@context": "https://schema.org",
            "@graph": [
                node,
                self.get_webpage_breadcrumb_list([("Home", "/"), ("Publications", None)]),
            ],
        }


class PublicationsCollectionSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema graph for the publications list page."""

    def to_graph(
        self,
        contents: dict[str, dict[str, str]],
        own_publications: QuerySet[Publication] | None = None,
        external_publications: QuerySet[Publication] | None = None,
    ) -> dict[str, Any]:
        """Build the full JSON-LD graph for the publications collection page.

        :param contents: Nested dictionary of content values.
        :param own_publications: Queryset of own (team-authored) publications.
        :param external_publications: Queryset of external reference publications.
        :returns: Complete JSON-LD object with @context and @graph.
        """
        all_pubs = list(own_publications or []) + list(external_publications or [])

        items = [
            {
                "@type": "ListItem",
                "position": i + 1,
                "item": PublicationSchema(self.request, pub).to_stub(),
            }
            for i, pub in enumerate(all_pubs)
        ]

        itemlist_node: dict[str, Any] = {
            "@type": "ItemList",
            "@id": self._reverse("publication_list") + "#publication-list",
            "name": "RevEngAI Publications",
            "numberOfItems": len(items),
            "itemListElement": items,
        }

        collectionpage_node: dict[str, Any] = {
            "@type": "CollectionPage",
            "@id": self._reverse("publication_list"),
            "url": self._reverse("publication_list"),
            "name": "Publications",
            "isPartOf": {"@id": self._absolute_url("/")},
            "mainEntity": {"@id": itemlist_node["@id"]},
            "breadcrumb": self.get_webpage_breadcrumb_list([("Home", "/"), ("Publications", None)]),
        }

        return {
            "@context": "https://schema.org",
            "@graph": [collectionpage_node, itemlist_node],
        }
