from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import pgettext

DEFAULT_MAX_UPLOAD_SIZE_MB = 25


def resolve_max_size_mb(max_size_mb=None) -> int:
    if max_size_mb is None:
        max_size_mb = getattr(settings, "FILE_UPLOAD_SECURITY_MAX_SIZE_MB", DEFAULT_MAX_UPLOAD_SIZE_MB)
    return int(max_size_mb)


def validate_file_size(uploaded_file, *, max_size_mb=None):
    if uploaded_file is None:
        return

    resolved_max_size_mb = resolve_max_size_mb(max_size_mb)
    max_size_bytes = resolved_max_size_mb * 1024 * 1024
    if getattr(uploaded_file, "size", 0) > max_size_bytes:
        raise ValidationError(
            pgettext("upload.security.error", "Fayl ölçüsü limiti keçildi (maksimum {max_size_mb} MB).").format(
                max_size_mb=resolved_max_size_mb
            )
        )
