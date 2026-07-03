"""Authenticated-only private area views."""

from collections.abc import Iterable

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404
from django.template.defaultfilters import filesizeformat
from django.urls import reverse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache

from reveng_ai.models import Event, File, Folder, Session

from .base import WebView


class PrivateAreaView(LoginRequiredMixin, WebView):
    """Private area landing page with top-level accessible folders."""

    template_name = "private/index.html"
    page_title = "Private Area - RevEngAI"
    include_in_llms = False

    @method_decorator(never_cache)
    def dispatch(self, request, *args, **kwargs):
        """Disable cache for user-specific private content."""
        return super().dispatch(request, *args, **kwargs)

    @staticmethod
    def _folder_is_accessible(folder: Folder, user: object) -> bool:
        """Check whether a folder is visible for the given user.

        :param folder: Folder candidate.
        :param user: Requesting user.
        :returns: True when the user may browse this folder.
        """
        if folder.is_public:
            return True

        group_ids = list(folder.allowed_groups.values_list("id", flat=True))
        if not group_ids:
            return False

        return bool(user.groups.filter(id__in=group_ids).exists())

    def get(self, request: HttpRequest) -> HttpResponse:
        """Render the private area landing page.

        :param request: Incoming HTTP request.
        :returns: Rendered page containing top-level folders.
        """
        root_folders = Folder.objects.filter(parent__isnull=True).prefetch_related("allowed_groups")
        visible_folders = [folder for folder in root_folders if self._folder_is_accessible(folder, request.user)]
        document_entries = [
            {"name": folder.name, "url": reverse("private_folder", kwargs={"uuid": folder.uuid})}
            for folder in visible_folders
        ]
        document_entries.append({"name": "Events", "url": reverse("private_events")})
        document_entries.sort(key=lambda entry: entry["name"].lower())
        return self.render(request, {"document_entries": document_entries})


class PrivateFolderView(LoginRequiredMixin, WebView):
    """Folder detail view for private-area file navigation."""

    template_name = "private/folder.html"
    page_title = "Private Area - RevEngAI"
    include_in_llms = False

    @method_decorator(never_cache)
    def dispatch(self, request, *args, **kwargs):
        """Disable cache for user/group-scoped folder visibility."""
        return super().dispatch(request, *args, **kwargs)

    @staticmethod
    def _folder_is_accessible(folder: Folder, user: object) -> bool:
        """Check whether a folder is visible for the given user.

        :param folder: Folder candidate.
        :param user: Requesting user.
        :returns: True when the user may browse this folder.
        """
        if folder.is_public:
            return True

        group_ids = list(folder.allowed_groups.values_list("id", flat=True))
        if not group_ids:
            return False

        return bool(user.groups.filter(id__in=group_ids).exists())

    @staticmethod
    def _visible_folders(folders: Iterable[Folder], user: object) -> list[Folder]:
        """Filter a collection of folders to only visible ones.

        :param folders: Candidate folders.
        :param user: Requesting user.
        :returns: List of visible folders.
        """
        return [folder for folder in folders if PrivateFolderView._folder_is_accessible(folder, user)]

    def _breadcrumbs(self, folder: Folder, user: object) -> list[Folder]:
        """Build a parent-first breadcrumb chain for the current folder.

        :param folder: Current folder.
        :param user: Requesting user.
        :returns: List of visible folders from root to current.
        """
        chain: list[Folder] = []
        current: Folder | None = folder

        while current is not None:
            if self._folder_is_accessible(current, user):
                chain.append(current)
            current = current.parent

        chain.reverse()
        return chain

    def get(self, request: HttpRequest, uuid) -> HttpResponse:
        """Render a private folder with visible subfolders and files.

        :param request: Incoming HTTP request.
        :param uuid: Folder UUID.
        :returns: Rendered folder page.
        :raises PermissionDenied: If the folder is not accessible.
        """
        folder = get_object_or_404(
            Folder.objects.prefetch_related("allowed_groups", "subfolders", "rel_files"), uuid=uuid
        )

        if not self._folder_is_accessible(folder, request.user):
            raise PermissionDenied("You do not have permission to access this folder.")

        subfolders = sorted(
            self._visible_folders(folder.subfolders.all().prefetch_related("allowed_groups"), request.user),
            key=lambda item: item.name.lower(),
        )
        files = [file_obj for file_obj in folder.rel_files.all() if file_obj.is_accessible_by_user(request.user)]

        for file_obj in files:
            file_obj.display_name = file_obj.label or file_obj.file.name.split("/")[-1]
            try:
                file_obj.display_size = filesizeformat(file_obj.file.size)
            except Exception:
                file_obj.display_size = "size unavailable"

        files.sort(key=lambda item: (item.display_name.lower(), item.updated_at), reverse=False)

        return self.render(
            request,
            {
                "folder": folder,
                "breadcrumbs": self._breadcrumbs(folder, request.user),
                "subfolders": subfolders,
                "files": files,
            },
        )


class PrivateEventListView(LoginRequiredMixin, WebView):
    """Virtual list of events for documents navigation."""

    template_name = "private/events.html"
    page_title = "Private Area - RevEngAI"
    include_in_llms = False

    @method_decorator(never_cache)
    def dispatch(self, request, *args, **kwargs):
        """Disable cache for private event documents listing."""
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest) -> HttpResponse:
        """Render all events with a date-prefixed display label.

        :param request: Incoming HTTP request.
        :returns: Rendered events list page.
        """
        events = list(Event.objects.order_by("-start_date"))
        return self.render(request, {"events": events})


class PrivateEventFilesView(LoginRequiredMixin, WebView):
    """Virtual session-grouped file list for one event."""

    template_name = "private/event_files.html"
    page_title = "Private Area - RevEngAI"
    include_in_llms = False

    @method_decorator(never_cache)
    def dispatch(self, request, *args, **kwargs):
        """Disable cache for private event file visibility based on ACLs."""
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, uuid) -> HttpResponse:
        """Render accessible files for an event grouped by session.

        :param request: Incoming HTTP request.
        :param uuid: Event UUID.
        :returns: Rendered event files page.
        """
        event = get_object_or_404(Event.objects.prefetch_related("sessions"), uuid=uuid)
        sessions = list(event.sessions.all())
        files: list[File] = []
        files_by_session_id: dict[int, list[File]] = {session.pk: [] for session in sessions}

        if sessions:
            session_content_type = ContentType.objects.get_for_model(Session)
            files = list(
                File.objects.filter(
                    content_type=session_content_type,
                    object_id__in=[session.pk for session in sessions],
                ).prefetch_related("allowed_groups")
            )

        for file_obj in files:
            if not file_obj.is_accessible_by_user(request.user):
                continue

            file_obj.display_name = file_obj.label or file_obj.file.name.split("/")[-1]
            try:
                file_obj.display_size = filesizeformat(file_obj.file.size)
            except Exception:
                file_obj.display_size = "size unavailable"

            files_by_session_id.setdefault(file_obj.object_id, []).append(file_obj)

        session_file_groups: list[dict[str, object]] = []
        for session in sessions:
            session_files = files_by_session_id.get(session.pk, [])
            session_files.sort(key=lambda item: (item.display_name.lower(), item.updated_at), reverse=False)
            if session_files:
                session_file_groups.append({"session": session, "files": session_files})

        return self.render(request, {"event": event, "session_file_groups": session_file_groups})
