"""Django admin configuration for RevEng AI Registration model."""

from django.contrib import admin

from reveng_ai.models import Registration


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    """Admin interface for Registration entries."""

    list_display = ("name", "email", "affiliation", "is_confirmed", "created_at")
    list_filter = ("is_confirmed",)
    search_fields = ("name", "email", "affiliation")
    readonly_fields = ("uuid", "created_at", "updated_at")
