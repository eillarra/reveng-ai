"""Shared fixtures for RevEngAI tests."""

import pytest

from tests._factories import (
    CommentFactory,
    ContentFactory,
    EmailTemplateFactory,
    EventFactory,
    FolderFactory,
    PlaceFactory,
    PostFactory,
    PublicationFactory,
    RegistrationFactory,
    SessionFactory,
    UserFactory,
    VideoFactory,
)


__all__ = [
    "CommentFactory",
    "ContentFactory",
    "EmailTemplateFactory",
    "EventFactory",
    "FolderFactory",
    "PlaceFactory",
    "PostFactory",
    "PublicationFactory",
    "RegistrationFactory",
    "SessionFactory",
    "UserFactory",
    "VideoFactory",
]


@pytest.fixture
def email_templates(db):
    """Seed transactional email templates required by the email service."""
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
    EmailTemplateFactory.create(
        code="registration.documents_available",
        subject="New event documents available",
        body=(
            "Dear {{ registration.name }}, [View event documents]({{ event_documents_url }}). "
            "You can also [manage registration]({{ manage_url }})."
        ),
    )
