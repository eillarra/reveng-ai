"""Django admin configuration for RevEng AI Content model."""

from django import forms
from django.contrib import admin
from django.utils.safestring import mark_safe

from reveng_ai.models import Content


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
            '<script src="https://cdn.jsdelivr.net/npm/marked/marked.min.js"></script>'
            "<script>"
            "const ta=document.getElementById('id_value');"
            "const pv=document.getElementById('md-preview');"
            "function up(){pv.innerHTML=marked.parse(ta.value||'')}"
            "ta.addEventListener('input',up);up();"
            "</script>"
        )
