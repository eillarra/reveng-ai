"""Test configuration and shared fixtures for RevEng AI."""

import pytest
from factory import Sequence
from factory.django import DjangoModelFactory

from reveng_ai.models import Content, Registration


class ContentFactory(DjangoModelFactory):
    """Factory for Content model."""

    class Meta:
        model = Content

    key = Sequence(lambda n: f"test.key{n}")
    value = Sequence(lambda n: f"Test value {n}")


class RegistrationFactory(DjangoModelFactory):
    """Factory for Registration model."""

    class Meta:
        model = Registration

    name = "Test User"
    email = Sequence(lambda n: f"test{n}@example.com")
    affiliation = "Test University"


@pytest.fixture
def content():
    """Create a content entry."""
    return ContentFactory.create(key="homepage.title", value="Welcome")


@pytest.fixture
def registration():
    """Create a registration entry."""
    return RegistrationFactory.create()
