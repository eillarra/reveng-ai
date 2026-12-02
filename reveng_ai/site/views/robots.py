"""Crawler rules for search engines and agents."""

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.views import View


class RobotsTxtView(View):
    """Serve crawler rules pointing at the current site's sitemap."""

    def get(self, request: HttpRequest) -> HttpResponse:
        """Render ``/robots.txt`` for the configured public site.

        :param request: The incoming HTTP request.
        :returns: Plain-text robots rules.
        """
        site_url = settings.SITE_URL.rstrip("/")
        content = "\n".join(
            [
                "User-agent: *",
                "Disallow: /admin/",
                "Disallow: /u/",
                "",
                f"Sitemap: {site_url}/sitemap.xml",
                "",
            ]
        )
        return HttpResponse(content, content_type="text/plain; charset=utf-8")
