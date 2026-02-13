"""Management command to seed initial content entries."""

from django.core.management.base import BaseCommand

from reveng_ai.models import Content


INITIAL_CONTENTS = [
    ("homepage.title", "RevEng AI"),
    ("homepage.description", "Reverse Engineering with AI — a research initiative at Ghent University."),
    ("homepage.content", ""),
    (
        "registration.intro",
        "Fill in the form below to register."
        " You will receive a confirmation email with a link to manage your registration.",
    ),
    ("registration.success_title", "Registration confirmed"),
    (
        "registration.success_message",
        "We have sent a confirmation email with a link you can use to update or cancel your registration.",
    ),
    ("registration.manage_title", "Manage your registration"),
    ("registration.deleted_title", "Registration cancelled"),
    ("registration.deleted_message", "Your registration has been successfully deleted."),
]


class Command(BaseCommand):
    """Seed the database with initial content entries."""

    help = "Create initial Content entries if they don't exist."

    def handle(self, *args, **options):
        """Create content entries, skipping any that already exist."""
        created_count = 0

        for key, value in INITIAL_CONTENTS:
            _, created = Content.objects.get_or_create(key=key, defaults={"value": value})
            if created:
                created_count += 1
                self.stdout.write(f"  Created: {key}")
            else:
                self.stdout.write(f"  Skipped (exists): {key}")

        self.stdout.write(self.style.SUCCESS(f"\nDone. Created {created_count} content entries."))
