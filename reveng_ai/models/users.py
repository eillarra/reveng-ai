"""Custom user model for RevEngAI."""

from functools import cached_property
from typing import Any

from django.contrib.auth.models import AbstractUser, Group
from django.db.models.signals import m2m_changed
from django.dispatch import receiver


class User(AbstractUser):
    """Custom user model for future extensibility."""

    class Meta:
        verbose_name = "user"

    def __str__(self) -> str:
        return self.username

    def refresh_from_db(self, *args: Any, **kwargs: Any) -> None:
        """Refresh the instance and drop cached group and email data."""
        super().refresh_from_db(*args, **kwargs)
        self.__dict__.pop("group_ids", None)
        self.__dict__.pop("group_names", None)
        self.__dict__.pop("email_verified", None)

    @cached_property
    def group_ids(self) -> set[int]:
        """Primary keys of the groups this user belongs to.

        Cached per instance so repeated access checks in one request do not
        issue a query each time. The cache is cleared when ``user.groups`` is
        modified through this instance or the instance is refreshed from the
        database.

        :returns: Set of group primary keys.
        """
        return set(self.groups.values_list("id", flat=True))

    @cached_property
    def group_names(self) -> set[str]:
        """Names of the groups this user belongs to.

        Cached and invalidated together with :attr:`group_ids`.

        :returns: Set of group names.
        """
        return set(self.groups.values_list("name", flat=True))

    @cached_property
    def email_verified(self) -> bool:
        """Whether the user's address is a verified ``EmailAddress``.

        Cached per instance so participant file access does not query per file;
        dropped on ``refresh_from_db``. Verification changes made through
        allauth apply to the next request's instance.

        :returns: True if the email matches a verified address.
        """
        if not self.email:
            return False
        return self.emailaddress_set.filter(email__iexact=self.email, verified=True).exists()


@receiver(m2m_changed, sender=User.groups.through)
def _invalidate_group_caches(
    sender: type, instance: User | Group, action: str, reverse: bool, **kwargs: object
) -> None:
    """Drop cached group data when membership changes through this instance.

    Reverse-manager changes arrive with the Group as ``instance``; the affected
    user instances are not reachable from the handler. Group renames do not emit
    ``m2m_changed`` either. Caches are intended for per-request user instances.
    """
    if not reverse and action in {"post_add", "post_remove", "post_clear"}:
        instance.__dict__.pop("group_ids", None)
        instance.__dict__.pop("group_names", None)
