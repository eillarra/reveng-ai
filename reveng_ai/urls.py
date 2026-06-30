"""Main URL configuration for RevEngAI project."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path


admin.autodiscover()

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("reveng_ai.site.urls")),
    path("u/", include("allauth.urls")),
]

if settings.DEBUG:
    try:
        import debug_toolbar

        urlpatterns = [
            path("__debug__/", include(debug_toolbar.urls)),
        ] + urlpatterns
    except ModuleNotFoundError:
        pass

    from django.contrib.staticfiles.urls import staticfiles_urlpatterns

    urlpatterns += staticfiles_urlpatterns()
