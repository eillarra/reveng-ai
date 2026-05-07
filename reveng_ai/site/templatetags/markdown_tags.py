"""Template filters for Markdown rendering."""

from django import template
from django.utils.safestring import mark_safe
from markdown_it import MarkdownIt


register = template.Library()

_markdown = MarkdownIt()


@register.filter(name="markdown")
def render_markdown(value: str) -> str:
    """Render a Markdown string to HTML.

    :param value: Markdown text.
    :returns: Safe HTML string.
    """
    if not value:
        return ""
    return mark_safe(_markdown.render(value))
