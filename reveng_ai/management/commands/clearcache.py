"""Clear the default cache."""

from django.core.cache import cache
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    """Management command that clears the default cache."""

    def handle(self, *args: object, **kwargs: object) -> None:
        """Clear every key in the default cache."""
        cache.clear()
