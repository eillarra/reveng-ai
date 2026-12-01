"""Verify UGent social account emails created before verified provider emails."""

from django.db import migrations


def verify_ugent_emails(apps, schema_editor):
    """Mark every email address of a UGent social account as verified."""
    SocialAccount = apps.get_model("socialaccount", "SocialAccount")
    EmailAddress = apps.get_model("account", "EmailAddress")

    user_ids = SocialAccount.objects.filter(provider="ugent").values_list("user_id", flat=True)
    EmailAddress.objects.filter(user_id__in=user_ids, verified=False).update(verified=True)


class Migration(migrations.Migration):
    """Verify UGent social account email addresses."""

    dependencies = [
        ("account", "0009_emailaddress_unique_primary_email"),
        ("socialaccount", "0006_alter_socialaccount_extra_data"),
        ("reveng_ai", "0012_seed_promoted_template"),
    ]

    operations = [
        # Noop reverse: reverting would unverify addresses that may since have
        # been verified through the normal confirmation flow.
        migrations.RunPython(verify_ugent_emails, migrations.RunPython.noop),
    ]
