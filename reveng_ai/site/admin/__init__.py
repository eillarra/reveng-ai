"""Django admin configuration for RevEng AI."""

from django.contrib import admin

from .contents import ContentAdmin
from .emails import EmailTemplateAdmin
from .events import EventAdmin, PlaceAdmin, SessionInline
from .registrations import RegistrationAdmin
from .users import UserAdmin


admin.site.site_header = "RevEng AI"
admin.site.site_title = "RevEng AI admin"
admin.site.index_title = "Administration"


__all__ = [
    "ContentAdmin",
    "EmailTemplateAdmin",
    "EventAdmin",
    "PlaceAdmin",
    "RegistrationAdmin",
    "SessionInline",
    "UserAdmin",
]
