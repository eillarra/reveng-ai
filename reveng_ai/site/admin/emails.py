"""Django admin configuration for EmailTemplate model."""

from django.contrib import admin
from unfold.admin import ModelAdmin

from reveng_ai.models import EmailTemplate


@admin.register(EmailTemplate)
class EmailTemplateAdmin(ModelAdmin):
    """Admin interface for EmailTemplate entries."""

    list_display = ("code", "subject")
    search_fields = ("code", "subject")
    fieldsets = ((None, {"fields": ["code", "subject", "body"]}),)
