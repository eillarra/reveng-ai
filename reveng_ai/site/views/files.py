"""View for proxying private and public file downloads from S3."""

import logging
import os

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponse
from django.utils.cache import add_never_cache_headers, patch_cache_control
from django.views.generic import View
from requests.exceptions import HTTPError

from reveng_ai.models.rel.files import File
from reveng_ai.services.s3 import get_s3_response


logger = logging.getLogger(__name__)


def _serve_local_fallback(file: File) -> HttpResponse:
    """Serve a file directly from the local filesystem (development fallback).

    :param file: The File instance to serve.
    :returns: HttpResponse with file bytes.
    :raises Http404: If the local file does not exist.
    """
    local_path = os.path.join(settings.MEDIA_ROOT, str(file.file))

    if not os.path.exists(local_path):
        raise Http404(f"Local file not found: {local_path}")

    with open(local_path, "rb") as fh:
        content = fh.read()

    response = HttpResponse(content, content_type="application/octet-stream")
    response["Content-Disposition"] = f'inline; filename="{os.path.basename(local_path)}"'
    response["Content-Length"] = len(content)
    return response


class MediaFileView(View):
    """Proxy view that streams files from S3, enforcing per-file access control.

    The URL pattern must be ``/files/<path:file>`` so that the path after
    ``/files/`` matches the ``File.file`` field value stored in the database.
    """

    def _get_file_object(self) -> File | None:
        """Resolve the ``File`` model instance from the request path.

        :returns: File instance, or ``None`` if not found.
        """
        if not hasattr(self, "_file_object"):
            file_path = self.request.path.replace("/files/", "", 1)
            try:
                self._file_object: File | None = File.objects.get(file=file_path)
            except File.DoesNotExist:
                self._file_object = None
        return self._file_object

    def dispatch(self, request, *args, **kwargs):
        """Check existence and access before dispatching.

        :raises Http404: If no ``File`` record matches the path.
        :raises PermissionDenied: If the user may not access this file.
        """
        file_obj = self._get_file_object()

        if file_obj is None:
            raise Http404("File not found.")

        if not file_obj.is_accessible_by_user(request.user):
            raise PermissionDenied("You do not have permission to access this file.")

        return super().dispatch(request, *args, **kwargs)

    def get(self, request, *args, **kwargs):
        """Stream the file to the client.

        Attempts to fetch from S3; falls back to local storage on failure.

        :returns: Streaming HttpResponse with correct content headers.
        """
        file = self._get_file_object()

        try:
            res = get_s3_response(file.file.name)
            response = HttpResponse(
                res.raw,
                headers={
                    "Content-Disposition": f'inline; filename="{os.path.basename(file.file.name)}"',
                    "Content-Length": res.headers.get("Content-Length", ""),
                    "Content-Type": res.headers.get("Content-Type", "application/octet-stream"),
                },
            )
        except (HTTPError, Exception) as exc:
            logger.warning("S3 fetch failed for %s, trying local fallback: %s", file.file.name, exc)
            response = _serve_local_fallback(file)

        if file.is_public:
            patch_cache_control(response, public=True, max_age=31536000)
        else:
            add_never_cache_headers(response)

        return response
