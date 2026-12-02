"""Tests for the session file helpers."""

import pytest
from django.contrib.contenttypes.models import ContentType

from reveng_ai.models import File, Registration, Session
from reveng_ai.services.session_files import get_file_display_name, get_session_files
from tests import EventFactory, FolderFactory, RegistrationFactory, SessionFactory


def _file(session, *, name: str, label: str = "", position: int = 0) -> File:
    return File.objects.create(
        content_type=ContentType.objects.get_for_model(session),
        object_id=session.pk,
        file=name,
        label=label,
        position=position,
    )


@pytest.mark.django_db
class TestGetSessionFiles:
    """Tests for grouping session files."""

    def test_empty_sessions_returns_empty_mapping(self):
        assert get_session_files([]) == {}

    def test_groups_files_by_session_in_model_order(self):
        event = EventFactory.create()
        session_a = SessionFactory.create(event=event)
        session_b = SessionFactory.create(event=event)
        _file(session_a, name="1/1/a2.pdf", label="A2", position=2)
        _file(session_a, name="1/1/a1.pdf", label="A1", position=1)
        _file(session_b, name="1/1/b.pdf", label="B")

        grouped = get_session_files([session_a, session_b])

        assert [file.label for file in grouped[session_a.pk]] == ["A1", "A2"]
        assert [file.label for file in grouped[session_b.pk]] == ["B"]

    def test_sessions_without_files_are_omitted(self):
        event = EventFactory.create()
        session_with_file = SessionFactory.create(event=event)
        session_without_file = SessionFactory.create(event=event)
        _file(session_with_file, name="1/1/a.pdf", label="A")

        grouped = get_session_files([session_with_file, session_without_file])

        assert list(grouped) == [session_with_file.pk]


class TestGetFileDisplayName:
    """Tests for the display-name fallback."""

    def test_uses_label_when_set(self):
        file_obj = File(file="1/1/paper.pdf", label="Paper")

        assert get_file_display_name(file_obj) == "Paper"

    def test_falls_back_to_basename(self):
        file_obj = File(file="1/1/paper.pdf", label="")

        assert get_file_display_name(file_obj) == "paper.pdf"


@pytest.mark.django_db
class TestRegistrationFileAccess:
    """Tests for registration-token file access via cached session membership."""

    def _setup(self) -> tuple[Registration, Session, File]:
        event = EventFactory.create()
        session = SessionFactory.create(event=event)
        registration = RegistrationFactory.create(event=event, is_confirmed=True, has_spot=True)
        registration.sessions.add(session)
        file_obj = _file(session, name="1/1/briefing.pdf")
        file_obj.content_object = session
        return registration, session, file_obj

    def test_session_membership_is_cached_across_files(self, django_assert_num_queries):
        registration, session, file_a = self._setup()
        file_b = _file(session, name="1/1/agenda.pdf")
        file_b.content_object = session

        with django_assert_num_queries(1):
            assert file_a.is_accessible_by_registration(registration) is True
            assert file_b.is_accessible_by_registration(registration) is True

    def test_session_membership_cache_invalidated_on_add(self):
        registration, _session, _file_obj = self._setup()
        other_session = SessionFactory.create(event=registration.event)
        other_file = _file(other_session, name="1/1/other.pdf")
        other_file.content_object = other_session

        assert other_file.is_accessible_by_registration(registration) is False

        registration.sessions.add(other_session)

        assert other_file.is_accessible_by_registration(registration) is True

    def test_session_membership_cache_invalidated_on_remove(self):
        registration, session, _file_obj = self._setup()
        assert registration.session_ids == {session.pk}

        registration.sessions.remove(session)

        assert registration.session_ids == set()

    def test_session_membership_cache_invalidated_on_clear(self):
        registration, _session, _file_obj = self._setup()
        assert registration.session_ids

        registration.sessions.clear()

        assert registration.session_ids == set()

    def test_session_membership_cache_invalidated_on_refresh(self):
        registration, _session, _file_obj = self._setup()
        assert registration.session_ids

        Registration.sessions.through.objects.filter(registration=registration).delete()
        registration.refresh_from_db()

        assert registration.session_ids == set()

    def test_public_file_is_accessible_without_registration(self):
        event = EventFactory.create()
        session = SessionFactory.create(event=event)
        file_obj = _file(session, name="1/1/public.pdf")
        file_obj.is_public = True

        assert file_obj.is_accessible_by_registration(None) is True

    def test_private_file_without_registration_is_denied(self):
        _registration, _session, file_obj = self._setup()

        assert file_obj.is_accessible_by_registration(None) is False

    def test_unconfirmed_registration_is_denied(self):
        registration, _session, file_obj = self._setup()
        registration.is_confirmed = False

        assert file_obj.is_accessible_by_registration(registration) is False

    def test_waitlisted_registration_is_denied(self):
        registration, _session, file_obj = self._setup()
        registration.has_spot = False

        assert file_obj.is_accessible_by_registration(registration) is False

    def test_non_session_file_is_denied(self):
        folder = FolderFactory.create()
        file_obj = File.objects.create(
            content_type=ContentType.objects.get_for_model(folder),
            object_id=folder.pk,
            file="1/1/folder.pdf",
        )
        registration = RegistrationFactory.create(is_confirmed=True, has_spot=True)

        assert file_obj.is_accessible_by_registration(registration) is False
