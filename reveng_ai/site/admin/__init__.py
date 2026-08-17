"""Django admin configuration for RevEngAI."""

from .contents import ContentAdmin, PostAdmin
from .documents import FolderAdmin
from .emails import EmailTemplateAdmin
from .event_registrations import RegistrationAdmin
from .events import EventAdmin, PlaceAdmin, SessionInline
from .media import VideoAdmin
from .publications import PublicationAdmin
from .users import UserAdmin


__all__ = [
    "ContentAdmin",
    "EmailTemplateAdmin",
    "EventAdmin",
    "FolderAdmin",
    "PlaceAdmin",
    "PostAdmin",
    "PublicationAdmin",
    "RegistrationAdmin",
    "SessionInline",
    "UserAdmin",
    "VideoAdmin",
]
