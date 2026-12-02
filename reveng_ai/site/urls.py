"""URL configuration for RevEngAI site."""

from django.contrib.sitemaps import views as sitemap_views
from django.urls import path

from .sitemaps import EventsSitemap, PagesSitemap
from .views import (
    EventDetailView,
    EventListView,
    HomepageView,
    MediaFileView,
    PostDetailView,
    PostListView,
    PostRedirectView,
    PrivateAreaView,
    PrivateEventFilesView,
    PrivateEventListView,
    PrivateFolderView,
    PublicationListView,
    RegistrationCalendarView,
    RegistrationCreateView,
    RegistrationDeletedView,
    RegistrationDeleteView,
    RegistrationManageView,
    RegistrationMediaFileView,
    RegistrationSuccessView,
    ResendConfirmationView,
    RobotsTxtView,
)


sitemaps = {
    "pages": PagesSitemap,
    "events": EventsSitemap,
}

urlpatterns = [
    path("", HomepageView.as_view(), name="homepage"),
    path("private/", PrivateAreaView.as_view(), name="private_area"),
    path("private/documents/events/", PrivateEventListView.as_view(), name="private_events"),
    path("private/documents/events/<uuid:uuid>/", PrivateEventFilesView.as_view(), name="private_event_files"),
    path("private/documents/folders/<uuid:uuid>/", PrivateFolderView.as_view(), name="private_folder"),
    # Blog posts
    path("blog/", PostListView.as_view(), name="post_list"),
    path("blog/<int:pk>/", PostRedirectView.as_view(), name="post_redirect"),
    path("blog/<int:pk>/<slug:slug>/", PostDetailView.as_view(), name="post_detail"),
    # Publications
    path("publications/", PublicationListView.as_view(), name="publication_list"),
    # Events
    path("events/", EventListView.as_view(), name="event_list"),
    path("events/<uuid:uuid>/", EventDetailView.as_view(), name="event_detail"),
    path("events/<uuid:uuid>/register/", RegistrationCreateView.as_view(), name="registration_create"),
    path("events/<uuid:uuid>/register/resend/", ResendConfirmationView.as_view(), name="registration_resend"),
    path("register/deleted/", RegistrationDeletedView.as_view(), name="registration_deleted"),
    path("register/<uuid:uuid>/", RegistrationManageView.as_view(), name="registration_manage"),
    path("register/<uuid:uuid>/success/", RegistrationSuccessView.as_view(), name="registration_success"),
    path("register/<uuid:uuid>/calendar/", RegistrationCalendarView.as_view(), name="registration_calendar"),
    path("register/<uuid:uuid>/delete/", RegistrationDeleteView.as_view(), name="registration_delete"),
    # File proxy (S3 private and public files)
    path("files/registration/<uuid:uuid>/", RegistrationMediaFileView.as_view(), name="registration_media_file"),
    path("files/<path:file>", MediaFileView.as_view(), name="media_file"),
    # Sitemaps
    path("sitemap.xml", sitemap_views.index, {"sitemaps": sitemaps}, name="django.contrib.sitemaps.views.index"),
    path("robots.txt", RobotsTxtView.as_view(), name="robots_txt"),
    path(
        "sitemap-<slug:section>.xml",
        sitemap_views.sitemap,
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
]
