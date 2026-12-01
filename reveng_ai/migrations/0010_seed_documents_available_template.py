"""Seed the documents-available email template."""

from django.db import migrations


DOCUMENTS_AVAILABLE_SUBJECT = "New event documents available — RevEngAI"

DOCUMENTS_AVAILABLE_BODY = """\
Dear {{ registration.name }},

New documents are available for **{{ registration.event.title }}**.

[View event documents]({{ event_documents_url }})

You can also [manage your registration]({{ manage_url }}).

Best regards,
The RevEngAI team
"""


def seed_documents_available_template(apps, schema_editor):
    """Create the documents-available template if it does not exist yet."""
    EmailTemplate = apps.get_model("reveng_ai", "EmailTemplate")
    EmailTemplate.objects.get_or_create(
        code="registration.documents_available",
        defaults={
            "subject": DOCUMENTS_AVAILABLE_SUBJECT,
            "body": DOCUMENTS_AVAILABLE_BODY,
        },
    )


def unseed_documents_available_template(apps, schema_editor):
    """Remove the seeded documents-available template, leaving edited copies alone."""
    EmailTemplate = apps.get_model("reveng_ai", "EmailTemplate")
    template = EmailTemplate.objects.filter(code="registration.documents_available").first()
    # Compare in Python: MySQL collations are case-insensitive and may ignore accents.
    if template and template.subject == DOCUMENTS_AVAILABLE_SUBJECT and template.body == DOCUMENTS_AVAILABLE_BODY:
        template.delete()


class Migration(migrations.Migration):
    """Seed the documents-available email template."""

    dependencies = [
        ("reveng_ai", "0009_alter_event_is_open"),
    ]

    operations = [
        migrations.RunPython(seed_documents_available_template, unseed_documents_available_template),
    ]
