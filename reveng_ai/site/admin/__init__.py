"""Django admin configuration for RevEng AI."""

from django.contrib import admin

from .contents import ContentAdmin, PostAdmin
from .documents import FolderAdmin
from .emails import EmailTemplateAdmin
from .event_registrations import RegistrationAdmin
from .events import EventAdmin, PlaceAdmin, SessionInline
from .media import VideoAdmin
from .publications import PublicationAdmin
from .users import UserAdmin


admin.site.site_header = "RevEng AI"
admin.site.site_title = "RevEng AI admin"
admin.site.index_title = "Administration"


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
