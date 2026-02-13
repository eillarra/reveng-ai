"""Django admin configuration for Event and Place models."""

from django import forms
from django.contrib import admin

from reveng_ai.models import Event, FeeConfig, Place, Session


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    """Admin interface for Place entries."""

    list_display = ("name", "city", "country")
    search_fields = ("name", "city")
    readonly_fields = ("uuid", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("name", "description")}),
        ("Address", {"fields": ("address", "postal_code", "city", "country")}),
        ("Schema.org", {"fields": ("schema_org_type",), "classes": ("collapse",)}),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )


class SessionInline(admin.StackedInline):
    """Inline admin for sessions within an event."""

    model = Session
    extra = 0
    fields = ("title", "start_at", "end_at", "visibility", "invite_code", "program")
    readonly_fields = ("invite_code",)


class EventForm(forms.ModelForm):
    """Admin form that exposes FeeConfig fields as native form fields."""

    fee_regular = forms.IntegerField(required=False, min_value=0, initial=0, label="Regular fee")
    fee_student = forms.IntegerField(required=False, min_value=0, initial=0, label="Student fee")
    fee_currency = forms.CharField(required=False, max_length=3, initial="EUR", label="Currency")
    fee_early_deadline = forms.DateField(
        required=False, label="Early-bird deadline", widget=forms.DateInput(attrs={"type": "date"})
    )
    fee_early_regular = forms.IntegerField(required=False, min_value=0, label="Early-bird regular fee")
    fee_early_student = forms.IntegerField(required=False, min_value=0, label="Early-bird student fee")

    class Meta:
        model = Event
        fields = [
            "type",
            "title",
            "summary",
            "description",
            "start_date",
            "end_date",
            "place",
            "external_url",
            "external_location",
            "is_open",
            "registration_deadline",
            "max_participants",
        ]

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            fees = self.instance.fees
            self.fields["fee_regular"].initial = fees.regular
            self.fields["fee_student"].initial = fees.student
            self.fields["fee_currency"].initial = fees.currency
            self.fields["fee_early_deadline"].initial = fees.early_deadline
            self.fields["fee_early_regular"].initial = fees.early_regular
            self.fields["fee_early_student"].initial = fees.early_student

    def save(self, commit: bool = True) -> Event:
        """Pack the fee fields back into JSON before saving."""
        instance = super().save(commit=False)
        instance.fee_config = FeeConfig(
            regular=self.cleaned_data["fee_regular"] or 0,
            student=self.cleaned_data["fee_student"] or 0,
            currency=self.cleaned_data["fee_currency"] or "EUR",
            early_deadline=self.cleaned_data["fee_early_deadline"],
            early_regular=self.cleaned_data["fee_early_regular"],
            early_student=self.cleaned_data["fee_early_student"],
        ).model_dump(mode="json")
        if commit:
            instance.save()
        return instance


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    """Admin interface for Event entries."""

    form = EventForm
    inlines = [SessionInline]
    list_display = ("title", "type", "start_date", "end_date", "is_open", "location_display")
    list_filter = ("type", "is_open")
    search_fields = ("title",)
    readonly_fields = ("uuid", "created_at", "updated_at")
    date_hierarchy = "start_date"
    fieldsets = (
        (None, {"fields": ("type", "title", "summary", "description")}),
        ("Schedule", {"fields": ("start_date", "end_date")}),
        ("Location", {"fields": ("place", "external_url", "external_location")}),
        ("Registration", {"fields": ("is_open", "registration_deadline", "max_participants")}),
        (
            "Fees",
            {
                "fields": (
                    ("fee_regular", "fee_student", "fee_currency"),
                    ("fee_early_deadline", "fee_early_regular", "fee_early_student"),
                )
            },
        ),
        ("Metadata", {"fields": ("uuid", "created_at", "updated_at"), "classes": ("collapse",)}),
    )
