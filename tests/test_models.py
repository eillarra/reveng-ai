"""Tests for RevEng AI models."""

from datetime import timedelta

import pytest
from django.db import IntegrityError
from django.utils import timezone

from reveng_ai.models import Registration
from reveng_ai.models.contents import get_contents
from tests import ContentFactory, EmailTemplateFactory, RegistrationFactory


@pytest.mark.django_db
class TestEmailTemplateModel:
    """Tests for the EmailTemplate model."""

    def test_str_returns_code(self):
        template = EmailTemplateFactory.create(code="registration.confirmation")
        assert str(template) == "registration.confirmation"

    def test_render_interpolates_subject_variables(self):
        template = EmailTemplateFactory.create(
            code="test.subject",
            subject="Hello {{ name }}",
            body="Body.",
        )
        subject, _, _ = template.render({"name": "Alice"})
        assert subject == "Hello Alice"

    def test_render_interpolates_body_variables(self):
        template = EmailTemplateFactory.create(
            code="test.body",
            subject="Subject",
            body="Dear {{ name }}, welcome.",
        )
        _, plain, _ = template.render({"name": "Bob"})
        assert "Bob" in plain

    def test_render_converts_body_markdown_to_html(self):
        template = EmailTemplateFactory.create(
            code="test.markdown",
            subject="Subject",
            body="**Bold text**",
        )
        _, _, html = template.render({})
        assert "<strong>Bold text</strong>" in html

    def test_render_supports_template_tags_in_body(self):
        template = EmailTemplateFactory.create(
            code="test.tags",
            subject="Subject",
            body="{% if show %}visible{% endif %}",
        )
        _, plain_shown, _ = template.render({"show": True})
        _, plain_hidden, _ = template.render({"show": False})
        assert "visible" in plain_shown
        assert "visible" not in plain_hidden


@pytest.mark.django_db
class TestContentModel:
    """Tests for the Content model."""

    def test_content_creation(self):
        content = ContentFactory.create(key="test.key", value="test value")
        assert content.key == "test.key"
        assert content.value == "test value"
        assert content.uuid is not None

    def test_content_str(self):
        content = ContentFactory.create(key="homepage.title")
        assert str(content) == "homepage.title"

    def test_get_contents_by_prefix(self):
        ContentFactory.create(key="reveng_ai.name", value="Reverse Engineering AI")
        ContentFactory.create(key="reveng_ai.alternateName", value="RevEng AI")
        ContentFactory.create(key="homepage.intro", value="Welcome!")
        ContentFactory.create(key="other.key", value="Other")

        result = get_contents("reveng_ai.")
        assert len(result["reveng_ai"]) == 2
        assert result["reveng_ai"]["alternateName"] == "RevEng AI"
        assert result["reveng_ai"]["name"] == "Reverse Engineering AI"

        result = get_contents("homepage.")
        assert result["homepage"]["intro"] == "Welcome!"
        assert "other" not in result

    def test_content_key_uniqueness(self):
        ContentFactory.create(key="unique.key")
        with pytest.raises(IntegrityError):
            ContentFactory.create(key="unique.key")


@pytest.mark.django_db
class TestRegistrationModel:
    """Tests for the Registration model."""

    def test_registration_creation(self):
        registration = RegistrationFactory.create(
            name="Alice Smith",
            email="alice@example.com",
            affiliation="MIT",
        )
        assert registration.name == "Alice Smith"
        assert registration.email == "alice@example.com"
        assert registration.affiliation == "MIT"
        assert registration.is_confirmed is False
        assert registration.uuid is not None

    def test_registration_str(self):
        registration = RegistrationFactory.create(name="Bob", email="bob@example.com")
        assert str(registration) == "Bob (bob@example.com)"

    def test_registration_manage_url(self):
        registration = RegistrationFactory.create()
        url = registration.get_manage_url()
        assert str(registration.uuid) in url
        assert url.startswith("/register/")

    def test_registration_ordering(self):
        first = RegistrationFactory.create(name="First")
        Registration.objects.filter(pk=first.pk).update(created_at=timezone.now() - timedelta(seconds=5))
        second = RegistrationFactory.create(name="Second")

        registrations = list(Registration.objects.all())
        assert registrations[0] == second
        assert registrations[1] == first
