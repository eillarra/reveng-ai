"""Django admin configuration for EmailTemplate model."""

from django.contrib import admin
from django.utils.safestring import mark_safe

from reveng_ai.models import EmailTemplate


@admin.register(EmailTemplate)
class EmailTemplateAdmin(admin.ModelAdmin):
    """Admin interface for EmailTemplate entries."""

    list_display = ("code", "subject")
    search_fields = ("code", "subject")
    readonly_fields = ("markdown_preview",)
    fieldsets = ((None, {"fields": ("code", "subject", "body", "markdown_preview")}),)

    @admin.display(description="Preview")
    def markdown_preview(self, obj: EmailTemplate) -> str:
        """Render a live Markdown preview of the body field.

        :param obj: The EmailTemplate instance.
        :returns: Safe HTML string with the preview widget.
        """
        return mark_safe(
            '<div id="md-preview" style="padding:1rem;border:1px solid #ccc;border-radius:4px;'
            'min-height:60px;background:#fafafa;"></div>'
            '<script src="https://cdn.jsdelivr.net/npm/marked@15.0.11/marked.min.js"'
            ' integrity="sha384-y8zv/gOzlx/9tuZY353SDS6qzs+VETozJn1zi0aOAssCDCUWznjXyzrchNLn6PTA"'
            ' crossorigin="anonymous"></script>'
            "<script>"
            "const ta=document.getElementById('id_body');"
            "const pv=document.getElementById('md-preview');"
            "function up(){pv.innerHTML=marked.parse(ta.value||'')}"
            "ta.addEventListener('input',up);up();"
            "</script>"
        )
