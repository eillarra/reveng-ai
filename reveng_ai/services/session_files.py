"""Helpers for files attached to event sessions."""

from collections.abc import Iterable

from django.contrib.contenttypes.models import ContentType

from reveng_ai.models import File, Session


def get_session_files(sessions: Iterable[Session]) -> dict[int, list[File]]:
    """Fetch files attached to the given sessions, grouped by session id.

    Files are returned in ``File``'s default model order. No access control is
    applied: callers must filter with ``File.is_accessible_by_user()`` (and
    ``File.is_accessible_by_registration()`` where relevant).

    :param sessions: The sessions whose files should be loaded.
    :returns: Mapping of session primary key to attached files, in model order.
    """
    session_list = list(sessions)
    if not session_list:
        return {}

    session_content_type = ContentType.objects.get_for_model(Session)
    files = (
        File.objects.filter(
            content_type=session_content_type,
            object_id__in=[session.pk for session in session_list],
        )
        .select_related("content_type")
        .prefetch_related("allowed_groups")
    )

    files_by_session_id: dict[int, list[File]] = {}
    for file_obj in files:
        files_by_session_id.setdefault(file_obj.object_id, []).append(file_obj)
    return files_by_session_id


def get_file_display_name(file_obj: File) -> str:
    """Return the display label for a file, falling back to its basename.

    Unlike ``File.__str__``, this intentionally strips the storage path.

    :param file_obj: The file to label.
    :returns: The explicit label or the final path component of the stored name.
    """
    return file_obj.label or file_obj.file.name.split("/")[-1]
