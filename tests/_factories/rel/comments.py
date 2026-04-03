"""Factory for Comment model."""

from factory import SubFactory
from factory.django import DjangoModelFactory

from reveng_ai.models import Comment

from ..users import UserFactory


class CommentFactory(DjangoModelFactory):
    """Factory for Comment model."""

    class Meta:
        model = Comment

    author = SubFactory(UserFactory)
    body = "This is a test comment."
