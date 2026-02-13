"""Template tags for rendering JSON-LD schemas."""

import json

from django import template
from django.utils.safestring import mark_safe


register = template.Library()


@register.filter(name="schema_to_json")
def schema_to_json(value: dict | str) -> str:
    """Convert a schema dictionary to a safe JSON string for use in templates.

    :param value: Schema dictionary or pre-serialized JSON string.
    :returns: Safe JSON string for embedding in script tags.
    """
    if isinstance(value, str):
        return mark_safe(value)
    return mark_safe(json.dumps(value, ensure_ascii=False, indent=2))
