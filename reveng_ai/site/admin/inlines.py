"""Shared generic inlines reused across admin files."""

from django.contrib.contenttypes.admin import GenericStackedInline

from reveng_ai.models import Comment, File, RelatedVideo


class FileInline(GenericStackedInline):
    """Generic inline for file attachments."""

    model = File
    extra = 0
    fields = ("file", "label", "position", "is_public", "allowed_groups")


class RelatedVideoInline(GenericStackedInline):
    """Generic inline for linked videos."""

    model = RelatedVideo
    extra = 0
    fields = ("video", "position")
    autocomplete_fields = ("video",)


class CommentInline(GenericStackedInline):
    """Generic inline for Hub team comments."""

    model = Comment
    extra = 1
    fields = ("author", "body")
    readonly_fields = ("created_at",)
