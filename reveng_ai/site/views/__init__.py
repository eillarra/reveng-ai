"""Site views for RevEngAI."""

from .base import WebView
from .events import EventDetailView, EventListView
from .files import MediaFileView, RegistrationMediaFileView
from .homepage import HomepageView
from .posts import PostDetailView, PostListView, PostRedirectView
from .private import PrivateAreaView, PrivateEventFilesView, PrivateEventListView, PrivateFolderView
from .publications import PublicationListView
from .registration import (
    RegistrationCalendarView,
    RegistrationCreateView,
    RegistrationDeletedView,
    RegistrationDeleteView,
    RegistrationManageView,
    RegistrationSuccessView,
    ResendConfirmationView,
)


__all__ = [
    "EventDetailView",
    "EventListView",
    "HomepageView",
    "MediaFileView",
    "RegistrationMediaFileView",
    "PostDetailView",
    "PostListView",
    "PostRedirectView",
    "PostListView",
    "PublicationListView",
    "PrivateAreaView",
    "PrivateEventListView",
    "PrivateEventFilesView",
    "PrivateFolderView",
    "RegistrationCalendarView",
    "RegistrationCreateView",
    "RegistrationDeletedView",
    "RegistrationDeleteView",
    "RegistrationManageView",
    "RegistrationSuccessView",
    "ResendConfirmationView",
    "WebView",
]
