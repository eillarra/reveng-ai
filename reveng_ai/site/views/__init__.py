"""Site views for RevEng AI."""

from .base import WebView
from .homepage import HomepageView
from .registration import (
    RegistrationCreateView,
    RegistrationDeletedView,
    RegistrationDeleteView,
    RegistrationManageView,
    RegistrationSuccessView,
)


__all__ = [
    "HomepageView",
    "RegistrationCreateView",
    "RegistrationDeletedView",
    "RegistrationDeleteView",
    "RegistrationManageView",
    "RegistrationSuccessView",
    "WebView",
]
