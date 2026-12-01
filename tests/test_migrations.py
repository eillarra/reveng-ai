"""Tests for data migrations that seed required rows."""

import importlib

import pytest
from django.apps import apps

from reveng_ai.models import EmailTemplate


seed_migration = importlib.import_module("reveng_ai.migrations.0010_seed_documents_available_template")
CODE = "registration.documents_available"


@pytest.mark.django_db
class TestDocumentsAvailableTemplateSeed:
    """Tests for the documents-available template data migration."""

    def test_forward_seeds_template(self):
        seed_migration.seed_documents_available_template(apps, None)

        template = EmailTemplate.objects.get(code=CODE)
        assert template.subject == seed_migration.DOCUMENTS_AVAILABLE_SUBJECT
        assert template.body == seed_migration.DOCUMENTS_AVAILABLE_BODY

    def test_reverse_removes_seeded_template(self):
        seed_migration.seed_documents_available_template(apps, None)

        seed_migration.unseed_documents_available_template(apps, None)

        assert not EmailTemplate.objects.filter(code=CODE).exists()

    def test_reverse_keeps_edited_template(self):
        seed_migration.seed_documents_available_template(apps, None)
        template = EmailTemplate.objects.get(code=CODE)
        template.subject = "Edited subject"
        template.save(update_fields=["subject"])

        seed_migration.unseed_documents_available_template(apps, None)

        assert EmailTemplate.objects.filter(code=CODE).exists()
