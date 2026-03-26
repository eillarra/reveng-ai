"""Email template model for admin-editable transactional emails."""

from typing import Any

from django.db import models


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
        verbose_name_plural = "email templates"

    def __str__(self) -> str:
        return self.code

    def render(self, context: dict[str, Any]) -> tuple[str, str, str]:
        """Render the template with the given context.

        :param context: A dictionary of template context variables.
        :returns: Tuple of (subject, plain_text_body, html_body).
        """
        import mistune
        from django.template import Context, Template

        ctx = Context(context)
        subject = Template(self.subject).render(ctx)
        body = Template(self.body).render(ctx)
        html_body = mistune.create_markdown(escape=False)(body)
        return subject, body, html_body
