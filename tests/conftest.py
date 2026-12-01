"""Shared fixtures for RevEngAI tests."""

import importlib

import pytest
from django.apps import apps
from django.contrib.sites.models import Site

from tests._factories import EmailTemplateFactory


site_migration = importlib.import_module("reveng_ai.migrations.0011_seed_site")


@pytest.fixture
def seeded_site(db):
    """Apply the site-seed migration that ``DisableMigrations`` skips in tests."""
    site_migration.seed_site(apps, None)
    Site.objects.clear_cache()
    yield
    Site.objects.clear_cache()


@pytest.fixture
def email_templates(db):
    """Seed transactional email templates required by the email service."""
    EmailTemplateFactory.create(
        code="registration.confirmation",
        subject="Registration confirmation",
        body="Dear {{ registration.name }}, please confirm: [Confirm]({{ manage_url }})",
    )
    EmailTemplateFactory.create(
        code="registration.expired",
        subject="Registration expired",
        body=(
            "Your registration expired.{% if can_register_again %} [Register again]({{ registration_url }}){% endif %}"
        ),
    )
    EmailTemplateFactory.create(
        code="registration.documents_available",
        subject="New event documents available",
        body=(
            "Dear {{ registration.name }}, [View event documents]({{ event_documents_url }}). "
            "You can also [manage registration]({{ manage_url }})."
        ),
    )
    EmailTemplateFactory.create(
        code="registration.promoted",
        subject="A spot opened up",
        body="Dear {{ registration.name }}, a spot opened up: [manage registration]({{ manage_url }}).",
    )
