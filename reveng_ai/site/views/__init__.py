"""Site views for RevEng AI."""

from .base import WebView
from .events import EventDetailView, EventListView
from .homepage import HomepageView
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
    "RegistrationCalendarView",
    "RegistrationCreateView",
    "RegistrationDeletedView",
    "RegistrationDeleteView",
    "RegistrationManageView",
    "RegistrationSuccessView",
    "ResendConfirmationView",
    "WebView",
]
