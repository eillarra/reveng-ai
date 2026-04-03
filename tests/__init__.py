"""Test package — re-exports all factories for backwards compatibility."""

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
