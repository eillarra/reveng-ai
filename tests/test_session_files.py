"""Tests for the session file helpers."""

import pytest
from django.contrib.contenttypes.models import ContentType

from reveng_ai.models import File
from reveng_ai.services.session_files import get_file_display_name, get_session_files
from tests import EventFactory, SessionFactory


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
