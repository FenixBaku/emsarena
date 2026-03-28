"""
Upload security helpers.

Centralized validation for user-uploaded files:
- extension allow/deny checks
- MIME type checks
- file size limits
- random file name generation
- ZIP/archive bomb protection
"""

from __future__ import annotations

from uuid import uuid4

from .file_extension import (
    BLOCKED_UPLOAD_EXTENSIONS,
    IMAGE_ALLOWED_EXTENSIONS,
    normalized_extension,
    validate_file_extension,
)
from .file_size import DEFAULT_MAX_UPLOAD_SIZE_MB, validate_file_size
from .file_type import (
    BLOCKED_MIME_TYPES,
    DEFAULT_ALLOWED_MIME_PREFIXES,
    DEFAULT_ALLOWED_MIME_TYPES,
    resolve_mime_type,
    validate_mime_type_is_allowed,
    validate_mime_type_is_not_blocked,
    validate_mime_type_present,
)
from .malware_scan import (
    ZIP_BOMB_RATIO_THRESHOLD,
    ZIP_MAX_EXTRACTED_SIZE_BYTES,
    ZIP_MAX_FILE_COUNT,
    ZIP_MAX_NESTING_DEPTH,
    validate_file_signature,
    validate_zip_archive,
)

__all__ = [
    "BLOCKED_MIME_TYPES",
    "BLOCKED_UPLOAD_EXTENSIONS",
    "DEFAULT_ALLOWED_MIME_PREFIXES",
    "DEFAULT_ALLOWED_MIME_TYPES",
    "DEFAULT_MAX_UPLOAD_SIZE_MB",
    "FileUploadValidator",
    "IMAGE_ALLOWED_EXTENSIONS",
    "ZIP_BOMB_RATIO_THRESHOLD",
    "ZIP_MAX_EXTRACTED_SIZE_BYTES",
    "ZIP_MAX_FILE_COUNT",
    "ZIP_MAX_NESTING_DEPTH",
    "randomize_uploaded_filename",
    "resolve_mime_type",
    "validate_file_extension",
    "validate_file_signature",
    "validate_file_size",
    "validate_mime_type_is_allowed",
    "validate_mime_type_is_not_blocked",
    "validate_mime_type_present",
    "validate_uploaded_file",
    "validate_zip_archive",
]


def validate_uploaded_file(
    uploaded_file,
    *,
    allowed_extensions=None,
    max_size_mb=None,
    allowed_mime_types=None,
    allowed_mime_prefixes=DEFAULT_ALLOWED_MIME_PREFIXES,
):
    """
    Validate uploaded file using extension, MIME type, and size checks.
    Raises ValidationError on any violation.
    """
    if uploaded_file is None:
        return

    validate_file_extension(uploaded_file, allowed_extensions=allowed_extensions)
    validate_file_size(uploaded_file, max_size_mb=max_size_mb)

    mime_type = validate_mime_type_present(uploaded_file)
    validate_mime_type_is_not_blocked(mime_type)
    validate_file_signature(uploaded_file)
    validate_mime_type_is_allowed(
        mime_type,
        allowed_mime_types=allowed_mime_types,
        allowed_mime_prefixes=allowed_mime_prefixes,
    )


def randomize_uploaded_filename(uploaded_file):
    """
    Replace original upload file name with a random UUID-based one.
    """
    if uploaded_file is None:
        return uploaded_file

    extension = normalized_extension(getattr(uploaded_file, "name", ""))
    uploaded_file.name = f"{uuid4().hex}{extension}"
    return uploaded_file


class FileUploadValidator:
    """
    Django model-field validator that runs ``validate_uploaded_file`` on newly
    uploaded files.  Committed ``FieldFile`` objects (already stored on disk)
    are skipped so that loading existing records does not trigger validation.

    Usage::

        file = models.FileField(validators=[FileUploadValidator()])
        file = models.FileField(validators=[FileUploadValidator(
            allowed_extensions={".pdf", ".zip"},
            max_size_mb=10,
        )])
    """

    def __init__(self, *, allowed_extensions=None, max_size_mb=None):
        self.allowed_extensions = allowed_extensions
        self.max_size_mb = max_size_mb

    def __call__(self, value):
        # value is None or a FieldFile for committed objects - skip those
        if not value:
            return
        if getattr(value, "_committed", True):
            return
        validate_uploaded_file(
            value,
            allowed_extensions=self.allowed_extensions,
            max_size_mb=self.max_size_mb,
        )

    def __eq__(self, other):
        return (
            isinstance(other, FileUploadValidator)
            and self.allowed_extensions == other.allowed_extensions
            and self.max_size_mb == other.max_size_mb
        )

    def deconstruct(self):
        return (
            "core.upload_security.FileUploadValidator",
            [],
            {
                k: v
                for k, v in (("allowed_extensions", self.allowed_extensions), ("max_size_mb", self.max_size_mb))
                if v is not None
            },
        )
