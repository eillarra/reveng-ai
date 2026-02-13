"""Template filters for form field access."""

from django import template


register = template.Library()


@register.filter(name="get_invite_field")
def get_invite_field(form, session_pk):
    """Return the invite code field for a given session pk.

    :param form: The form instance.
    :param session_pk: The session primary key.
    :returns: The bound form field.
    """
    return form[f"invite_code_{session_pk}"]
