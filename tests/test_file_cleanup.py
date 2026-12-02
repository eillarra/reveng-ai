"""Tests for file lifecycle cleanup: replacement, cascades, and orphan sweeps."""

from unittest.mock import patch

import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from reveng_ai.models import File
from tests import EventFactory, SessionFactory


@pytest.mark.django_db
class TestFileLifecycleCleanup:
    """File rows and their stored objects follow their owning content."""

    def test_replacing_file_upload_deletes_previous_object(self, django_capture_on_commit_callbacks):
        session = SessionFactory.create()
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/old.pdf",
        )

        with (
            patch("reveng_ai.models.rel.files.delete_s3_object") as delete_object,
            django_capture_on_commit_callbacks(execute=True),
        ):
            file_obj.file = "1/1/new.pdf"
            file_obj.save()

        delete_object.assert_called_once_with("1/1/old.pdf")

    def test_label_only_update_keeps_stored_object(self, django_capture_on_commit_callbacks):
        session = SessionFactory.create()
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/keep.pdf",
        )

        with (
            patch("reveng_ai.models.rel.files.delete_s3_object") as delete_object,
            django_capture_on_commit_callbacks(execute=True),
        ):
            file_obj.label = "New label"
            file_obj.save(update_fields=["label"])

        delete_object.assert_not_called()

    def test_deleting_session_deletes_file_row_and_object(self, django_capture_on_commit_callbacks):
        session = SessionFactory.create()
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/session.pdf",
        )

        with (
            patch("reveng_ai.models.rel.files.delete_s3_object") as delete_object,
            django_capture_on_commit_callbacks(execute=True),
        ):
            session.delete()

        assert not File.objects.filter(pk=file_obj.pk).exists()
        delete_object.assert_called_once_with("1/1/session.pdf")

    def test_deleting_event_deletes_session_file_row_and_object(self, django_capture_on_commit_callbacks):
        event = EventFactory.create()
        session = SessionFactory.create(event=event)
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/event.pdf",
        )

        with (
            patch("reveng_ai.models.rel.files.delete_s3_object") as delete_object,
            django_capture_on_commit_callbacks(execute=True),
        ):
            event.delete()

        assert not File.objects.filter(pk=file_obj.pk).exists()
        delete_object.assert_called_once_with("1/1/event.pdf")

    def test_public_dangling_file_is_not_downloadable(self):
        session = SessionFactory.create()
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=999999,
            file="1/1/dangling.pdf",
            is_public=True,
        )

        with patch("reveng_ai.site.views.files.get_s3_response") as s3_fetch:
            response = Client().get(file_obj.url)

        s3_fetch.assert_not_called()
        assert response.status_code == 403

    def test_registration_route_dangling_file_returns_404(self):
        session = SessionFactory.create()
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=999999,
            file="1/1/dangling.pdf",
            is_public=True,
        )

        with patch("reveng_ai.site.views.files.get_s3_response") as s3_fetch:
            response = Client().get(reverse("registration_media_file", kwargs={"uuid": file_obj.uuid}))

        s3_fetch.assert_not_called()
        assert response.status_code == 404


@pytest.mark.django_db
class TestCleanupOrphanedFilesCommand:
    """The orphan sweep removes stored objects no File row references."""

    def test_command_deletes_unreferenced_objects(self, django_capture_on_commit_callbacks):
        session = SessionFactory.create()
        File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/used.pdf",
        )
        dangling = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=999999,
            file="1/1/dangling.pdf",
            is_public=True,
        )

        with (
            patch(
                "reveng_ai.management.commands.cleanup_orphaned_files.list_s3_objects",
                return_value=[
                    "1/1/used.pdf",
                    "1/1/orphan.pdf",
                    "private/1/1/legacy.pdf",
                    "static/logo.svg",
                ],
            ),
            patch("reveng_ai.management.commands.cleanup_orphaned_files.delete_s3_object") as delete_object,
            patch("reveng_ai.models.rel.files.delete_s3_object") as delete_dangling,
            django_capture_on_commit_callbacks(execute=True),
        ):
            call_command("cleanup_orphaned_files")

        assert not File.objects.filter(pk=dangling.pk).exists()
        delete_dangling.assert_called_once_with("1/1/dangling.pdf")
        delete_object.assert_any_call("1/1/orphan.pdf")
        delete_object.assert_any_call("private/1/1/legacy.pdf")

    def test_command_continues_after_a_delete_failure(self):
        with (
            patch(
                "reveng_ai.management.commands.cleanup_orphaned_files.list_s3_objects",
                return_value=["1/1/first.pdf", "1/1/second.pdf"],
            ),
            patch(
                "reveng_ai.management.commands.cleanup_orphaned_files.delete_s3_object",
                side_effect=[RuntimeError("S3 down"), None],
            ) as delete_object,
        ):
            call_command("cleanup_orphaned_files")

        assert delete_object.call_count == 2

    def test_command_dry_run_only_reports_orphans(self):
        with (
            patch(
                "reveng_ai.management.commands.cleanup_orphaned_files.list_s3_objects",
                return_value=["1/1/orphan.pdf"],
            ),
            patch("reveng_ai.management.commands.cleanup_orphaned_files.delete_s3_object") as delete_object,
        ):
            call_command("cleanup_orphaned_files", "--dry-run")

        delete_object.assert_not_called()
