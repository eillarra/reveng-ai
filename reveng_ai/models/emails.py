"""Email template model for admin-editable transactional emails."""

import re
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models
from django.template import Template, TemplateSyntaxError


_FORBIDDEN_TAGS = re.compile(r"\{%-?\s*(load|include|extends|debug)\b")


class EmailTemplate(models.Model):
    """A transactional email template editable in the admin.

    The ``subject`` and ``body`` fields are rendered as Django templates,
    so they can reference context variables (e.g. ``{{ registration.name }}``)
    and use template filters (e.g. ``{{ date|date:"N j, Y" }}``).

    The ``body`` is written in Markdown; it is rendered to HTML for the
    HTML part of the email, and sent as-is for the plain-text part.
    """

    code = models.CharField(
        max_length=64,
        unique=True,
        help_text="Internal identifier, e.g. 'registration.confirmation'.",
    )
    subject = models.CharField(max_length=255, help_text="Email subject (Django template syntax supported).")
    body = models.TextField(help_text="Email body in Markdown format (Django template syntax supported).")

    class Meta:
        ordering = ["code"]
        verbose_name = "email template"

    def __str__(self) -> str:
        return self.code

    def clean(self) -> None:
        """Prevent dangerous template tags in admin-editable fields.

        :raises ValidationError: If ``subject`` or ``body`` contains forbidden template tags.
        """
        for field_name in ("subject", "body"):
            value = getattr(self, field_name, "")
            if _FORBIDDEN_TAGS.search(value):
                raise ValidationError(
                    {field_name: "Template tags 'load', 'include', 'extends', and 'debug' are not allowed."}
                )
            try:
                Template(value)
            except TemplateSyntaxError as exc:
                raise ValidationError({field_name: f"Invalid template syntax: {exc}"}) from exc

    def render(self, context: dict[str, Any]) -> tuple[str, str, str]:
        """Render the template with the given context.

        :param context: A dictionary of template context variables.
        :returns: Tuple of (subject, plain_text_body, html_body).
        """
        from django.template import Context
        from markdown_it import MarkdownIt

        ctx = Context(context)
        subject = Template(self.subject).render(ctx)
        body = Template(self.body).render(ctx)
        html_body = MarkdownIt().render(body)
        return subject, body, html_body
