"""Document repository models for sharing files with external organisations."""

from django.contrib.auth.models import Group
from django.db import models

from .base import BaseModel
from .rel.files import FilesMixin


class Folder(FilesMixin, BaseModel):
    """A named folder for organising documents shared with external parties.

    Folders can be nested via the ``parent`` FK to create a simple hierarchy
    (e.g. "Partners / Ghent University").  Documents are attached as
    :class:`~reveng_ai.models.rel.files.File` records via ``rel_files``.

    The ``is_public`` flag controls whether the folder listing and its public
    files are accessible without authentication.  Individual files can further
    override visibility via their own ``is_public`` flag.
    """

    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="subfolders",
        help_text="Parent folder for nested organisation",
    )
    is_public = models.BooleanField(
        default=False,
        help_text="If True, the folder listing is visible without authentication",
    )
    allowed_groups = models.ManyToManyField(
        Group,
        blank=True,
        related_name="reveng_folders",
        help_text="Groups allowed to access private files in this folder.",
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "folder"
        verbose_name_plural = "folders"

    def __str__(self) -> str:
        if self.parent_id:
            return f"{self.parent} / {self.name}"
        return self.name
