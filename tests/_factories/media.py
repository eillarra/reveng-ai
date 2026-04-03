"""Factory for Video model."""

from factory import Sequence
from factory.django import DjangoModelFactory

from reveng_ai.models import Video


class VideoFactory(DjangoModelFactory):
    """Factory for Video model."""

    class Meta:
        model = Video

    title = Sequence(lambda n: f"Video {n}")
    url = Sequence(lambda n: f"https://www.youtube.com/watch?v={n:011d}")
