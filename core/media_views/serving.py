"""
Protected media delivery orchestration.
"""

from __future__ import annotations

import os

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404, HttpResponse
from django.views.decorators.http import require_GET

from .permissions import _check_private_media_access, _is_private
from .signing import build_internal_media_redirect, guess_media_content_type, resolve_media_abspath


def _apply_media_response_headers(response, *, path: str, is_private: bool):
    response["Content-Type"] = guess_media_content_type(path)
    response["X-Content-Type-Options"] = "nosniff"
    if is_private:
        response["Cache-Control"] = "private, no-store"
    else:
        response["Cache-Control"] = "public, max-age=3600"
    return response


def _build_accel_redirect_response(*, path: str, accel_url: str, is_private: bool):
    response = HttpResponse()
    response["X-Accel-Redirect"] = build_internal_media_redirect(path, accel_url=accel_url)
    response["Content-Type"] = guess_media_content_type(path)
    response["X-Content-Type-Options"] = "nosniff"
    if is_private:
        response["Cache-Control"] = "private, no-store"
    return response


def _build_file_response(*, abs_path: str, path: str, is_private: bool):
    if not os.path.isfile(abs_path):
        raise Http404("Media file not found.")

    response = FileResponse(open(abs_path, "rb"), content_type=guess_media_content_type(abs_path))
    return _apply_media_response_headers(response, path=path, is_private=is_private)


@require_GET
def protected_media(request, path: str):
    """
    Serve a media file, requiring authentication and ownership/tenant checks
    for private paths.

    Supports X-Accel-Redirect for nginx: set ``MEDIA_ACCEL_REDIRECT_URL``
    in settings to the internal location prefix (e.g. ``/internal_media``).
    """
    abs_path = resolve_media_abspath(path)
    is_private = _is_private(path)

    if is_private:
        if not request.user.is_authenticated:
            from django.contrib.auth.views import redirect_to_login

            return redirect_to_login(request.get_full_path())
        if not _check_private_media_access(request, path):
            raise PermissionDenied

    accel_url = (getattr(settings, "MEDIA_ACCEL_REDIRECT_URL", None) or "").rstrip("/")
    if accel_url:
        return _build_accel_redirect_response(path=path, accel_url=accel_url, is_private=is_private)

    return _build_file_response(abs_path=abs_path, path=path, is_private=is_private)
