from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings

from core.upload_security import FileUploadValidator
from core.upload_security.file_extension import validate_file_extension
from core.upload_security.file_size import validate_file_size
from core.upload_security.file_type import (
    resolve_mime_type,
    validate_mime_type_is_allowed,
    validate_mime_type_is_not_blocked,
    validate_mime_type_present,
)
from core.upload_security.malware_scan import validate_file_signature


class FileExtensionValidatorModuleTest(SimpleTestCase):
    def test_rejects_hidden_blocked_extension(self):
        uploaded_file = SimpleUploadedFile("shell.php.jpg", b"\xff\xd8\xff\xe0", content_type="image/jpeg")

        with self.assertRaises(ValidationError):
            validate_file_extension(uploaded_file)

    def test_normalizes_allowed_extensions_before_comparison(self):
        uploaded_file = SimpleUploadedFile("report.PDF", b"%PDF-1.4", content_type="application/pdf")

        validate_file_extension(uploaded_file, allowed_extensions={"pdf"})


class FileSizeValidatorModuleTest(SimpleTestCase):
    @override_settings(FILE_UPLOAD_SECURITY_MAX_SIZE_MB=1)
    def test_uses_configured_default_limit(self):
        uploaded_file = SimpleUploadedFile("big.pdf", b"X" * (1024 * 1024 + 1), content_type="application/pdf")

        with self.assertRaises(ValidationError):
            validate_file_size(uploaded_file)

    def test_accepts_file_at_explicit_boundary(self):
        uploaded_file = SimpleUploadedFile("exact.pdf", b"X" * (1024 * 1024), content_type="application/pdf")

        validate_file_size(uploaded_file, max_size_mb=1)


class FileTypeValidatorModuleTest(SimpleTestCase):
    def test_resolves_mime_type_from_filename_when_content_type_missing(self):
        uploaded_file = SimpleUploadedFile("report.pdf", b"%PDF-1.4", content_type="")

        self.assertEqual(resolve_mime_type(uploaded_file), "application/pdf")

    def test_rejects_blocked_mime_type(self):
        with self.assertRaises(ValidationError):
            validate_mime_type_is_not_blocked("application/x-msdownload")

    def test_rejects_unsupported_mime_type(self):
        with self.assertRaises(ValidationError):
            validate_mime_type_is_allowed("application/octet-stream")

    def test_empty_allowed_mime_set_preserves_default_allow_list_behavior(self):
        validate_mime_type_is_allowed(
            "application/pdf",
            allowed_mime_types=set(),
            allowed_mime_prefixes=("image/",),
        )

    def test_missing_mime_type_is_rejected(self):
        uploaded_file = SimpleUploadedFile("file", b"plain content", content_type="")

        with self.assertRaises(ValidationError):
            validate_mime_type_present(uploaded_file)


class MalwareScanValidatorModuleTest(SimpleTestCase):
    def test_rejects_pe_signature_in_isolation(self):
        uploaded_file = SimpleUploadedFile(
            "document.pdf", b"MZ\x90\x00\x03\x00\x00\x00", content_type="application/pdf"
        )

        with self.assertRaises(ValidationError):
            validate_file_signature(uploaded_file)

    def test_signature_scan_preserves_file_position(self):
        uploaded_file = SimpleUploadedFile("document.pdf", b"%PDF-1.4\npayload", content_type="application/pdf")
        uploaded_file.seek(5)

        validate_file_signature(uploaded_file)

        self.assertEqual(uploaded_file.tell(), 5)


class FileUploadValidatorCompatibilityTest(SimpleTestCase):
    def test_deconstruct_path_remains_stable_for_migrations(self):
        path, args, kwargs = FileUploadValidator(allowed_extensions={".pdf"}, max_size_mb=10).deconstruct()

        self.assertEqual(path, "core.upload_security.FileUploadValidator")
        self.assertEqual(args, [])
        self.assertEqual(kwargs, {"allowed_extensions": {".pdf"}, "max_size_mb": 10})
