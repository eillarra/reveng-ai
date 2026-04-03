"""Standalone media models (videos)."""

from django.db import models

from .base import BaseModel


class Video(BaseModel):
    """A standalone video resource (YouTube, Vimeo, or any URL).

    Platform-specific logic such as embed URL generation or thumbnail
    extraction can be derived from ``url`` on the fly and added later
    without requiring a migration.
    """

    title = models.CharField(max_length=250)
    url = models.URLField(help_text="Full YouTube, Vimeo, or direct video URL")
    description = models.TextField(blank=True, default="")
    published_at = models.DateField(null=True, blank=True)
    is_public = models.BooleanField(default=True)

    class Meta:
        ordering = ["-published_at", "title"]
        verbose_name = "video"
        verbose_name_plural = "videos"

    def __str__(self) -> str:
        return self.title
