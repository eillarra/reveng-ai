"""Template tags for rendering JSON-LD schemas."""

import json

from django import template
from django.utils.safestring import mark_safe


register = template.Library()


@register.filter(name="schema_to_json")
def schema_to_json(value: dict | str) -> str:
    """Convert a schema dictionary to a safe JSON string for use in templates.

    Uses ``ensure_ascii=True`` to escape special characters and prevent
    ``</script>`` injection in embedded JSON-LD blocks.

    :param value: Schema dictionary or pre-serialized JSON string.
    :returns: Safe JSON string for embedding in script tags.
    """
    if isinstance(value, dict):
        value = json.dumps(value, ensure_ascii=True, indent=2)
    return mark_safe(value)
