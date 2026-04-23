"""Django admin configuration for Content and Post models."""

from django import forms
from django.contrib import admin
from django.utils.safestring import mark_safe

from reveng_ai.models import Content, Post

from .inlines import FileInline, RelatedVideoInline


class ContentAdminForm(forms.ModelForm):
    """Custom form for Content with a Markdown preview panel."""

    class Meta:
        model = Content
        fields = ("key", "value")
        widgets = {
            "value": forms.Textarea(attrs={"rows": 12, "style": "width: 100%; font-family: monospace;"}),
        }


@admin.register(Content)
class ContentAdmin(admin.ModelAdmin):
    """Admin interface for Content key-value pairs."""

    form = ContentAdminForm
    list_display = ("key", "value", "updated_at")
    search_fields = ("key", "value")
    readonly_fields = ("uuid", "created_at", "updated_at", "markdown_preview")
    fieldsets = (
        (None, {"fields": ("key", "value", "markdown_preview")}),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )

    @admin.display(description="Preview")
    def markdown_preview(self, obj: Content) -> str:
        return mark_safe(
            '<div id="md-preview" style="padding:1rem;border:1px solid #ccc;border-radius:4px;'
            'min-height:60px;background:#fafafa;"></div>'
            '<script src="https://cdn.jsdelivr.net/npm/marked@15.0.11/marked.min.js"'
            ' integrity="sha384-y8zv/gOzlx/9tuZY353SDS6qzs+VETozJn1zi0aOAssCDCUWznjXyzrchNLn6PTA"'
            ' crossorigin="anonymous"></script>'
            "<script>"
            "const ta=document.getElementById('id_value');"
            "const pv=document.getElementById('md-preview');"
            "function up(){pv.innerHTML=marked.parse(ta.value||'')}"
            "ta.addEventListener('input',up);up();"
            "</script>"
        )


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """Admin interface for blog Post entries."""

    inlines = [FileInline, RelatedVideoInline]
    list_display = ("title", "author", "published_at", "is_published")
    list_filter = ("is_published",)
    search_fields = ("title",)
    readonly_fields = ("uuid", "created_at", "updated_at")
    prepopulated_fields = {"slug": ("title",)}
    fieldsets = (
        (None, {"fields": ("title", "slug", "content")}),
        ("Publication", {"fields": ("author", "is_published", "published_at")}),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )
