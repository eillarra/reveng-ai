"""URL configuration for RevEng AI site."""

from django.contrib.sitemaps import views as sitemap_views
from django.urls import path

from .sitemaps import PagesSitemap
from .views import (
    HomepageView,
    RegistrationCreateView,
    RegistrationDeletedView,
    RegistrationDeleteView,
    RegistrationManageView,
    RegistrationSuccessView,
)


sitemaps = {
    "pages": PagesSitemap,
}

urlpatterns = [
    path("", HomepageView.as_view(), name="homepage"),
    path("register/", RegistrationCreateView.as_view(), name="registration_create"),
    path("register/deleted/", RegistrationDeletedView.as_view(), name="registration_deleted"),
    path("register/<uuid:uuid>/", RegistrationManageView.as_view(), name="registration_manage"),
    path("register/<uuid:uuid>/success/", RegistrationSuccessView.as_view(), name="registration_success"),
    path("register/<uuid:uuid>/delete/", RegistrationDeleteView.as_view(), name="registration_delete"),
    # sitemaps
    path("sitemap.xml", sitemap_views.index, {"sitemaps": sitemaps}, name="django.contrib.sitemaps.views.index"),
    path(
        "sitemap-<slug:section>.xml",
        sitemap_views.sitemap,
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
]
