"""Template tags for rendering JSON-LD schemas."""

import json

from django import template
from django.utils.safestring import mark_safe


register = template.Library()

_JS_ESCAPES = str.maketrans({"<": "\\u003c", ">": "\\u003e", "&": "\\u0026"})


@register.filter(name="schema_to_json")
def schema_to_json(value: dict | str) -> str:
    """Convert a schema dictionary to a safe JSON string for use in templates.

    Escapes ``<``, ``>`` and ``&`` so a value such as ``</script>`` cannot
    close the surrounding script block.

    :param value: Schema dictionary or pre-serialized JSON string.
    :returns: Safe JSON string for embedding in script tags.
    """
    if isinstance(value, dict):
        value = json.dumps(value, ensure_ascii=True, indent=2)
    return mark_safe(value.translate(_JS_ESCAPES))
