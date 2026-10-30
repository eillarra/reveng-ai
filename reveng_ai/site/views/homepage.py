"""Homepage view."""

from typing import Any

from django.http import HttpRequest, HttpResponse
from django.utils import timezone

from reveng_ai.models import Event
from reveng_ai.site.schemas.homepage import HomepageSchema

from .base import WebView


class HomepageView(WebView):
    """Homepage view rendering content from the Content model."""

    template_name = "homepage.html"
    page_title = "RevEngAI"
    contents_startswith = "homepage."
    schema_class = HomepageSchema
    enable_dev_toggle = True
    llms_kind = "Homepage"
    llms_description = "Landing page for RevEngAI project overview and upcoming events."
    llms_priority = 10

    def get_page_title(self) -> str:
        """Use the project alternate name as the page title."""
        contents = self.get_contents()
        return contents.get("reveng_ai", {}).get("alternateName", "RevEngAI")

    def get_agent_metadata(self, request: HttpRequest, context: dict[str, Any]) -> dict[str, str]:
        """Build homepage metadata shared by markdown frontmatter and schema helpers.

        :param request: The incoming HTTP request.
        :param context: Context dictionary for the current response.
        :returns: Metadata dictionary for agent-oriented outputs.
        """
        metadata = super().get_agent_metadata(request, context)
        metadata["kind"] = "homepage"

        contents = context.get("contents", {})
        if not isinstance(contents, dict):
            return metadata

        project_info = contents.get("reveng_ai", {})
        if not isinstance(project_info, dict):
            return metadata

        summary = project_info.get("summary")
        if isinstance(summary, str) and summary:
            metadata["description"] = summary

        return metadata

    def get(self, request: HttpRequest) -> HttpResponse:
        """Display the homepage with the next upcoming event."""
        today = timezone.now().date()
        upcoming_event = Event.objects.filter(end_date__gte=today).order_by("start_date").first()
        return self.render(request, {"upcoming_event": upcoming_event})
