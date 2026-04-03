"""Content models: key-value page content and blog posts."""

from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from .base import BaseModel
from .rel.files import FilesMixin
from .rel.videos import VideosMixin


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


class Post(FilesMixin, VideosMixin, BaseModel):
    """A blog post with optional linked videos and file attachments (e.g. cover images).

    Files attached via ``rel_files`` should use ``FileType.IMAGE`` for inline images
    and ``FileType.COVER`` for the hero/cover image.  Videos attached via
    ``rel_videos`` are ordered by ``position``.
    """

    title = models.CharField(max_length=250)
    slug = models.SlugField(max_length=250, unique=True)
    content = models.TextField(blank=True, default="", help_text="Markdown content body")
    published_at = models.DateTimeField(null=True, blank=True)
    is_published = models.BooleanField(default=False)
    author = models.ForeignKey(
        "reveng_ai.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )

    class Meta:
        ordering = ["-published_at"]
        verbose_name = "post"
        verbose_name_plural = "posts"

    def __str__(self) -> str:
        return self.title

    def get_permanent_id_url(self) -> str:
        """Return the stable, PK-only URL used as schema.org @id.

        Visiting this URL redirects to the current canonical slug URL.

        :returns: URL string for the post PK redirect.
        """
        return reverse("post_redirect", kwargs={"pk": self.pk})

    def get_absolute_url(self) -> str:
        """Return the canonical URL for this post.

        :returns: URL string for the post detail page.
        """
        return reverse("post_detail", kwargs={"pk": self.pk, "slug": self.slug})

    def save(self, *args: object, **kwargs: object) -> None:
        """Auto-generate slug from title if not already set.

        :param args: Positional arguments forwarded to the parent save.
        :param kwargs: Keyword arguments forwarded to the parent save.
        """
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)
