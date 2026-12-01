"""Seed the django_site row used by sitemaps and agent metadata.

The host is a snapshot of ``SITE_URL`` at migration time; changing the site's
domain later needs a follow-up migration or deploy-time sync.
"""

from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import migrations


def seed_site(apps, schema_editor):
    """Point the current Site at ``SITE_URL`` and give it the project name."""
    raw_url = settings.SITE_URL.strip()
    parsed = urlparse(raw_url if "://" in raw_url else f"//{raw_url.removeprefix('//')}")
    domain = parsed.netloc
    if not domain:
        raise ImproperlyConfigured("SITE_URL must include a host.")

    Site = apps.get_model("sites", "Site")
    Site.objects.update_or_create(
        pk=getattr(settings, "SITE_ID", 1),
        defaults={"domain": domain, "name": "RevEngAI"},
    )


class Migration(migrations.Migration):
    """Seed the django_site row."""

    dependencies = [
        ("sites", "0002_alter_domain_unique"),
        ("reveng_ai", "0010_seed_documents_available_template"),
    ]

    operations = [
        # Noop reverse: deleting the row would strip ``SocialApp.sites`` links and
        # restoring the placeholder domain would restore the bug.
        migrations.RunPython(seed_site, migrations.RunPython.noop),
    ]
