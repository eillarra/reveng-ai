"""URL configuration for RevEng AI site."""

from django.contrib.sitemaps import views as sitemap_views
from django.urls import path

from .sitemaps import EventsSitemap, PagesSitemap
from .views import (
    EventDetailView,
    EventListView,
    HomepageView,
    RegistrationCalendarView,
    RegistrationCreateView,
    RegistrationDeletedView,
    RegistrationDeleteView,
    RegistrationManageView,
    RegistrationSuccessView,
    ResendConfirmationView,
)


sitemaps = {
    "pages": PagesSitemap,
    "events": EventsSitemap,
}

urlpatterns = [
    path("", HomepageView.as_view(), name="homepage"),
    path("events/", EventListView.as_view(), name="event_list"),
    path("events/<uuid:uuid>/", EventDetailView.as_view(), name="event_detail"),
    path("events/<uuid:uuid>/register/", RegistrationCreateView.as_view(), name="registration_create"),
    path("events/<uuid:uuid>/register/resend/", ResendConfirmationView.as_view(), name="registration_resend"),
    path("register/deleted/", RegistrationDeletedView.as_view(), name="registration_deleted"),
    path("register/<uuid:uuid>/", RegistrationManageView.as_view(), name="registration_manage"),
    path("register/<uuid:uuid>/success/", RegistrationSuccessView.as_view(), name="registration_success"),
    path("register/<uuid:uuid>/calendar/", RegistrationCalendarView.as_view(), name="registration_calendar"),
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
