"""Shared generic inlines reused across admin files."""

from django.contrib.contenttypes.admin import GenericStackedInline
from unfold.admin import StackedInline

from reveng_ai.models import Comment, File, RelatedVideo


class BaseFileInline(GenericStackedInline, StackedInline):
    """Shared configuration for generic file inlines."""

    model = File
    extra = 0
    fields = ("file", "label", "is_public", "allowed_groups")


class FileInline(BaseFileInline):
    """Generic inline for file attachments."""

    ordering_field = "position"


class RelatedVideoInline(GenericStackedInline, StackedInline):
    """Generic inline for linked videos."""

    model = RelatedVideo
    extra = 0
    fields = ("video", "position")
    autocomplete_fields = ("video",)


class CommentInline(GenericStackedInline, StackedInline):
    """Generic inline for Hub team comments."""

    model = Comment
    extra = 1
    fields = ("author", "body")
    readonly_fields = ("created_at",)
