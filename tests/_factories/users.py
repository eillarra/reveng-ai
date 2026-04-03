"""Factory for User model."""

from factory import Sequence
from factory.django import DjangoModelFactory

from reveng_ai.models import User


class UserFactory(DjangoModelFactory):
    """Factory for User model."""

    class Meta:
        model = User

    username = Sequence(lambda n: f"user{n}")
    email = Sequence(lambda n: f"user{n}@example.com")
