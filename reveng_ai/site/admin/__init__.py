"""Django admin configuration for RevEng AI."""

from .contents import ContentAdmin
from .registrations import RegistrationAdmin


__all__ = [
    "ContentAdmin",
    "RegistrationAdmin",
]
