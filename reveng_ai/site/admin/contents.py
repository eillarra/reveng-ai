"""Django admin configuration for Content and Post models."""

from django.contrib import admin
from unfold.admin import ModelAdmin

from reveng_ai.models import Content, Post

from .base import metadata_tab
from .inlines import FileInline, RelatedVideoInline


@admin.register(Content)
class ContentAdmin(ModelAdmin):
    """Admin interface for Content key-value pairs."""

    list_display = ("key", "updated_at")
    search_fields = ("key", "value")
    readonly_fields = ("uuid", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ["uuid", "key", "value"]}),
        metadata_tab,
    )


@admin.register(Post)
class PostAdmin(ModelAdmin):
    """Admin interface for blog Post entries."""

    inlines = [FileInline, RelatedVideoInline]
    list_display = ("title", "author", "published_at", "is_published")
    list_filter = ("is_published",)
    search_fields = ("title",)
    readonly_fields = ("uuid", "created_at", "updated_at")
    prepopulated_fields = {"slug": ("title",)}
    fieldsets = (
        (None, {"fields": ["uuid", "title", "slug", "content"]}),
        ("Publishing", {"classes": ["tab"], "fields": ["author", "is_published", "published_at"]}),
        metadata_tab,
    )
