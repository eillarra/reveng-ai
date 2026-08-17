"""Main URL configuration for RevEngAI project."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django_for_agents.llms import LlmsTxtView


admin.autodiscover()

urlpatterns = [
    path("admin/", admin.site.urls),
    path("llms.txt", LlmsTxtView.as_view(), name="llms_txt"),
    path("", include("reveng_ai.site.urls")),
    path("u/", include("allauth.urls")),
]

if settings.DEBUG:
    try:
        import debug_toolbar

        urlpatterns = [
            path("__debug__/", include(debug_toolbar.urls)),
        ] + urlpatterns
        print("[urls.py] DEBUG=True, debug_toolbar registered")
    except ModuleNotFoundError:
        print("[urls.py] DEBUG=True, debug_toolbar NOT installed")
        pass

    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    urlpatterns += staticfiles_urlpatterns()
else:
    print("[urls.py] DEBUG=False, skipping debug_toolbar")
