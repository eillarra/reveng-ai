"""Generic file attachment model reusable across any content type."""

from __future__ import annotations

import base64
import logging
import os
import secrets
from functools import partial
from typing import TYPE_CHECKING

from django.contrib.auth.models import Group
from django.contrib.contenttypes.fields import GenericForeignKey, GenericRelation
from django.contrib.contenttypes.models import ContentType
from django.db import models, transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver
from django.urls import reverse
from django.utils.text import slugify

from reveng_ai.models.base import BaseModel
from reveng_ai.services.s3 import delete_s3_object


logger = logging.getLogger(__name__)


if TYPE_CHECKING:
    from reveng_ai.models.event_registrations import Registration


EVENT_TRUSTED_GROUP_NAMES = {"project support group"}


def get_upload_path(instance: File, filename: str) -> str:
    """Build a unique, collision-free upload path for a file.

    The path is independent of visibility; access control is enforced at
    request-time by the ``/files/`` proxy view. A short random suffix
    prevents naming collisions.

    :param instance: The File model instance being saved.
    :param filename: The original filename uploaded by the user.
    :returns: A safe, unique file path for S3 storage.
    """
    unique_id = base64.urlsafe_b64encode(secrets.token_bytes(6)).decode("utf-8").rstrip("=")
    name, ext = os.path.splitext(filename)
    clean_name = slugify(name)[:40] or "file"
    clean_ext = ext.lower() if ext else ""
    return f"{instance.content_type_id}/{instance.object_id}/{clean_name}-{unique_id}{clean_ext}"


class FileType(models.TextChoices):
    """Enumeration of supported file types for categorisation."""

    DEFAULT = "default", "Default"
    IMAGE = "image", "Image"
    COVER = "cover", "Cover image"
    DOCUMENT = "document", "Document"
    PDF = "pdf", "PDF"


class File(BaseModel):
    """A file attachment that can be linked to any model via the ContentType framework.

    Access is evaluated at request-time by ``is_accessible_by_user``:

    - public files are available to everyone,
    - private files can be granted through ``allowed_groups``,
    - files attached to sessions can also be granted to session participants.
    """

    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE, related_name="reveng_files")
    object_id = models.PositiveIntegerField()
    content_object = GenericForeignKey("content_type", "object_id")

    file = models.FileField(upload_to=get_upload_path)
    label = models.CharField(max_length=200, blank=True, default="", help_text="Display name for the file")
    file_type = models.CharField(max_length=20, choices=FileType.choices, default=FileType.DEFAULT)
    position = models.PositiveSmallIntegerField(default=0)
    is_public = models.BooleanField(default=False)
    allowed_groups = models.ManyToManyField(
        Group,
        blank=True,
        related_name="reveng_files",
        help_text="Optional group override for private file access.",
    )

    class Meta:
        app_label = "reveng_ai"
        ordering = ["content_type", "object_id", "position"]
        verbose_name = "file"
        verbose_name_plural = "files"

    def __str__(self) -> str:
        return self.label or self.file.name

    @property
    def url(self) -> str:
        """Canonical proxy URL for this file.

        :returns: URL path handled by ``MediaFileView``.
        """
        return reverse("media_file", args=[self.file.name])

    def is_accessible_by_user(self, user: object) -> bool:
        """Check whether the given user may access this file.

        Public files are accessible to everyone. Private files are accessible to:

        - users in file-level ``allowed_groups`` when set,
        - participants of the linked session when the file is attached to a session,
        - otherwise, users in ``allowed_groups`` on the parent object (e.g. Folder).

        :param user: The user requesting access.
        :returns: True if the user is allowed to access the file.
        """
        if self.content_object is None:
            return False

        if self.is_public:
            return True

        if not getattr(user, "is_authenticated", False):
            return False

        parent_object = self.content_object
        is_session_file = self.content_type.model == "session" and parent_object is not None
        is_session_participant = parent_object.has_participant(user) if is_session_file else False
        is_event_trusted_group_member = (
            bool({name.strip().casefold() for name in getattr(user, "group_names", set())} & EVENT_TRUSTED_GROUP_NAMES)
            if is_session_file
            else False
        )

        if self.pk:
            file_group_ids = {group.pk for group in self.allowed_groups.all()}
            if file_group_ids:
                if getattr(user, "group_ids", set()) & file_group_ids:
                    return True
                return is_session_participant or is_event_trusted_group_member

        if parent_object is not None and hasattr(parent_object, "allowed_groups"):
            folder_group_ids = {group.pk for group in parent_object.allowed_groups.all()}
            if folder_group_ids:
                return bool(getattr(user, "group_ids", set()) & folder_group_ids)

        return is_session_participant or is_event_trusted_group_member

    def is_accessible_by_registration(self, registration: Registration | None) -> bool:
        """Check whether a registration token grants access to this file.

        This is used for participant access without requiring a Django user
        account. The registration must be confirmed, hold a spot, and include
        the linked session.

        :param registration: Registration candidate.
        :returns: True if the registration may access this file.
        """
        if self.content_object is None:
            return False

        if self.is_public:
            return True

        if registration is None:
            return False

        if not getattr(registration, "is_confirmed", False):
            return False

        if not getattr(registration, "has_spot", False):
            return False

        parent_object = self.content_object
        is_session_file = self.content_type.model == "session" and parent_object is not None
        if not is_session_file:
            return False

        return parent_object.pk in registration.session_ids


class FilesMixin(models.Model):
    """Mixin that adds a generic ``rel_files`` relation to any model."""

    rel_files: GenericRelation = GenericRelation(File)

    class Meta:
        abstract = True


@receiver(pre_save, sender=File)
def remember_previous_file_name(sender: type, instance: File, **kwargs: object) -> None:
    """Remember the stored object key before an update.

    :param sender: The model class that sent the signal.
    :param instance: The File instance being saved.
    """
    if not instance.pk:
        instance._previous_file_name = ""
        return

    update_fields = kwargs.get("update_fields")
    if update_fields is not None and "file" not in update_fields:
        instance._previous_file_name = ""
        return

    instance._previous_file_name = sender.objects.filter(pk=instance.pk).values_list("file", flat=True).first() or ""


def _delete_stored_object(key: str) -> None:
    """Delete a stored object, logging failures.

    :param key: Stored object key.
    """
    try:
        delete_s3_object(key)
    except Exception:
        logger.warning("Failed to delete S3 object %s", key)


@receiver(post_save, sender=File)
def delete_replaced_file(sender: type, instance: File, created: bool, **kwargs: object) -> None:
    """Delete the previous stored object when a file upload is replaced.

    :param sender: The model class that sent the signal.
    :param instance: The File instance that was saved.
    :param created: Whether this was a new row.
    """
    previous_name = getattr(instance, "_previous_file_name", "")
    if created or not previous_name or previous_name == instance.file.name:
        return

    transaction.on_commit(partial(_delete_stored_object, previous_name))


@receiver(post_delete, sender=File)
def delete_file_on_delete(sender: type, instance: File, **kwargs: object) -> None:
    """Delete the S3 object when a File record is removed from the database.

    :param sender: The model class that sent the signal.
    :param instance: The File instance that was deleted.
    """
    transaction.on_commit(partial(_delete_stored_object, instance.file.name))
