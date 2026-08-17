"""Django admin configuration for the Publication model."""

from django.contrib import admin
from unfold.admin import ModelAdmin

from reveng_ai.models import Publication

from .base import metadata_tab
from .inlines import CommentInline, FileInline


@admin.register(Publication)
class PublicationAdmin(ModelAdmin):
    """Admin interface for Publication entries (own and external)."""

    inlines = [FileInline, CommentInline]
    list_display = ("title", "authors", "year", "venue", "is_own")
    list_filter = ("is_own", "year")
    search_fields = ("title", "authors", "doi")
    readonly_fields = ("uuid", "doi_url", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ["uuid", "title", "authors", "is_own"]}),
        ("Details", {"fields": ["year", "venue", "abstract"]}),
        ("Links", {"fields": ["doi", "doi_url", "url"]}),
        metadata_tab,
    )
