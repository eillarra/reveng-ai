"""Publication list view."""

from django.http import HttpRequest, HttpResponse

from reveng_ai.models import Publication
from reveng_ai.site.schemas.publications import PublicationsCollectionSchema

from .base import WebView


class PublicationListView(WebView):
    """Public list of all publications, grouped by own vs. external."""

    template_name = "publications/list.html"
    page_title = "Publications — RevEngAI"
    schema_class = PublicationsCollectionSchema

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
