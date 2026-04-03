"""Factory for Registration model."""

from factory import Sequence, SubFactory
from factory.django import DjangoModelFactory

from reveng_ai.models import Registration

from .events import EventFactory


class RegistrationFactory(DjangoModelFactory):
    """Factory for Registration model."""

    class Meta:
        model = Registration

    event = SubFactory(EventFactory)
    name = "Test User"
    email = Sequence(lambda n: f"test{n}@example.com")
    affiliation = "Test University"
