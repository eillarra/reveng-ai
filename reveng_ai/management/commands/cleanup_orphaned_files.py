"""Delete stored file objects that no File row references."""

import logging
import re
from argparse import ArgumentParser

from django.core.management.base import BaseCommand

from reveng_ai.models import File
from reveng_ai.services.s3 import delete_s3_object, list_s3_objects


MANAGED_KEY_RE = re.compile(r"^(?:(?:public|private)/)?\d+/\d+/")
logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """Sweep orphaned files left in S3 by past replacements or deletions."""

    help = "Delete S3 objects that are not referenced by any File row."

    def add_arguments(self, parser: ArgumentParser) -> None:
        """Add command options.

        :param parser: The argument parser supplied by Django.
        """
        parser.add_argument("--dry-run", action="store_true", help="Report orphans without deleting them.")

    def handle(self, *args: object, **options: object) -> None:
        """Delete unreferenced S3 objects.

        :param options: Parsed command options.
        """
        dangling = [file_obj for file_obj in File.objects.all() if file_obj.content_object is None]

        if options["dry_run"]:
            referenced = set(File.objects.exclude(file="").values_list("file", flat=True))
            orphaned = [
                key for key in list_s3_objects() if key not in referenced and MANAGED_KEY_RE.match(key) is not None
            ]
            self.stdout.write(f"Would delete {len(dangling)} dangling row(s) and {len(orphaned)} orphaned object(s).")
            return

        for file_obj in dangling:
            file_obj.delete()

        referenced = set(File.objects.exclude(file="").values_list("file", flat=True))
        orphaned = [key for key in list_s3_objects() if key not in referenced and MANAGED_KEY_RE.match(key) is not None]

        for key in orphaned:
            if File.objects.filter(file=key).exists():
                continue
            try:
                delete_s3_object(key)
            except Exception:
                logger.warning("Failed to delete orphaned S3 object %s", key, exc_info=True)

        self.stdout.write(f"Deleted {len(dangling)} dangling row(s) and {len(orphaned)} orphaned object(s).")
