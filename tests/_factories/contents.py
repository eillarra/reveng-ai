"""Factories for Content and Post models."""

from factory import Sequence, SubFactory
from factory.django import DjangoModelFactory

from reveng_ai.models import Content, Post

from .users import UserFactory


class ContentFactory(DjangoModelFactory):
    """Factory for Content model."""

    class Meta:
        model = Content

    key = Sequence(lambda n: f"test.key{n}")
    value = Sequence(lambda n: f"Test value {n}")


class PostFactory(DjangoModelFactory):
    """Factory for Post model."""

    class Meta:
        model = Post

    title = Sequence(lambda n: f"Post {n}")
    author = SubFactory(UserFactory)
