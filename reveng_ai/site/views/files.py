"""View for proxying private and public file downloads from S3."""

import logging
import os
from typing import Any
from uuid import UUID

from django.conf import settings
from django.core import signing
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseBase, StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils.cache import add_never_cache_headers, patch_cache_control
from django.views.generic import View

from reveng_ai.models import Registration
from reveng_ai.models.event_registrations import REGISTRATION_FILE_ACCESS_SALT
from reveng_ai.models.rel.files import File
from reveng_ai.services.s3 import get_s3_response


logger = logging.getLogger(__name__)


PUBLIC_FILE_MAX_AGE_SECONDS = 3600


class MediaFileView(View):
    """Proxy view that streams files from S3, enforcing per-file access control.

    The URL pattern must be ``/files/<path:file>`` so that the path after
    ``/files/`` matches the ``File.file`` field value stored in the database.
    """

    def _get_file_object(self) -> File:
        """Resolve the ``File`` model instance from the request path.

        :returns: The matching File instance.
        :raises Http404: If no ``File`` record matches the path.
        """
        if not hasattr(self, "_file_object"):
            file_path = self.request.path.replace("/files/", "", 1)
            try:
                self._file_object: File = File.objects.get(file=file_path)
            except File.DoesNotExist as exc:
                raise Http404("File not found.") from exc
        return self._file_object

    def dispatch(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        """Check existence and access before dispatching.

        :raises Http404: If no ``File`` record matches the path.
        :raises PermissionDenied: If the user may not access this file.
        """
        file_obj = self._get_file_object()

        if not file_obj.is_accessible_by_user(request.user):
            raise PermissionDenied("You do not have permission to access this file.")

        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponseBase:
        """Stream the file to the client.

        Attempts to fetch from S3; falls back to local storage on failure.

        :returns: Streaming HttpResponse with correct content headers.
        """
        file_obj = self._get_file_object()
        return _build_file_response(file_obj)


class RegistrationMediaFileView(View):
    """Proxy view for registration-token based file access.

    Allows event participants without Django accounts to access session files
    using a short-lived signed token.
    """

    def _get_registration_from_token(self, file_obj: File, token: str) -> Registration:
        """Resolve and validate registration token for the given file.

        :param file_obj: File being requested.
        :param token: Signed token from query string.
        :returns: Matching Registration instance.
        :raises PermissionDenied: If token is invalid or does not match.
        """
        try:
            payload = signing.loads(token, salt=REGISTRATION_FILE_ACCESS_SALT, max_age=7 * 24 * 3600)
        except signing.BadSignature as exc:
            raise PermissionDenied("Invalid file access token.") from exc

        if payload.get("file") != str(file_obj.uuid):
            raise PermissionDenied("Token does not match requested file.")

        registration = get_object_or_404(Registration, uuid=payload.get("registration"))
        if not file_obj.is_accessible_by_registration(registration):
            raise PermissionDenied("You do not have permission to access this file.")

        return registration

    def get(self, request: HttpRequest, uuid: UUID, *args: Any, **kwargs: Any) -> HttpResponseBase:
        """Stream a file when a valid participant token is provided."""
        file_obj = get_object_or_404(File, uuid=uuid)

        if file_obj.content_object is None:
            raise Http404("File not found.")

        if not file_obj.is_public:
            token = request.GET.get("t", "")
            self._get_registration_from_token(file_obj, token)

        return _build_file_response(file_obj)


def _serve_local_fallback(file_obj: File) -> HttpResponse:
    """Serve a file directly from the local filesystem (development fallback).

    :param file_obj: The File instance to serve.
    :returns: HttpResponse with file bytes.
    :raises Http404: If the local file does not exist.
    """
    local_root = os.path.realpath(settings.MEDIA_ROOT)
    local_path = os.path.realpath(os.path.join(local_root, str(file_obj.file)))

    if os.path.commonpath([local_path, local_root]) != local_root or not os.path.exists(local_path):
        raise Http404(f"Local file not found: {file_obj.file}")

    with open(local_path, "rb") as fh:
        content = fh.read()

    response = HttpResponse(content, content_type="application/octet-stream")
    response["Content-Disposition"] = f'inline; filename="{os.path.basename(local_path)}"'
    response["Content-Length"] = len(content)
    return response


def _build_file_response(file_obj: File) -> HttpResponseBase:
    """Build a response for a file from S3, with local fallback.

    The S3 body is streamed so large downloads are not buffered in memory.
    The local fallback has to read the file to serve it.

    :param file_obj: File object to serve.
    :returns: HTTP response containing file bytes.
    """
    try:
        res = get_s3_response(file_obj.file.name)
        headers = {
            "Content-Disposition": f'inline; filename="{os.path.basename(file_obj.file.name)}"',
            "Content-Type": res.headers.get("Content-Type", "application/octet-stream"),
        }
        content_length = res.headers.get("Content-Length")
        if content_length and not res.headers.get("Content-Encoding"):
            # urllib3 decodes gzip bodies transparently; forwarding the stored length would truncate them.
            headers["Content-Length"] = content_length
        response: HttpResponseBase = StreamingHttpResponse(res.raw, headers=headers)
    except Exception as exc:
        logger.warning("S3 fetch failed for %s, trying local fallback: %s", file_obj.file.name, exc)
        response = _serve_local_fallback(file_obj)

    if file_obj.is_public:
        # Short max-age and private-only: a public→private flip takes effect within
        # the hour and no shared cache (including Django's page cache) keeps a copy.
        patch_cache_control(response, private=True, max_age=PUBLIC_FILE_MAX_AGE_SECONDS)
    else:
        add_never_cache_headers(response)

    return response
