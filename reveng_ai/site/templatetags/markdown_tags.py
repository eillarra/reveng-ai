"""Template filters for Markdown rendering."""

import mistune
from django import template
from django.utils.safestring import mark_safe


register = template.Library()

_markdown = mistune.create_markdown(escape=False)


@register.filter(name="markdown")
def render_markdown(value: str) -> str:
    """Render a Markdown string to HTML.

    :param value: Markdown text.
    :returns: Safe HTML string.
    """
    if not value:
        return ""
    return mark_safe(_markdown(value))
