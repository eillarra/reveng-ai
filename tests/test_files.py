"""Tests for the S3 file proxy views."""

from types import SimpleNamespace
from unittest.mock import patch

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.test import Client
from django.urls import reverse

from reveng_ai.models import File
from tests import EventFactory, FolderFactory, RegistrationFactory, SessionFactory, UserFactory


def _s3_response(content: bytes = b"content") -> SimpleNamespace:
    """Build a minimal stand-in for a streaming S3 response.

    :param content: Body bytes yielded by the fake stream.
    :returns: Object exposing the ``raw`` iterator and ``headers`` mapping.
    """
    return SimpleNamespace(
        raw=iter([content]),
        headers={"Content-Type": "application/pdf", "Content-Length": str(len(content))},
    )


def _file_for(folder, name: str, *, is_public: bool) -> File:
    """Create a file attached to a folder.

    :param folder: Folder the file belongs to.
    :param name: Storage name for the file.
    :param is_public: Whether the file is public.
    :returns: The created File instance.
    """
    return File.objects.create(
        content_type=ContentType.objects.get_for_model(folder),
        object_id=folder.pk,
        file=name,
        is_public=is_public,
    )


@pytest.mark.django_db
class TestMediaFileView:
    """Tests for the ``/files/`` proxy access control and response shape."""

    def test_unknown_path_returns_404(self):
        with patch("reveng_ai.site.views.files.get_s3_response", return_value=_s3_response()) as s3_fetch:
            response = Client().get(reverse("media_file", args=["1/1/missing.pdf"]))

        s3_fetch.assert_not_called()
        assert response.status_code == 404

    def test_anonymous_user_cannot_fetch_private_file(self):
        folder = FolderFactory.create()
        file_obj = _file_for(folder, "1/1/private.pdf", is_public=False)

        with patch("reveng_ai.site.views.files.get_s3_response", return_value=_s3_response()) as s3_fetch:
            response = Client().get(file_obj.url)

        s3_fetch.assert_not_called()
        assert response.status_code == 403

    def test_authenticated_non_member_cannot_fetch_private_file(self):
        folder = FolderFactory.create()
        file_obj = _file_for(folder, "1/1/private.pdf", is_public=False)
        user = UserFactory.create(email="outsider@example.com")
        client = Client()
        client.force_login(user)

        with patch("reveng_ai.site.views.files.get_s3_response", return_value=_s3_response()) as s3_fetch:
            response = client.get(file_obj.url)

        s3_fetch.assert_not_called()
        assert response.status_code == 403

    def test_group_member_can_fetch_private_file(self):
        group = Group.objects.create(name="Members")
        folder = FolderFactory.create()
        folder.allowed_groups.add(group)
        file_obj = _file_for(folder, "1/1/private.pdf", is_public=False)
        user = UserFactory.create(email="member@example.com")
        user.groups.add(group)
        client = Client()
        client.force_login(user)

        with patch("reveng_ai.site.views.files.get_s3_response", return_value=_s3_response()):
            response = client.get(file_obj.url)

        assert response.status_code == 200
        assert b"".join(response.streaming_content) == b"content"
        assert "private" in response["Cache-Control"]
        assert "no-store" in response["Cache-Control"]

    def test_participant_email_must_be_verified(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event)
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(session),
            object_id=session.pk,
            file="1/1/brief.pdf",
            is_public=False,
        )
        registration = RegistrationFactory.create(
            event=event, email="participant@example.com", is_confirmed=True, has_spot=True
        )
        registration.sessions.add(session)
        user = UserFactory.create(email="participant@example.com")
        EmailAddress.objects.filter(user=user).update(verified=False)
        client = Client()
        client.force_login(user)

        with patch("reveng_ai.site.views.files.get_s3_response", return_value=_s3_response()) as s3_fetch:
            denied = client.get(file_obj.url)

        s3_fetch.assert_not_called()
        assert denied.status_code == 403

        EmailAddress.objects.filter(user=user).update(verified=True)

        with patch("reveng_ai.site.views.files.get_s3_response", return_value=_s3_response()) as s3_fetch:
            allowed = client.get(file_obj.url)

        s3_fetch.assert_called_once_with(file_obj.file.name)
        assert allowed.status_code == 200

    def test_public_file_streams_without_shared_cache(self):
        folder = FolderFactory.create()
        file_obj = _file_for(folder, "1/1/public.pdf", is_public=True)

        with patch("reveng_ai.site.views.files.get_s3_response", return_value=_s3_response()):
            response = Client().get(file_obj.url)

        assert response.status_code == 200
        assert response.streaming is True
        assert b"".join(response.streaming_content) == b"content"
        assert response["Cache-Control"] == "private, max-age=3600"

    def test_public_to_private_flip_updates_cache_headers(self):
        group = Group.objects.create(name="Members")
        folder = FolderFactory.create()
        folder.allowed_groups.add(group)
        file_obj = _file_for(folder, "1/1/flip.pdf", is_public=True)
        user = UserFactory.create(email="member@example.com")
        user.groups.add(group)
        client = Client()
        client.force_login(user)

        with patch("reveng_ai.site.views.files.get_s3_response", return_value=_s3_response()):
            public_response = client.get(file_obj.url)

        assert public_response.status_code == 200
        assert "max-age=3600" in public_response["Cache-Control"]

        file_obj.is_public = False
        file_obj.save(update_fields=["is_public"])

        with patch("reveng_ai.site.views.files.get_s3_response", return_value=_s3_response()):
            private_response = client.get(file_obj.url)

        assert private_response.status_code == 200
        assert "no-store" in private_response["Cache-Control"]

    def test_gzipped_s3_body_does_not_forward_stored_length(self):
        folder = FolderFactory.create()
        file_obj = _file_for(folder, "1/1/diagram.svg", is_public=True)
        s3_response = _s3_response(b"decoded-svg")
        s3_response.headers.update({"Content-Encoding": "gzip", "Content-Length": "5"})

        with patch("reveng_ai.site.views.files.get_s3_response", return_value=s3_response):
            response = Client().get(file_obj.url)

        assert "Content-Length" not in response
        assert b"".join(response.streaming_content) == b"decoded-svg"

    def test_local_fallback_serves_file_when_s3_fails(self, settings, tmp_path):
        settings.MEDIA_ROOT = tmp_path
        folder = FolderFactory.create()
        file_obj = _file_for(folder, "1/1/local.pdf", is_public=True)
        local_path = tmp_path / "1" / "1" / "local.pdf"
        local_path.parent.mkdir(parents=True)
        local_path.write_bytes(b"local-bytes")

        with patch("reveng_ai.site.views.files.get_s3_response", side_effect=RuntimeError("s3 down")) as s3_fetch:
            response = Client().get(file_obj.url)

        s3_fetch.assert_called_once_with(file_obj.file.name)
        assert response.status_code == 200
        assert response.content == b"local-bytes"
        assert response["Content-Disposition"] == 'inline; filename="local.pdf"'
        assert "private" in response["Cache-Control"]
        assert "max-age=3600" in response["Cache-Control"]

    def test_local_fallback_returns_404_when_file_missing(self, settings, tmp_path):
        settings.MEDIA_ROOT = tmp_path
        folder = FolderFactory.create()
        file_obj = _file_for(folder, "1/1/missing-local.pdf", is_public=True)

        with patch("reveng_ai.site.views.files.get_s3_response", side_effect=RuntimeError("s3 down")) as s3_fetch:
            response = Client().get(file_obj.url)

        s3_fetch.assert_called_once_with(file_obj.file.name)
        assert response.status_code == 404

    def test_local_fallback_rejects_path_traversal(self, settings, tmp_path):
        media_root = tmp_path / "media"
        media_root.mkdir()
        settings.MEDIA_ROOT = media_root
        (tmp_path / "outside.pdf").write_bytes(b"secret")
        folder = FolderFactory.create()
        file_obj = _file_for(folder, "../outside.pdf", is_public=True)

        with patch("reveng_ai.site.views.files.get_s3_response", side_effect=RuntimeError("s3 down")):
            response = Client().get(file_obj.url)

        assert response.status_code == 404
