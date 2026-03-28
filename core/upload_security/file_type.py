from __future__ import annotations

import mimetypes

from django.core.exceptions import ValidationError
from django.utils.translation import pgettext

BLOCKED_MIME_TYPES = {
    "application/x-msdownload",
    "application/x-dosexec",
    "application/x-executable",
    "application/x-httpd-php",
    "text/x-php",
}

DEFAULT_ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/zip",
    "application/x-zip-compressed",
    "application/vnd.rar",
    "application/x-rar-compressed",
    "application/x-7z-compressed",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "application/json",
    "application/xml",
    "text/plain",
    "text/csv",
}

DEFAULT_ALLOWED_MIME_PREFIXES = ("image/", "video/", "audio/", "text/")


def resolve_mime_type(uploaded_file) -> str:
    content_type = (getattr(uploaded_file, "content_type", "") or "").strip().lower()
    if content_type:
        return content_type

    guessed_type = mimetypes.guess_type(getattr(uploaded_file, "name", "") or "")[0]
    return (guessed_type or "").lower()


def validate_mime_type_present(uploaded_file) -> str:
    if uploaded_file is None:
        return ""

    mime_type = resolve_mime_type(uploaded_file)
    if not mime_type:
        raise ValidationError(pgettext("upload.security.error", "Faylın MIME tipi müəyyən edilə bilmədi."))
    return mime_type


def validate_mime_type_is_not_blocked(mime_type: str):
    if mime_type in BLOCKED_MIME_TYPES:
        raise ValidationError(pgettext("upload.security.error", "Bu MIME tipi təhlükəsizlik səbəbi ilə bloklanıb."))


def validate_mime_type_is_allowed(
    mime_type: str,
    *,
    allowed_mime_types=None,
    allowed_mime_prefixes=DEFAULT_ALLOWED_MIME_PREFIXES,
):
    allowed_mime_set = set(allowed_mime_types or DEFAULT_ALLOWED_MIME_TYPES)
    has_allowed_prefix = any(mime_type.startswith(prefix) for prefix in (allowed_mime_prefixes or ()))

    if mime_type not in allowed_mime_set and not has_allowed_prefix:
        raise ValidationError(pgettext("upload.security.error", "Bu MIME tipi dəstəklənmir."))
