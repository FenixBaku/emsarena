"""
Security-sensitive media path and internal redirect helpers.
"""

from __future__ import annotations

import mimetypes
import posixpath

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.http import Http404
from django.utils._os import safe_join


def resolve_media_abspath(path: str) -> str:
    """
    Resolve ``path`` under ``MEDIA_ROOT`` and reject traversal attempts.
    """
    try:
        return safe_join(str(settings.MEDIA_ROOT), path)
    except SuspiciousFileOperation as exc:
        raise Http404("Invalid media path.") from exc


def guess_media_content_type(path: str) -> str:
    return mimetypes.guess_type(path)[0] or "application/octet-stream"


def normalize_internal_media_path(path: str) -> str:
    return posixpath.normpath(path).lstrip("/")


def build_internal_media_redirect(path: str, *, accel_url: str) -> str:
    return f"{accel_url.rstrip('/')}/{normalize_internal_media_path(path)}"
