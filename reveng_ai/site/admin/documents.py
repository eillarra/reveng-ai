"""Django admin configuration for the Folder model."""

from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from reveng_ai.models import Folder

from .inlines import BaseFileInline


class FolderFileInline(BaseFileInline):
    """Folder-specific file inline, ordered by label rather than position."""

    tab = True
    ordering = ("label", "file")


class SubfolderInline(TabularInline):
    """Inline for nested subfolders."""

    tab = True
    model = Folder
    verbose_name = "subfolder"
    fk_name = "parent"
    extra = 0
    fields = ("name", "is_public", "allowed_groups")
    show_change_link = True


@admin.register(Folder)
class FolderAdmin(ModelAdmin):
    """Admin interface for document Folder entries."""

    inlines = [SubfolderInline, FolderFileInline]
    list_display = ("name", "parent", "is_public")
    list_filter = ("is_public", "allowed_groups")
    search_fields = ("name",)
    readonly_fields = ("uuid", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ["name", "parent", "description", "is_public", "allowed_groups"]}),
        ("Metadata", {"fields": ["uuid", "created_at", "updated_at"]}),
    )
