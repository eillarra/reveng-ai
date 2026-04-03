"""Publication models for own and external academic/technical publications."""

from django.db import models
from django.urls import reverse

from .base import BaseModel
from .rel.comments import CommentsMixin
from .rel.files import FilesMixin


class Publication(CommentsMixin, FilesMixin, BaseModel):
    """An academic or technical publication — either by the RevEng AI team or external.

    Own publications (``is_own=True``) are papers or reports authored by team members.
    External publications are tracked for reference; setting ``doi`` enables future
    automated metadata scraping (title, abstract, venue, citation counts, etc.).

    Team opinions are added as :class:`~reveng_ai.models.rel.comments.Comment` records
    via ``rel_comments`` — multiple team members can comment, visible only in the Hub.
    Attach a PDF via ``rel_files`` using ``FileType.PDF``.
    """

    title = models.CharField(max_length=500)
    authors = models.TextField(help_text="Comma-separated list of author names")
    doi = models.CharField(
        max_length=250,
        blank=True,
        default="",
        db_index=True,
        help_text="DOI for metadata scraping, e.g. 10.1145/1234.5678",
    )
    year = models.PositiveSmallIntegerField(null=True, blank=True)
    venue = models.CharField(max_length=250, blank=True, default="", help_text="Journal or conference name")
    abstract = models.TextField(blank=True, default="")
    url = models.URLField(blank=True, default="", help_text="Full-text URL when no DOI is available")
    is_own = models.BooleanField(default=False, help_text="True if authored by a RevEng AI team member")

    class Meta:
        ordering = ["-year", "title"]
        verbose_name = "publication"
        verbose_name_plural = "publications"

    def __str__(self) -> str:
        return f"{self.title} ({self.year})" if self.year else self.title

    def get_absolute_url(self) -> str:
        """Return the canonical URL for the publications list page.

        :returns: URL string for the publications list page.
        """
        return reverse("publication_list")

    @property
    def doi_url(self) -> str | None:
        """Construct the canonical DOI resolver URL.

        :returns: Full ``https://doi.org/`` URL, or None if no DOI is set.
        """
        return f"https://doi.org/{self.doi}" if self.doi else None
