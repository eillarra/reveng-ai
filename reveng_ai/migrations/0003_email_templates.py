"""Add EmailTemplate model and seed initial templates."""

from django.db import migrations, models


CONFIRMATION_BODY = """\
Dear {{ registration.name }},

Thank you for registering for **{{ registration.event.title }}**.

Please confirm your registration by clicking the link below:

[Confirm registration]({{ manage_url }})

**Your registration details:**

- **Event:** {{ registration.event.title }} — {{ registration.event.start_date|date:"N j, Y" }}
- **Name:** {{ registration.name }}
- **Email:** {{ registration.email }}
- **Affiliation:** {{ registration.affiliation }}

You can use this link to update your details or cancel your registration at any time.

*Or copy this URL: {{ manage_url }}*

Best regards,
The RevEng AI team
"""

EXPIRED_BODY = """\
Dear {{ registration.name }},

Your registration for **{{ registration.event.title }}** has been removed because it was \
not confirmed within the required time.

{% if can_register_again %}There are still spots available — you can register again here:

[Register again]({{ registration_url }})

{% endif %}Best regards,
The RevEng AI team
"""


def seed_templates(apps, schema_editor):
    """Seed the initial email templates."""
    EmailTemplate = apps.get_model("reveng_ai", "EmailTemplate")
    EmailTemplate.objects.create(
        code="registration.confirmation",
        subject="Registration confirmation — RevEng AI",
        body=CONFIRMATION_BODY,
    )
    EmailTemplate.objects.create(
        code="registration.expired",
        subject="Registration expired — RevEng AI",
        body=EXPIRED_BODY,
    )


class Migration(migrations.Migration):
    """Add EmailTemplate model."""

    dependencies = [
        ("reveng_ai", "0002_events"),
    ]

    operations = [
        migrations.CreateModel(
            name="EmailTemplate",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(help_text="Internal identifier, e.g. 'registration.confirmation'.", max_length=64, unique=True)),
                ("subject", models.CharField(help_text="Email subject (Django template syntax supported).", max_length=255)),
                ("body", models.TextField(help_text="Email body in Markdown format (Django template syntax supported).")),
            ],
            options={
                "verbose_name": "email template",
                "verbose_name_plural": "email templates",
                "ordering": ["code"],
            },
        ),
        migrations.RunPython(seed_templates, migrations.RunPython.noop),
    ]
