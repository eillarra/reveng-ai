"""Factory for User model."""

from allauth.account.models import EmailAddress
from factory import PostGeneration, Sequence
from factory.django import DjangoModelFactory

from reveng_ai.models import User


class UserFactory(DjangoModelFactory):
    """Factory for User model."""

    class Meta:
        model = User
        skip_postgeneration_save = True

    username = Sequence(lambda n: f"user{n}")
    email = Sequence(lambda n: f"user{n}@example.com")

    @PostGeneration
    def verified_email(self, create: bool, extracted: object, **kwargs: object) -> None:
        """Give the user a verified primary email address."""
        if create and self.email:
            EmailAddress.objects.create(user=self, email=self.email, primary=True, verified=True)
