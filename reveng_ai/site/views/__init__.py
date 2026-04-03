"""Site views for RevEng AI."""

from .base import WebView
from .events import EventDetailView, EventListView
from .files import MediaFileView
from .homepage import HomepageView
from .posts import PostDetailView, PostListView, PostRedirectView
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
    "PostDetailView",
    "PostListView",
    "PostRedirectView",
    "PostListView",
    "PublicationListView",
    "RegistrationCalendarView",
    "RegistrationCreateView",
    "RegistrationDeletedView",
    "RegistrationDeleteView",
    "RegistrationManageView",
    "RegistrationSuccessView",
    "ResendConfirmationView",
    "WebView",
]
