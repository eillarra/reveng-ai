"""Registration model for event sign-ups."""

from django.db import models
from django.urls import reverse

from .base import BaseModel


class Registration(BaseModel):
    """A public registration entry with name, email, and affiliation.

    The inherited `uuid` field serves as the unique token for the
    confirmation link that allows registrants to manage their entry.
    """

    name = models.CharField(max_length=200)
    email = models.EmailField()
    affiliation = models.CharField(max_length=200, help_text="Institution or company")
    is_confirmed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "registration"
        verbose_name_plural = "registrations"

    def __str__(self) -> str:
        return f"{self.name} ({self.email})"

    def get_manage_url(self) -> str:
        """Get the URL for the registrant to manage their registration.

        :returns: Absolute URL path to the management page.
        """
        return reverse("registration_manage", kwargs={"uuid": self.uuid})
