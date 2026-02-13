"""Tests for the registration flow."""

import pytest
from django.core import mail
from django.test import Client
from django.urls import reverse

from reveng_ai.models import Registration
from tests import RegistrationFactory


VALID_CODE = "testcode"


@pytest.mark.django_db
class TestRegistrationCode:
    """Tests for the registration code gate."""

    def test_missing_code_returns_404(self):
        client = Client()
        response = client.get(reverse("registration_create"))
        assert response.status_code == 404

    def test_invalid_code_returns_404(self):
        client = Client()
        response = client.get(reverse("registration_create") + "?code=wrong")
        assert response.status_code == 404

    def test_valid_code_returns_200(self):
        client = Client()
        response = client.get(reverse("registration_create") + f"?code={VALID_CODE}")
        assert response.status_code == 200

    def test_post_without_code_returns_404(self):
        client = Client()
        response = client.post(
            reverse("registration_create"),
            {
                "name": "Jane Doe",
                "email": "jane@example.com",
                "affiliation": "Stanford",
            },
        )
        assert response.status_code == 404
        assert Registration.objects.count() == 0


@pytest.mark.django_db
class TestRegistrationFlow:
    """Tests for the full registration workflow."""

    def test_registration_form_loads(self):
        client = Client()
        response = client.get(reverse("registration_create") + f"?code={VALID_CODE}")
        assert response.status_code == 200
        assert b"Register" in response.content

    def test_registration_submission(self):
        client = Client()
        response = client.post(
            reverse("registration_create") + f"?code={VALID_CODE}",
            {
                "name": "Jane Doe",
                "email": "jane@example.com",
                "affiliation": "Stanford",
            },
        )

        assert Registration.objects.count() == 1

        registration = Registration.objects.first()
        assert registration.name == "Jane Doe"
        assert registration.is_confirmed is False
        assert response.status_code == 302
        assert str(registration.uuid) in response.url

    def test_registration_sends_email(self):
        client = Client()
        client.post(
            reverse("registration_create") + f"?code={VALID_CODE}",
            {
                "name": "Jane Doe",
                "email": "jane@example.com",
                "affiliation": "Stanford",
            },
        )

        assert len(mail.outbox) == 1
        email = mail.outbox[0]
        assert "jane@example.com" in email.to
        assert "confirmation" in email.subject.lower()

        registration = Registration.objects.first()
        assert str(registration.uuid) in email.body

    def test_registration_form_validation(self):
        client = Client()
        response = client.post(
            reverse("registration_create") + f"?code={VALID_CODE}",
            {
                "name": "",
                "email": "invalid",
                "affiliation": "",
            },
        )
        assert response.status_code == 200
        assert Registration.objects.count() == 0

    def test_manage_page_confirms_registration(self):
        registration = RegistrationFactory.create(is_confirmed=False)
        client = Client()

        response = client.get(reverse("registration_manage", kwargs={"uuid": registration.uuid}))

        assert response.status_code == 200
        registration.refresh_from_db()
        assert registration.is_confirmed is True

    def test_manage_page_update(self):
        registration = RegistrationFactory.create(name="Original Name")
        client = Client()

        response = client.post(
            reverse("registration_manage", kwargs={"uuid": registration.uuid}),
            {"name": "Updated Name", "email": registration.email, "affiliation": registration.affiliation},
        )

        assert response.status_code == 200
        registration.refresh_from_db()
        assert registration.name == "Updated Name"

    def test_registration_deletion(self):
        registration = RegistrationFactory.create()
        client = Client()

        response = client.post(reverse("registration_delete", kwargs={"uuid": registration.uuid}))

        assert response.status_code == 302
        assert Registration.objects.count() == 0

    def test_success_page(self):
        registration = RegistrationFactory.create()
        client = Client()

        response = client.get(reverse("registration_success", kwargs={"uuid": registration.uuid}))

        assert response.status_code == 200
        assert registration.name.encode() in response.content

    def test_deleted_page(self):
        client = Client()
        response = client.get(reverse("registration_deleted"))
        assert response.status_code == 200


@pytest.mark.django_db
class TestHomepage:
    """Tests for the homepage view."""

    def test_homepage_loads(self):
        client = Client()
        response = client.get(reverse("homepage"))
        assert response.status_code == 200

    def test_homepage_has_schema(self):
        client = Client()
        response = client.get(reverse("homepage"))
        assert b"application/ld+json" in response.content
