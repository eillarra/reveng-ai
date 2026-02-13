"""Homepage view."""

from typing import Any

from django.http import HttpRequest

from reveng_ai.site.schemas.homepage import HomepageSchema

from .base import WebView


class HomepageView(WebView):
    """Homepage view rendering content from the Content model."""

    template_name = "homepage.html"
    page_title = "RevEng AI"
    contents_startswith = "homepage."
    schema_class = HomepageSchema

    def get(self, request: HttpRequest) -> Any:
        return self.render(request)
