"""Base view class with JSON-LD schema and content management."""

import json
from typing import Any

from django.http import HttpRequest, HttpResponse
from django_for_agents.views import ViewForAgents

from reveng_ai.models.contents import get_contents
from reveng_ai.site.schemas.base import BaseSchemaSerializer


class WebView(ViewForAgents):
    """Base view that automatically manages JSON-LD schemas and page contents.

    Subclasses can declare:
        template_name: str — the template to render.
        page_title: str — used for <title> and schema metadata.
        contents_startswith: str — prefix for loading Content objects (e.g. "homepage.").
        schema_class: type[BaseSchemaSerializer] | None — schema class with a `to_graph()` method.
    """

    template_name: str = ""
    page_title: str = "RevEngAI"
    contents_startswith: str = ""
    schema_class: type[BaseSchemaSerializer] | None = None

    def get_page_title(self) -> str:
        """Return the title used for ``<title>`` and schema metadata.

        :returns: The page title.
        """
        return self.page_title

    def get_contents(self) -> dict[str, dict[str, str]]:
        """Load the content entries visible on this page.

        :returns: Nested dictionary of content values.
        """
        contents = get_contents("reveng_ai.")
        if self.contents_startswith and self.contents_startswith != "reveng_ai.":
            contents.update(get_contents(self.contents_startswith))
        return contents

    def get_schema(self, request: HttpRequest, **kwargs: Any) -> dict[str, Any] | None:
        """Return the JSON-LD schema dict for this page, or None.

        Override in subclasses for custom schema logic. The default implementation
        instantiates `schema_class` and calls `to_graph(contents)` if a class is set.
        """
        if self.schema_class is None:
            return None
        contents = kwargs.pop("contents", {})
        return self.schema_class(request).to_graph(contents, **kwargs)

    def get_context_data(self, request: HttpRequest, **kwargs: Any) -> dict[str, Any]:
        """Build the template context with contents, schema, and page title.

        Subclasses should call `super().get_context_data(request, **kwargs)` and
        extend the returned dict rather than building context from scratch.
        """
        contents = self.get_contents()
        schema = self.get_schema(request, contents=contents, **kwargs)

        return {
            "page_title": self.get_page_title(),
            "contents": contents,
            "schema": schema,
            "schema_json": json.dumps(schema) if schema else None,
            **self.get_agent_ready_context(request),
        }

    def render(self, request: HttpRequest, extra_context: dict[str, Any] | None = None, **kwargs: Any) -> HttpResponse:
        """Render the template with the full context.

        :param request: The incoming HTTP request.
        :param extra_context: Additional context to merge (overrides base context).
        :returns: Rendered HTTP response.
        """
        context = self.get_context_data(request, **kwargs)
        if extra_context:
            context.update(extra_context)
        return self.render_to_response(context)
