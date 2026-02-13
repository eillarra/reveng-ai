"""Homepage view."""

from typing import Any

from django.http import HttpRequest
from django.utils import timezone

from reveng_ai.models import Event
from reveng_ai.site.schemas.homepage import HomepageSchema

from .base import WebView


class HomepageView(WebView):
    """Homepage view rendering content from the Content model."""

    template_name = "homepage.html"
    page_title = "RevEng AI"
    contents_startswith = "homepage."
    schema_class = HomepageSchema

    def get_page_title(self) -> str:
        """Use the project alternate name as the page title."""
        contents = self.get_contents()
        return contents.get("reveng_ai", {}).get("alternateName", "RevEng AI")

    def get(self, request: HttpRequest) -> Any:
        """Display the homepage with the next upcoming event."""
        today = timezone.now().date()
        upcoming_event = Event.objects.filter(end_date__gte=today).order_by("start_date").first()
        return self.render(request, {"upcoming_event": upcoming_event})
