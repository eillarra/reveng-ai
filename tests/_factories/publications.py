"""Factory for Publication model."""

from factory import Sequence
from factory.django import DjangoModelFactory

from reveng_ai.models import Publication


class PublicationFactory(DjangoModelFactory):
    """Factory for Publication model."""

    class Meta:
        model = Publication

    title = Sequence(lambda n: f"Publication {n}")
    authors = "Author One, Author Two"
    year = 2024
