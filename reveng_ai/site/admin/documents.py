"""Django admin configuration for the Folder model."""

from django.contrib import admin

from reveng_ai.models import Folder

from .inlines import FileInline


class SubfolderInline(admin.TabularInline):
    """Inline for nested subfolders."""

    model = Folder
    fk_name = "parent"
    extra = 0
    fields = ("name", "is_public")
    show_change_link = True


@admin.register(Folder)
class FolderAdmin(admin.ModelAdmin):
    """Admin interface for document Folder entries."""

    inlines = [SubfolderInline, FileInline]
    list_display = ("name", "parent", "is_public")
    list_filter = ("is_public",)
    search_fields = ("name",)
    readonly_fields = ("uuid", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("name", "parent", "description", "is_public")}),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )
