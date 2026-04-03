"""Generic comment model reusable across any content type."""

from __future__ import annotations

from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from django.db import models

from reveng_ai.models.base import BaseModel


class Comment(BaseModel):
    """A private team comment attached to any model via the ContentType framework.

    Comments are always internal (visible only within the Hub) and attributed to
    a team member.  The generic FK means publications, posts, folders, or any
    future model can accumulate threaded team opinions without new through-tables.
    """

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name="reveng_comments")
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    author = models.ForeignKey(
        "reveng_ai.User",
        on_delete=models.SET_NULL,
        null=True,
        related_name="comments",
    )
    body = models.TextField()

    class Meta:
        app_label = "reveng_ai"
        indexes = [models.Index(fields=["content_type", "object_id"])]
        ordering = ["created_at"]
        verbose_name = "comment"
        verbose_name_plural = "comments"

    def __str__(self) -> str:
        return f"Comment by {self.author} on {self.content_object}"


class CommentsMixin(models.Model):
    """Mixin that adds a generic ``rel_comments`` relation to any model."""

    rel_comments: GenericRelation = GenericRelation(Comment)

    class Meta:
        abstract = True
