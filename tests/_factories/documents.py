"""Factory for Folder model."""

from factory import Sequence
from factory.django import DjangoModelFactory

from reveng_ai.models import Folder


class FolderFactory(DjangoModelFactory):
    """Factory for Folder model."""

    class Meta:
        model = Folder

    name = Sequence(lambda n: f"Folder {n}")
