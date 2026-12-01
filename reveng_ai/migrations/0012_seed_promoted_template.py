"""Seed the waitlist-promotion email template."""

from django.db import migrations


PROMOTED_SUBJECT = "A spot opened up — RevEngAI"

PROMOTED_BODY = """\
Dear {{ registration.name }},

A spot opened up for **{{ registration.event.title }}** and your registration now holds a place.

[Manage your registration]({{ manage_url }})

Best regards,
The RevEngAI team
"""


def seed_promoted_template(apps, schema_editor):
    """Create the promotion template if it does not exist yet."""
    EmailTemplate = apps.get_model("reveng_ai", "EmailTemplate")
    EmailTemplate.objects.get_or_create(
        code="registration.promoted",
        defaults={"subject": PROMOTED_SUBJECT, "body": PROMOTED_BODY},
    )


def unseed_promoted_template(apps, schema_editor):
    """Remove the seeded template, leaving edited copies alone."""
    EmailTemplate = apps.get_model("reveng_ai", "EmailTemplate")
    template = EmailTemplate.objects.filter(code="registration.promoted").first()
    # Compare in Python: MySQL collations are case-insensitive and may ignore accents.
    if template and template.subject == PROMOTED_SUBJECT and template.body == PROMOTED_BODY:
        template.delete()


class Migration(migrations.Migration):
    """Seed the waitlist-promotion email template."""

    dependencies = [
        ("reveng_ai", "0011_seed_site"),
    ]

    operations = [
        migrations.RunPython(seed_promoted_template, unseed_promoted_template),
    ]
