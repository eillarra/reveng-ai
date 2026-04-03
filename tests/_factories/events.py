"""Factories for Place, Event, and Session models."""

from datetime import timedelta

from django.utils import timezone
from factory import LazyFunction, Sequence, SubFactory
from factory.django import DjangoModelFactory

from reveng_ai.models import Event, Place, Session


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
