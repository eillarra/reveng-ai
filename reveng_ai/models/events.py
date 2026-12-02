"""Event models for RevEngAI."""

import logging
import secrets
import string
from datetime import date
from functools import partial
from typing import TYPE_CHECKING, Any

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone
from pydantic import BaseModel as PydanticModel

from .base import BaseModel
from .rel.files import FilesMixin


INVITE_CODE_LENGTH = 8

logger = logging.getLogger(__name__)


def generate_invite_code() -> str:
    """Generate a random alphanumeric invite code.

    :returns: An 8-character uppercase alphanumeric string.
    """
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(INVITE_CODE_LENGTH))


if TYPE_CHECKING:
    from .event_registrations import Registration


class FeeConfig(PydanticModel):
    """Fee configuration for an event.

    Stored as JSON on the Event model for maximum flexibility.
    New fee tiers or early-bird logic can be added here without migrations.
    """

    regular: int = 0
    student: int = 0
    currency: str = "EUR"
    early_deadline: date | None = None
    early_regular: int | None = None
    early_student: int | None = None


class Place(BaseModel):
    """A venue or location for organized events.

    Stores structured address data compatible with schema.org PostalAddress
    for JSON-LD output.
    """

    name = models.CharField(max_length=200)
    address = models.CharField(max_length=250, default="", blank=True)
    postal_code = models.CharField(max_length=20, default="", blank=True)
    city = models.CharField(max_length=160, default="", blank=True)
    country = models.CharField(max_length=2, help_text="ISO 3166-1 alpha-2 code")
    schema_org_type = models.CharField(max_length=100, default="Place", help_text="schema.org type for JSON-LD")
    description = models.TextField(default="", blank=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "venue"

    def __str__(self) -> str:
        return f"{self.name} ({self.city})" if self.city else self.name

    def to_schema_org(self) -> dict[str, Any]:
        """Serialize to a schema.org Place object for JSON-LD.

        :returns: Dictionary with schema.org Place properties.
        """
        data: dict[str, Any] = {
            "@type": self.schema_org_type,
            "name": self.name,
        }

        if self.address or self.city or self.country:
            data["address"] = {
                "@type": "PostalAddress",
                "streetAddress": self.address,
                "postalCode": self.postal_code,
                "addressLocality": self.city,
                "addressCountry": self.country,
            }

        return data


class Event(FilesMixin, BaseModel):
    """An event that RevEngAI organizes or participates in.

    Any event type can be either organized by RevEngAI or external.
    External events are identified by having an ``external_url`` set.
    Organized events have a Place, optional fees, and accept registrations.

    An event can have multiple :class:`Session` entries for sub-sections
    of the programme (e.g. a closed morning meeting and a public afternoon
    session).  Registrants opt into optional sessions via an M2M on
    :class:`~reveng_ai.models.event_registrations.Registration`.
    """

    class Type(models.TextChoices):
        """Types of events RevEngAI is involved in."""

        KICKOFF = "kickoff", "Kick-off"
        DEMONSTRATION = "demonstration", "Demonstration"
        WORKSHOP = "workshop", "Workshop"
        MEETING = "meeting", "Meeting"

    type = models.CharField(max_length=20, choices=Type.choices, default=Type.KICKOFF, db_index=True)
    title = models.CharField(max_length=250)
    summary = models.CharField(
        max_length=200, blank=True, default="", help_text="Short description for SEO and JSON-LD (max 200 chars)"
    )
    description = models.TextField(default="", blank=True, help_text="Full description of the event")
    start_date = models.DateField(help_text="Start date")
    end_date = models.DateField(help_text="End date")

    # location
    place = models.ForeignKey(Place, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    external_url = models.URLField(blank=True, default="", help_text="URL for external events")
    external_location = models.CharField(
        max_length=250, blank=True, default="", help_text="Location name when no Place record exists"
    )

    # registration control (only for organized events)
    is_open = models.BooleanField(
        default=False,
        verbose_name="registration enabled",
        help_text=(
            "Manually enables registration. Registration still closes automatically at the "
            "deadline or once the event ends."
        ),
    )
    registration_deadline = models.DateTimeField(null=True, blank=True)
    max_participants = models.PositiveIntegerField(
        default=0,
        help_text="Maximum number of participants (0 = no limit).",
    )

    # fee configuration stored as JSON, validated via FeeConfig pydantic model
    fee_config = models.JSONField(default=dict, blank=True, help_text="Fee structure (validated by FeeConfig)")

    class Meta:
        ordering = ["-start_date"]

    def __str__(self) -> str:
        return self.title

    @property
    def folder_name(self) -> str:
        """Display label used for virtual document-folder naming.

        :returns: YYMMDD-prefixed event title.
        """
        return f"{self.start_date:%y%m%d} {self.title}"

    def clean(self) -> None:
        """Validate event dates and registration settings."""
        super().clean()
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": "End date must be on or after the start date."})
        if self.is_external and self.is_open:
            raise ValidationError({"is_open": "External events cannot have registration open."})

    @property
    def is_external(self) -> bool:
        """Whether this is an external event (not organized by RevEngAI).

        :returns: True if the event has an external URL.
        """
        return bool(self.external_url)

    @property
    def is_past(self) -> bool:
        """Whether the event has already ended.

        :returns: True if the end date is in the past.
        """
        return self.end_date < timezone.localdate()

    @property
    def is_multiday(self) -> bool:
        """Whether the event spans multiple days.

        :returns: True if start and end dates differ.
        """
        return self.start_date != self.end_date

    @property
    def fees(self) -> FeeConfig:
        """Parse and return the fee configuration.

        :returns: Validated FeeConfig instance.
        """
        return FeeConfig.model_validate(self.fee_config)

    @property
    def is_free(self) -> bool:
        """Whether the event currently has no registration fee.

        :returns: True when both the current regular and student fees are zero.
        """
        return self.current_regular_fee == 0 and self.current_student_fee == 0

    @property
    def early_bird_prices_apply(self) -> bool:
        """Whether early-bird prices apply today.

        :returns: True when a deadline and at least one early-bird price are set
            and the deadline has not passed.
        """
        fees = self.fees
        has_early_price = fees.early_regular is not None or fees.early_student is not None
        return has_early_price and fees.early_deadline is not None and timezone.localdate() <= fees.early_deadline

    @property
    def current_regular_fee(self) -> int:
        """Regular fee in effect today.

        :returns: Early-bird regular fee when active, else the regular fee.
        """
        fees = self.fees
        if self.early_bird_prices_apply and fees.early_regular is not None:
            return fees.early_regular
        return fees.regular

    @property
    def current_student_fee(self) -> int:
        """Student fee in effect today.

        :returns: Early-bird student fee when active, else the student fee.
        """
        fees = self.fees
        if self.early_bird_prices_apply and fees.early_student is not None:
            return fees.early_student
        return fees.student

    @property
    def is_registration_open(self) -> bool:
        """Whether registration is currently accepting new submissions.

        Combines the manual ``is_open`` toggle, the event end date, and the
        optional deadline.  A past event is always considered closed, even if
        ``is_open`` was never manually toggled off.  When a deadline is set it
        acts as an additional automatic cutoff.

        :returns: True if ``is_open`` is set, the event has not ended, and the
            deadline has not passed.
        """
        if not self.is_open or self.is_past:
            return False
        return self.registration_deadline is None or timezone.now() < self.registration_deadline

    @property
    def spot_count(self) -> int:
        """Number of registrations currently holding a spot.

        Counts all ``has_spot=True`` registrations regardless of confirmation
        status.  Unconfirmed registrations hold a spot until they expire.
        This is the value used to determine whether the event is full.

        :returns: Count of spot-holding registrations.
        """
        return self.registrations.filter(has_spot=True).count()

    @property
    def confirmed_count(self) -> int:
        """Number of spot-holding registrations that have been confirmed.

        Used for display and reporting only; does not affect capacity logic.

        :returns: Count of confirmed, non-waitlisted registrations.
        """
        return self.registrations.filter(is_confirmed=True, has_spot=True).count()

    @property
    def has_participant_limit(self) -> bool:
        """Whether the event enforces a participant cap.

        :returns: True if max_participants is greater than zero.
        """
        return self.max_participants > 0

    @property
    def is_full(self) -> bool:
        """Whether the event has reached its participant limit.

        :returns: True if a limit is set and the spot count has reached it.
        """
        return self.has_participant_limit and self.spot_count >= self.max_participants

    @property
    def available_spots(self) -> int | None:
        """Number of remaining spots, or None if unlimited.

        :returns: Remaining spots, or None when there is no participant limit.
        """
        if not self.has_participant_limit:
            return None
        return max(0, self.max_participants - self.spot_count)

    @property
    def location_display(self) -> str:
        """Human-readable location string.

        :returns: Place name, external location, or "Online".
        """
        if self.place:
            return str(self.place)
        if self.external_location:
            return self.external_location
        return "Online"

    def get_permanent_id_url(self) -> str:
        """Return the stable URL for schema.org @id.

        For events, the UUID-based URL is already the permanent identifier —
        this is an alias for ``get_absolute_url()`` for API consistency.

        :returns: URL string for the event detail page.
        """
        return self.get_absolute_url()

    def get_absolute_url(self) -> str:
        """Get the URL for the event detail page.

        :returns: Absolute URL path.
        """
        return reverse("event_detail", kwargs={"uuid": self.uuid})

    def promote_from_waitlist(self) -> Registration | None:
        """Promote the earliest waitlisted registration to a confirmed spot.

        Called when a registration with a spot is deleted and the event
        is no longer full. The event row is locked and re-read so competing
        promotions cannot hand out the same spot.

        :returns: The promoted Registration, or None if no one is waiting.
        """
        with transaction.atomic():
            event = Event.objects.select_for_update().get(pk=self.pk)

            if event.is_full:
                return None

            waitlisted = event.registrations.filter(has_spot=False).order_by("created_at").first()

            if waitlisted:
                waitlisted.has_spot = True
                waitlisted.save(update_fields=["has_spot", "updated_at"])
                transaction.on_commit(partial(_queue_promotion_email, waitlisted.pk))

            return waitlisted

    def promote_waitlist(self) -> list[Registration]:
        """Promote waitlisted registrations while the event has free spots.

        :returns: Registrations promoted in creation order.
        """
        promoted: list[Registration] = []
        while (registration := self.promote_from_waitlist()) is not None:
            promoted.append(registration)
        return promoted

    def to_schema_org(self) -> dict[str, Any]:
        """Serialize to a schema.org Event object for JSON-LD.

        :returns: Dictionary with schema.org Event properties.
        """
        schema_type_map = {
            self.Type.KICKOFF: "Event",
            self.Type.DEMONSTRATION: "Event",
            self.Type.WORKSHOP: "EducationEvent",
            self.Type.MEETING: "Event",
        }
        data: dict[str, Any] = {
            "@type": schema_type_map.get(self.type, "Event"),
            "name": self.title,
            "startDate": self.start_date.isoformat(),
            "endDate": self.end_date.isoformat(),
        }

        if self.summary:
            data["description"] = self.summary
        elif self.description:
            data["description"] = self.description[:200]

        if self.place:
            data["location"] = self.place.to_schema_org()
        elif self.external_location:
            data["location"] = {"@type": "Place", "name": self.external_location}

        fees = self.fees

        if not self.is_free:
            data["offers"] = {
                "@type": "Offer",
                "price": self.current_regular_fee or self.current_student_fee,
                "priceCurrency": fees.currency,
            }

        sessions = [s for s in self.sessions.all() if not s.is_private]

        if sessions:
            data["hasPart"] = [session.to_schema_org() for session in sessions]

        return data


def _queue_promotion_email(registration_id: int) -> None:
    """Queue the promotion email without failing the promotion on a queue outage.

    :param registration_id: Primary key of the promoted registration.
    """
    # Local import: tasks import models, so a module-level import would cycle.
    from reveng_ai.tasks.registrations import send_promotion_email_task

    try:
        send_promotion_email_task(registration_id)
    except Exception:
        logger.exception("Failed to queue promotion email for registration %s", registration_id)


class Session(FilesMixin, BaseModel):
    """A time block within an event.

    Sessions break an event into distinct parts (e.g. a closed morning
    meeting and a public afternoon programme).  Visibility controls how
    each session appears during registration:

    - **required**: automatically included for all registrants.
    - **optional**: shown as a checkbox that registrants can opt into.
    - **private**: only visible when the correct invite code is provided.
    """

    class Visibility(models.TextChoices):
        REQUIRED = "required", "Required"
        OPTIONAL = "optional", "Optional"
        PRIVATE = "private", "Private"

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="sessions")
    title = models.CharField(max_length=250)
    program = models.TextField(default="", blank=True, help_text="Agenda or speaker details (Markdown supported)")
    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    visibility = models.CharField(
        max_length=10,
        choices=Visibility.choices,
        default=Visibility.REQUIRED,
        help_text="Controls how the session appears during registration",
    )
    invite_code = models.CharField(max_length=8, default=generate_invite_code, editable=False)

    class Meta:
        db_table = "reveng_ai_event_session"
        ordering = ["event", "start_at"]

    def __str__(self) -> str:
        return self.title

    def clean(self) -> None:
        """Validate session ordering and that the session falls within its event."""
        super().clean()
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValidationError({"end_at": "Session end must be after the start."})

        if not self.start_at or not self.end_at:
            return

        event = self.event if (self.event_id or "event" in self._state.fields_cache) else None
        if event is None or not event.start_date or not event.end_date:
            return

        start_date = timezone.localtime(self.start_at).date()
        end_date = timezone.localtime(self.end_at).date()
        if start_date < event.start_date or end_date > event.end_date:
            raise ValidationError({"start_at": "Session must fall within the event dates."})

    @property
    def is_required(self) -> bool:
        """Return True if the session is required for all registrants."""
        return self.visibility == self.Visibility.REQUIRED

    @property
    def is_optional(self) -> bool:
        """Return True if the session can be opted into."""
        return self.visibility == self.Visibility.OPTIONAL

    @property
    def is_private(self) -> bool:
        """Return True if the session requires an invite code."""
        return self.visibility == self.Visibility.PRIVATE

    def refresh_from_db(self, *args: Any, **kwargs: Any) -> None:
        """Refresh the instance and drop cached participant access."""
        super().refresh_from_db(*args, **kwargs)
        self.__dict__.pop("_participant_cache", None)

    def has_participant(self, user: object) -> bool:
        """Whether a signed-in user's verified email matches a confirmed registration.

        Results are cached on this instance so checking several files of the
        same session does not repeat the query. The cache is cleared when the
        instance is refreshed from the database.

        :param user: The signed-in user to check.
        :returns: True when a confirmed, spot-holding registration uses the
            user's verified email.
        """
        email = (getattr(user, "email", "") or "").strip()

        if not email or not getattr(user, "email_verified", False):
            return False

        cache_key = email.casefold()
        cache = self.__dict__.setdefault("_participant_cache", {})

        if cache_key not in cache:
            cache[cache_key] = self.registrations.filter(email__iexact=email, is_confirmed=True, has_spot=True).exists()

        return cache[cache_key]

    def to_schema_org(self) -> dict[str, Any]:
        """Serialize to a schema.org Event object for JSON-LD.

        :returns: Dictionary with schema.org Event properties.
        """
        return {
            "@type": "Event",
            "name": self.title,
            "startDate": self.start_at.isoformat(),
            "endDate": self.end_at.isoformat(),
        }

    def get_inline_title(self) -> str:
        """Return the single-line label used by admin session inlines.

        :returns: Brussels local start time and title, e.g. ``09:30 - Coffee``.
        """
        return f"{timezone.localtime(self.start_at).strftime('%H:%M')} - {self.title}"
