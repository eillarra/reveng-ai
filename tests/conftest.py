"""Shared fixtures for RevEng AI tests."""

import pytest

from tests import ContentFactory, EmailTemplateFactory, EventFactory, PlaceFactory, RegistrationFactory


__all__ = ["ContentFactory", "EmailTemplateFactory", "EventFactory", "PlaceFactory", "RegistrationFactory"]


@pytest.fixture
def email_templates(db):
    """Seed the two transactional email templates required by the email service."""
    EmailTemplateFactory.create(
        code="registration.confirmation",
        subject="Registration confirmation",
        body="Dear {{ registration.name }}, please confirm: [Confirm]({{ manage_url }})",
    )
    EmailTemplateFactory.create(
        code="registration.expired",
        subject="Registration expired",
        body=(
            "Your registration expired.{% if can_register_again %} [Register again]({{ registration_url }}){% endif %}"
        ),
    )
