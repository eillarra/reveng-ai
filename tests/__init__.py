"""Test configuration and shared fixtures for RevEng AI."""

from datetime import timedelta

import pytest
from django.utils import timezone
from factory import LazyFunction, Sequence, SubFactory
from factory.django import DjangoModelFactory

from reveng_ai.models import Content, EmailTemplate, Event, Place, Registration, Session


class ContentFactory(DjangoModelFactory):
    """Factory for Content model."""

    class Meta:
        model = Content

    key = Sequence(lambda n: f"test.key{n}")
    value = Sequence(lambda n: f"Test value {n}")


class PlaceFactory(DjangoModelFactory):
    """Factory for Place model."""

    class Meta:
        model = Place

    name = Sequence(lambda n: f"Venue {n}")
    city = "Ghent"
    country = "BE"


class EventFactory(DjangoModelFactory):
    """Factory for Event model."""

    class Meta:
        model = Event

    title = Sequence(lambda n: f"Event {n}")
    start_date = LazyFunction(lambda: (timezone.now() + timedelta(days=30)).date())
    end_date = LazyFunction(lambda: (timezone.now() + timedelta(days=31)).date())


class SessionFactory(DjangoModelFactory):
    """Factory for Session model."""

    class Meta:
        model = Session

    event = SubFactory(EventFactory)
    title = Sequence(lambda n: f"Session {n}")
    start_at = LazyFunction(lambda: timezone.now() + timedelta(days=30))
    end_at = LazyFunction(lambda: timezone.now() + timedelta(days=30, hours=2))


class RegistrationFactory(DjangoModelFactory):
    """Factory for Registration model."""

    class Meta:
        model = Registration

    name = "Test User"
    email = Sequence(lambda n: f"test{n}@example.com")
    affiliation = "Test University"


class EmailTemplateFactory(DjangoModelFactory):
    """Factory for EmailTemplate model."""

    class Meta:
        model = EmailTemplate
        django_get_or_create = ("code",)

    code = "email.template"
    subject = Sequence(lambda n: f"Subject {n}")
    body = "Hello {{ registration.name }}."


@pytest.fixture
def content():
    """Create a content entry."""
    return ContentFactory.create(key="homepage.title", value="Welcome")


@pytest.fixture
def place():
    """Create a place entry."""
    return PlaceFactory.create()


@pytest.fixture
def event():
    """Create an event entry."""
    return EventFactory.create()


@pytest.fixture
def registration():
    """Create a registration entry."""
    return RegistrationFactory.create()
