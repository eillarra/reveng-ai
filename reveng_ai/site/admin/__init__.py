"""Django admin configuration for RevEng AI."""

from .contents import ContentAdmin
from .events import EventAdmin, PlaceAdmin, SessionInline
from .registrations import RegistrationAdmin
from .users import UserAdmin


__all__ = [
    "ContentAdmin",
    "EventAdmin",
    "PlaceAdmin",
    "RegistrationAdmin",
    "SessionInline",
    "UserAdmin",
]
