"""Django admin configuration for the Video model."""

from django.contrib import admin
from unfold.admin import ModelAdmin

from reveng_ai.models import Video


@admin.register(Video)
class VideoAdmin(ModelAdmin):
    """Admin interface for standalone Video entries."""

    list_display = ("title", "url", "published_at", "is_public")
    list_filter = ("is_public",)
    search_fields = ("title",)
    readonly_fields = ("uuid", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ["title", "url", "description"]}),
        ("Visibility", {"fields": ["is_public", "published_at"]}),
        ("Metadata", {"fields": ["uuid", "created_at", "updated_at"], "classes": ["collapse"]}),
    )
