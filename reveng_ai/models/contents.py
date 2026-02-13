"""Content models for storing key-value pairs."""

from django.db import models

from .base import BaseModel


class Content(BaseModel):
    """Generic key-value content storage for site pages."""

    key = models.CharField(max_length=64, db_index=True, unique=True)
    value = models.TextField(default="")

    class Meta:
        ordering = ["key"]
        verbose_name = "web › content"
        verbose_name_plural = "web › contents"

    def __str__(self) -> str:
        return self.key


def get_contents(key_prefix: str) -> dict[str, dict[str, str]]:
    """Get all content entries matching a key prefix as a nested dict.

    Keys are split on "." to create a nested structure accessible via Django
    template dot notation. For example, "homepage.title" becomes
    ``{"homepage": {"title": "..."}}``.

    :param key_prefix: Prefix to filter content keys.
    :returns: Nested dictionary of content values.
    """
    result: dict[str, dict[str, str]] = {}

    for content in Content.objects.filter(key__startswith=key_prefix):
        parts = content.key.split(".", maxsplit=1)
        if len(parts) == 2:
            result.setdefault(parts[0], {})[parts[1]] = content.value

    return result
