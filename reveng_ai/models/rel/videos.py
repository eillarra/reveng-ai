"""Generic video relation reusable across any content type."""

from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from django.db import models


class RelatedVideo(models.Model):
    """Through model linking a :class:`~reveng_ai.models.media.Video` to any content object."""

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name="reveng_rel_videos")
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    video = models.ForeignKey("reveng_ai.Video", on_delete=models.CASCADE, related_name="related_to")
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        app_label = "reveng_ai"
        indexes = [models.Index(fields=["content_type", "object_id"])]
        ordering = ["content_type", "object_id", "position"]
        verbose_name = "related video"
        verbose_name_plural = "related videos"

    def __str__(self) -> str:
        return f"{self.content_object} – {self.video}"


class VideosMixin(models.Model):
    """Mixin that adds a generic ``rel_videos`` relation to any model."""

    rel_videos: GenericRelation = GenericRelation(RelatedVideo)

    class Meta:
        abstract = True
