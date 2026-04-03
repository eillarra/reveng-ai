"""Django admin configuration for the Publication model."""

from django.contrib import admin

from reveng_ai.models import Publication

from .inlines import CommentInline, FileInline


@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    """Admin interface for Publication entries (own and external)."""

    inlines = [FileInline, CommentInline]
    list_display = ("title", "authors", "year", "venue", "is_own")
    list_filter = ("is_own", "year")
    search_fields = ("title", "authors", "doi")
    readonly_fields = ("uuid", "doi_url", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("title", "authors", "is_own")}),
        ("Details", {"fields": ("year", "venue", "abstract")}),
        ("Links", {"fields": ("doi", "doi_url", "url")}),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )
