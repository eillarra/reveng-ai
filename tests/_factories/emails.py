"""Factory for EmailTemplate model."""

from factory import Sequence
from factory.django import DjangoModelFactory

from reveng_ai.models import EmailTemplate


class EmailTemplateFactory(DjangoModelFactory):
    """Factory for EmailTemplate model."""

    class Meta:
        model = EmailTemplate
        django_get_or_create = ("code",)

    code = "email.template"
    subject = Sequence(lambda n: f"Subject {n}")
    body = "Hello {{ registration.name }}."
