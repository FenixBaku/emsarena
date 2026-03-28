from __future__ import annotations

from pathlib import PurePosixPath

from django.core.exceptions import ValidationError
from django.utils.translation import pgettext

BLOCKED_UPLOAD_EXTENSIONS = {
    ".exe",
    ".php",
    ".php3",
    ".php4",
    ".php5",
    ".phtml",
    ".phar",
    ".com",
    ".bat",
    ".cmd",
    ".msi",
    ".dll",
    ".scr",
    ".html",
    ".htm",
    ".svg",
    ".js",
    ".vbs",
    ".wsf",
    ".ps1",
    ".sh",
}

IMAGE_ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".jfif", ".png", ".gif", ".webp"}


def normalized_extension(file_name: str) -> str:
    return PurePosixPath((file_name or "").lower()).suffix


def has_dangerous_stem_extension(file_name: str) -> bool:
    """Return True if any non-final suffix in the filename is a blocked extension."""
    suffixes = PurePosixPath((file_name or "").lower()).suffixes
    if len(suffixes) <= 1:
        return False

    for extension in suffixes[:-1]:
        if extension in BLOCKED_UPLOAD_EXTENSIONS:
            return True
    return False


def normalize_allowed_extensions(allowed_extensions):
    if not allowed_extensions:
        return None
    return {f".{extension.lstrip('.').lower()}" for extension in allowed_extensions}


def validate_file_extension(uploaded_file, *, allowed_extensions=None):
    if uploaded_file is None:
        return

    extension = normalized_extension(getattr(uploaded_file, "name", ""))
    if not extension:
        raise ValidationError(pgettext("upload.security.error", "Fayl uzantısı müəyyən edilə bilmədi."))

    if extension in BLOCKED_UPLOAD_EXTENSIONS:
        raise ValidationError(pgettext("upload.security.error", "Bu fayl tipi təhlükəsizlik səbəbi ilə bloklanıb."))

    if has_dangerous_stem_extension(getattr(uploaded_file, "name", "")):
        raise ValidationError(pgettext("upload.security.error", "Bu fayl tipi təhlükəsizlik səbəbi ilə bloklanıb."))

    normalized_allowed_extensions = normalize_allowed_extensions(allowed_extensions)
    if normalized_allowed_extensions and extension not in normalized_allowed_extensions:
        raise ValidationError(pgettext("upload.security.error", "Bu fayl uzantısı dəstəklənmir."))
