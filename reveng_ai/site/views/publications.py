"""Publication list view."""

from typing import Any

from django.http import HttpRequest, HttpResponse

from reveng_ai.models import Publication
from reveng_ai.site.schemas.publications import PublicationsCollectionSchema

from .base import WebView


class PublicationListView(WebView):
    """Public list of all publications, grouped by own vs. external."""

    template_name = "publications/list.html"
    page_title = "Publications — RevEngAI"
    schema_class = PublicationsCollectionSchema
    llms_kind = "Publications"
    llms_description = "RevEngAI and related publications."
    llms_priority = 40

    def get_agent_metadata(self, request: HttpRequest, context: dict[str, Any]) -> dict[str, str]:
        """Build publication-list metadata for markdown frontmatter.

        :param request: The incoming HTTP request.
        :param context: Context dictionary for the current response.
        :returns: Metadata dictionary for agent-oriented outputs.
        """
        metadata = super().get_agent_metadata(request, context)
        metadata["kind"] = "publications"
        metadata.setdefault("description", self.llms_description)
        return metadata

    def get(self, request: HttpRequest) -> HttpResponse:
        """Render the publications list page.

        :param request: The incoming HTTP request.
        :returns: Rendered response with own and external publications.
        """
        own = Publication.objects.filter(is_own=True)
        external = Publication.objects.filter(is_own=False)
        return self.render(
            request,
            {"own_publications": own, "external_publications": external},
            own_publications=own,
            external_publications=external,
        )
