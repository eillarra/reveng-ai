"""Tests for data migrations that seed required rows."""

import importlib

import pytest
from allauth.account.models import EmailAddress
from allauth.socialaccount.models import SocialAccount
from django.apps import apps
from django.conf import settings
from django.contrib.sites.models import Site
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from reveng_ai.models import EmailTemplate
from tests import UserFactory


seed_migration = importlib.import_module("reveng_ai.migrations.0010_seed_documents_available_template")
site_migration = importlib.import_module("reveng_ai.migrations.0011_seed_site")
promoted_migration = importlib.import_module("reveng_ai.migrations.0012_seed_promoted_template")
verify_migration = importlib.import_module("reveng_ai.migrations.0013_verify_ugent_emails")
CODE = "registration.documents_available"
PROMOTED_CODE = "registration.promoted"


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


@pytest.mark.django_db
class TestSiteSeed:
    """Tests for the django_site data migration."""

    @pytest.mark.parametrize(
        ("site_url", "site_id", "expected_domain"),
        [
            ("https://reveng-ai.ugent.be", 1, "reveng-ai.ugent.be"),
            ("http://localhost:8000", 2, "localhost:8000"),
            ("reveng-ai.ugent.be", 3, "reveng-ai.ugent.be"),
            ("localhost:8000", 4, "localhost:8000"),
        ],
    )
    def test_forward_updates_site(self, site_url, site_id, expected_domain):
        Site.objects.update_or_create(pk=site_id, defaults={"domain": f"old-{site_id}.example", "name": "Old Site"})

        with override_settings(SITE_URL=site_url, SITE_ID=site_id):
            site_migration.seed_site(apps, None)

        site = Site.objects.get(pk=site_id)
        assert site.domain == expected_domain
        assert site.name == "RevEngAI"

    def test_forward_is_idempotent(self):
        site_migration.seed_site(apps, None)
        site_migration.seed_site(apps, None)

        site = Site.objects.get(pk=settings.SITE_ID)
        assert site.name == "RevEngAI"
        assert Site.objects.filter(pk=settings.SITE_ID).count() == 1

    @pytest.mark.parametrize("site_url", ["", " ", "https://", "/only/path"])
    def test_forward_requires_host(self, site_url):
        with override_settings(SITE_URL=site_url), pytest.raises(ImproperlyConfigured):
            site_migration.seed_site(apps, None)


@pytest.mark.django_db
class TestPromotedTemplateSeed:
    """Tests for the waitlist-promotion template data migration."""

    def test_forward_seeds_template(self):
        promoted_migration.seed_promoted_template(apps, None)

        template = EmailTemplate.objects.get(code=PROMOTED_CODE)
        assert template.subject == promoted_migration.PROMOTED_SUBJECT
        assert template.body == promoted_migration.PROMOTED_BODY

    def test_reverse_removes_seeded_template(self):
        promoted_migration.seed_promoted_template(apps, None)

        promoted_migration.unseed_promoted_template(apps, None)

        assert not EmailTemplate.objects.filter(code=PROMOTED_CODE).exists()

    def test_reverse_keeps_edited_template(self):
        promoted_migration.seed_promoted_template(apps, None)
        template = EmailTemplate.objects.get(code=PROMOTED_CODE)
        template.subject = "Edited subject"
        template.save(update_fields=["subject"])

        promoted_migration.unseed_promoted_template(apps, None)

        assert EmailTemplate.objects.filter(code=PROMOTED_CODE).exists()


@pytest.mark.django_db
class TestUGentEmailVerification:
    """Tests for the UGent email verification migration."""

    def test_forward_verifies_ugent_addresses(self):
        user = UserFactory.create(email="member@ugent.be")
        SocialAccount.objects.create(user=user, provider="ugent", uid="123")
        EmailAddress.objects.filter(user=user).update(verified=False)

        verify_migration.verify_ugent_emails(apps, None)

        assert EmailAddress.objects.get(user=user).verified is True

    def test_forward_leaves_other_providers_unverified(self):
        user = UserFactory.create(email="member@example.com")
        SocialAccount.objects.create(user=user, provider="microsoft", uid="123")
        EmailAddress.objects.filter(user=user).update(verified=False)

        verify_migration.verify_ugent_emails(apps, None)

        assert EmailAddress.objects.get(user=user).verified is False
