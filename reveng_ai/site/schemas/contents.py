"""Blog post JSON-LD schemas."""

from typing import Any

from django.db.models import QuerySet
from django.http import HttpRequest

from reveng_ai.models import Post

from .base import BaseSchemaSerializer


class PostSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema graph for a blog post detail page."""

    def __init__(self, request: HttpRequest, post: Post) -> None:
        super().__init__(request)
        self.post = post

    def to_stub(self) -> dict[str, Any]:
        """Build a minimal BlogPosting node suitable for use in list contexts.

        :returns: Schema.org BlogPosting dict with @id, url, name, and optional datePublished.
        """
        node: dict[str, Any] = {
            "@type": "BlogPosting",
            "@id": self._absolute_url(self.post.get_permanent_id_url()),
            "url": self._absolute_url(self.post.get_absolute_url()),
            "name": self.post.title,
        }

        if self.post.published_at:
            node["datePublished"] = self.post.published_at.isoformat()

        return node

    def to_graph(self, contents: dict[str, dict[str, str]] | None = None) -> dict[str, Any]:
        """Build the full JSON-LD graph for a blog post detail page.

        :param contents: Unused, kept for interface compatibility.
        :returns: Complete JSON-LD object with @context and @graph.
        """
        blogposting_node = self.to_stub()
        blogposting_node.update(
            {
                "headline": self.post.title,
                "isPartOf": {"@id": self._reverse("post_list")},
                "publisher": self.get_organization_stub(),
            }
        )

        if self.post.author:
            blogposting_node["author"] = {
                "@type": "Person",
                "name": self.post.author.get_full_name() or self.post.author.username,
            }

        if self.post.content:
            blogposting_node["description"] = self.post.content[:200].strip()

        return {
            "@context": "https://schema.org",
            "@graph": [
                blogposting_node,
                self.get_webpage_breadcrumb_list([("Home", "/"), ("Blog", "/blog/"), (self.post.title, None)]),
            ],
        }


class PostsCollectionSchema(BaseSchemaSerializer):
    """Generates the JSON-LD schema graph for the blog post list page."""

    def to_graph(
        self,
        contents: dict[str, dict[str, str]],
        posts: QuerySet[Post] | None = None,
    ) -> dict[str, Any]:
        """Build the full JSON-LD graph for the post collection page.

        :param contents: Nested dictionary of content values.
        :param posts: Queryset of published posts.
        :returns: Complete JSON-LD object with @context and @graph.
        """
        items = [
            {
                "@type": "ListItem",
                "position": i + 1,
                "item": PostSchema(self.request, post).to_stub(),
            }
            for i, post in enumerate(posts or [])
        ]

        itemlist_node: dict[str, Any] = {
            "@type": "ItemList",
            "@id": self._reverse("post_list") + "#post-list",
            "name": "RevEngAI Blog",
            "numberOfItems": len(items),
            "itemListElement": items,
        }

        collectionpage_node: dict[str, Any] = {
            "@type": "CollectionPage",
            "@id": self._reverse("post_list"),
            "url": self._reverse("post_list"),
            "name": "Blog",
            "isPartOf": {"@id": self._absolute_url("/")},
            "mainEntity": {"@id": itemlist_node["@id"]},
            "breadcrumb": self.get_webpage_breadcrumb_list([("Home", "/"), ("Blog", None)]),
        }

        return {
            "@context": "https://schema.org",
            "@graph": [collectionpage_node, itemlist_node],
        }
