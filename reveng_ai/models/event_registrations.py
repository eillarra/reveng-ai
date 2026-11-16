"""Registration model for event sign-ups."""

from typing import Literal

from django.core import signing
from django.db import models
from django.urls import reverse
from pydantic import BaseModel as PydanticModel

from .base import BaseModel


Diet = Literal["normal", "vegetarian", "vegan"]

DIET_CHOICES = [
    ("normal", "No preference"),
    ("vegetarian", "Vegetarian"),
    ("vegan", "Vegan"),
]

EVENT_REGISTRATION_ACCESS_SALT = "event-registration-access"
RESEND_CONFIRMATION_SALT = "resend-confirmation"
REGISTRATION_FILE_ACCESS_SALT = "registration-file-access"


class DietaryRequirements(PydanticModel):
    """Dietary requirements for event catering.

    Stored as JSON for flexibility: new dietary options can be added
    without migrations.
    """

    diet: Diet = "normal"
    other: str = ""


class Registration(BaseModel):
    """A public registration entry for an event.

    The inherited ``uuid`` field serves as the unique token for the
    confirmation link that allows registrants to manage their entry.
    The ``event`` FK is nullable to support legacy registrations created
    before the Event model existed.

    When an event has ``max_participants`` set, registrations beyond that
    limit are automatically waitlisted (``has_spot=False``).  Deleting a
    registration that held a spot triggers promotion of the earliest
    waitlisted entry via ``Event.promote_from_waitlist()``.
    """

    event = models.ForeignKey(
        "reveng_ai.Event", on_delete=models.CASCADE, null=True, blank=True, related_name="registrations"
    )
    sessions = models.ManyToManyField(
        "reveng_ai.Session",
        blank=True,
        related_name="registrations",
        help_text="Optional sessions the registrant has opted into",
    )
    name = models.CharField(max_length=200)
    email = models.EmailField()
    affiliation = models.CharField(max_length=200, help_text="Institution or company")
    is_confirmed = models.BooleanField(default=False)
    has_spot = models.BooleanField(
        default=True, editable=False, help_text="Managed automatically by the waiting list system"
    )
    dietary = models.JSONField(
        default=dict, blank=True, help_text="Dietary requirements (validated by DietaryRequirements)"
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["event", "email"], name="unique_registration_per_event"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.email})"

    def save(self, **kwargs: object) -> None:
        """Save the registration, auto-setting waiting list status.

        On creation, if the event is full the registration is automatically
        waitlisted.
        """
        if self._state.adding and self.event and self.event.is_full:
            self.has_spot = False
        super().save(**kwargs)

    def delete(self, **kwargs: object) -> tuple[int, dict[str, int]]:
        """Delete the registration and promote from waitlist if needed."""
        event = self.event
        had_spot = self.has_spot
        result = super().delete(**kwargs)
        if event and had_spot:
            event.promote_from_waitlist()
        return result

    def get_manage_url(self) -> str:
        """Get the URL for the registrant to manage their registration.

        :returns: Absolute URL path to the management page.
        """
        return reverse("registration_manage", kwargs={"uuid": self.uuid})

    def get_event_access_token(self) -> str:
        """Build the signed token granting access to the event's documents.

        :returns: Signed token embedding this registration's UUID.
        """
        return signing.dumps(str(self.uuid), salt=EVENT_REGISTRATION_ACCESS_SALT)

    @property
    def is_waitlisted(self) -> bool:
        """Whether this registration is on the waiting list.

        :returns: True if the registrant does not have a spot.
        """
        return not self.has_spot

    @property
    def dietary_requirements(self) -> DietaryRequirements:
        """Parse and return dietary requirements.

        :returns: Validated DietaryRequirements instance.
        """
        return DietaryRequirements.model_validate(self.dietary)
