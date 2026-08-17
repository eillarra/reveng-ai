"""Django admin configuration for the Folder model."""

from django.contrib import admin
from django.contrib.contenttypes.admin import GenericStackedInline
from unfold.admin import ModelAdmin, StackedInline, TabularInline

from reveng_ai.models import File, Folder


class FolderFileInline(GenericStackedInline, StackedInline):
    """Folder-specific file inline with reduced metadata fields."""

    tab = True
    model = File
    extra = 0
    ordering = ("label", "file")
    fields = ("file", "label", "is_public", "allowed_groups")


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
