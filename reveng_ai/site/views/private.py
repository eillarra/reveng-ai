"""Authenticated-only private area views."""

from collections.abc import Iterable
from uuid import UUID

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.template.defaultfilters import filesizeformat
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from reveng_ai.models import Event, File, Folder, User
from reveng_ai.services.session_files import get_file_display_name, get_session_files

from .base import WebView


def _folder_is_accessible(folder: Folder, user: User) -> bool:
    """Check whether a folder is visible for the given user.

    :param folder: Folder candidate.
    :param user: Requesting user.
    :returns: True when the user may browse this folder.
    """
    if folder.is_public:
        return True

    group_ids = {group.pk for group in folder.allowed_groups.all()}

    if not group_ids:
        return False

    return bool(getattr(user, "group_ids", set()) & group_ids)


def _set_display_metadata(file_obj: File) -> None:
    """Attach template-facing display name and size to a file.

    :param file_obj: The file to annotate in place.
    """
    file_obj.display_name = get_file_display_name(file_obj)

    try:
        file_obj.display_size = filesizeformat(file_obj.file.size)
    except Exception:
        file_obj.display_size = "size unavailable"


@method_decorator(never_cache, name="dispatch")
class PrivateAreaView(LoginRequiredMixin, WebView):
    """Private area landing page with top-level accessible folders."""

    template_name = "private/index.html"
    page_title = "Private Area - RevEngAI"
    include_in_llms = False

    def get(self, request: HttpRequest) -> HttpResponse:
        """Render the private area landing page.

        :param request: Incoming HTTP request.
        :returns: Rendered page containing top-level folders.
        """
        root_folders = Folder.objects.filter(parent__isnull=True).prefetch_related("allowed_groups")
        visible_folders = [folder for folder in root_folders if _folder_is_accessible(folder, request.user)]
        document_entries = [
            {"name": folder.name, "url": reverse("private_folder", kwargs={"uuid": folder.uuid})}
            for folder in visible_folders
        ]
        document_entries.append({"name": "Events", "url": reverse("private_events")})
        document_entries.sort(key=lambda entry: entry["name"].lower())
        return self.render(request, {"document_entries": document_entries})


@method_decorator(never_cache, name="dispatch")
class PrivateFolderView(LoginRequiredMixin, WebView):
    """Folder detail view for private-area file navigation."""

    template_name = "private/folder.html"
    page_title = "Private Area - RevEngAI"
    include_in_llms = False

    @staticmethod
    def _visible_folders(folders: Iterable[Folder], user: User) -> list[Folder]:
        """Filter a collection of folders to only visible ones.

        :param folders: Candidate folders.
        :param user: Requesting user.
        :returns: List of visible folders.
        """
        return [folder for folder in folders if _folder_is_accessible(folder, user)]

    def _breadcrumbs(self, folder: Folder, user: User) -> list[Folder]:
        """Build a parent-first breadcrumb chain for the current folder.

        :param folder: Current folder.
        :param user: Requesting user.
        :returns: List of visible folders from root to current.
        """
        chain: list[Folder] = []
        current: Folder | None = folder
        seen: set[int] = set()

        while current is not None and current.pk not in seen:
            seen.add(current.pk)
            if _folder_is_accessible(current, user):
                chain.append(current)
            current = current.parent

        chain.reverse()
        return chain

    def get(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        """Render a private folder with visible subfolders and files.

        :param request: Incoming HTTP request.
        :param uuid: Folder UUID.
        :returns: Rendered folder page.
        :raises PermissionDenied: If the folder is not accessible.
        """
        folder = get_object_or_404(
            Folder.objects.prefetch_related(
                "allowed_groups",
                "subfolders__allowed_groups",
                Prefetch(
                    "rel_files",
                    queryset=File.objects.select_related("content_type").prefetch_related("allowed_groups"),
                ),
            ),
            uuid=uuid,
        )

        if not _folder_is_accessible(folder, request.user):
            raise PermissionDenied("You do not have permission to access this folder.")

        subfolders = sorted(
            self._visible_folders(folder.subfolders.all(), request.user),
            key=lambda item: item.name.lower(),
        )
        files: list[File] = []

        for file_obj in folder.rel_files.all():
            file_obj.content_object = folder
            if file_obj.is_accessible_by_user(request.user):
                files.append(file_obj)

        for file_obj in files:
            _set_display_metadata(file_obj)

        files.sort(key=lambda item: (item.display_name.lower(), item.updated_at))

        return self.render(
            request,
            {
                "folder": folder,
                "breadcrumbs": self._breadcrumbs(folder, request.user),
                "subfolders": subfolders,
                "files": files,
            },
        )


@method_decorator(never_cache, name="dispatch")
class PrivateEventListView(LoginRequiredMixin, WebView):
    """Virtual list of events for documents navigation."""

    template_name = "private/events.html"
    page_title = "Private Area - RevEngAI"
    include_in_llms = False

    def get(self, request: HttpRequest) -> HttpResponse:
        """Render all events with a date-prefixed display label.

        :param request: Incoming HTTP request.
        :returns: Rendered events list page.
        """
        events = list(Event.objects.order_by("-start_date"))
        return self.render(request, {"events": events})


@method_decorator(never_cache, name="dispatch")
class PrivateEventFilesView(LoginRequiredMixin, WebView):
    """Virtual session-grouped file list for one event."""

    template_name = "private/event_files.html"
    page_title = "Private Area - RevEngAI"
    include_in_llms = False

    def get(self, request: HttpRequest, uuid: UUID) -> HttpResponse:
        """Render accessible files for an event grouped by session.

        :param request: Incoming HTTP request.
        :param uuid: Event UUID.
        :returns: Rendered event files page.
        """
        event = get_object_or_404(Event.objects.prefetch_related("sessions"), uuid=uuid)
        sessions = list(event.sessions.all())
        files_by_session_id = get_session_files(sessions)

        session_file_groups: list[dict[str, object]] = []

        for session in sessions:
            session_files: list[File] = []

            for file_obj in files_by_session_id.get(session.pk, []):
                file_obj.content_object = session
                if file_obj.is_accessible_by_user(request.user):
                    session_files.append(file_obj)

            if not session_files:
                continue

            for file_obj in session_files:
                _set_display_metadata(file_obj)

            session_files.sort(key=lambda item: (item.display_name.lower(), item.updated_at))
            session_file_groups.append({"session": session, "files": session_files})

        return self.render(request, {"event": event, "session_file_groups": session_file_groups})
