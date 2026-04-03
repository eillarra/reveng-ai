"""Generic file attachment model reusable across any content type."""

from __future__ import annotations

import base64
import logging
import os
import secrets

from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils.text import slugify

from reveng_ai.models.base import BaseModel
from reveng_ai.services.s3 import delete_s3_object


logger = logging.getLogger(__name__)


def get_upload_path(instance: File, filename: str) -> str:
    """Build a unique, collision-free upload path for a file.

    The path prefix reflects visibility so S3 bucket policies can be
    applied per-prefix.  A short random suffix prevents naming collisions.

    :param instance: The File model instance being saved.
    :param filename: The original filename uploaded by the user.
    :returns: A safe, unique file path for S3 storage.
    """
    path_prefix = "public" if instance.is_public else "private"
    unique_id = base64.urlsafe_b64encode(secrets.token_bytes(6)).decode("utf-8").rstrip("=")
    name, ext = os.path.splitext(filename)
    clean_name = slugify(name)[:40] or "file"
    clean_ext = ext.lower() if ext else ""
    return f"{path_prefix}/{instance.content_type_id}/{instance.object_id}/{clean_name}-{unique_id}{clean_ext}"


class FileType(models.TextChoices):
    """Enumeration of supported file types for categorisation."""

    DEFAULT = "default", "Default"
    IMAGE = "image", "Image"
    COVER = "cover", "Cover image"
    DOCUMENT = "document", "Document"
    PDF = "pdf", "PDF"


class File(BaseModel):
    """A file attachment that can be linked to any model via the ContentType framework.

    The ``is_public`` flag determines both the S3 upload path prefix and access
    control: public files can be served without authentication, private files
    require the requesting user to be an authenticated staff member until a more
    granular access-control layer is added.
    """

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name="reveng_files")
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    file = models.FileField(upload_to=get_upload_path)
    label = models.CharField(max_length=200, blank=True, default="", help_text="Display name for the file")
    file_type = models.CharField(max_length=20, choices=FileType.choices, default=FileType.DEFAULT)
    position = models.PositiveSmallIntegerField(default=0)
    is_public = models.BooleanField(default=False)

    class Meta:
        app_label = "reveng_ai"
        ordering = ["content_type", "object_id", "position"]
        verbose_name = "file"
        verbose_name_plural = "files"

    def __str__(self) -> str:
        return self.label or self.file.name

    def is_accessible_by_user(self, user: object) -> bool:
        """Check whether the given user may access this file.

        Public files are accessible to everyone.  Private files are restricted to
        authenticated staff users until a more granular permission layer is added.

        :param user: The user requesting access.
        :returns: True if the user is allowed to access the file.
        """
        if self.is_public:
            return True
        return bool(getattr(user, "is_authenticated", False) and getattr(user, "is_staff", False))


class FilesMixin(models.Model):
    """Mixin that adds a generic ``rel_files`` relation to any model."""

    rel_files: GenericRelation = GenericRelation(File)

    class Meta:
        abstract = True


@receiver(post_delete, sender=File)
def delete_file_on_delete(sender: type, instance: File, **kwargs: object) -> None:
    """Delete the S3 object when a File record is removed from the database.

    :param sender: The model class that sent the signal.
    :param instance: The File instance that was deleted.
    """
    try:
        delete_s3_object(instance.file.name)
    except Exception:
        logger.warning("Failed to delete S3 object for file %s", instance.pk)
