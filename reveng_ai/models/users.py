"""Custom user model for RevEng AI."""

from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Custom user model for future extensibility."""

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"

    def __str__(self) -> str:
        return self.username
