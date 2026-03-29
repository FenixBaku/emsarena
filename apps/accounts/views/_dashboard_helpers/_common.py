"""
Shared utilities for dashboard helper modules.
"""

from apps.accounts.views._helpers import (
    PENDING_REVIEW_STATUS_CHOICES,
    PENDING_REVIEW_TYPE_CHOICES,
    REVIEW_EDIT_WINDOW,
    _is_review_window_open,
    _pending_review_type_label,
)

from django.utils import timezone


def _standard_item_type_meta(raw_type):
    normalized = (raw_type or "").lower()
    mapping = {
        "courses": ("Kurs", "fas fa-graduation-cap"),
        "assignments": ("S\u0259rb\u0259st i\u015f", "fas fa-file-signature"),
        "independent": ("Kurs i\u015fi", "fas fa-diagram-project"),
        "projects": ("Kurs i\u015fi", "fas fa-diagram-project"),
        "labs": ("Lab i\u015fi", "fas fa-flask"),
        "lab": ("Lab i\u015fi", "fas fa-flask"),
        "exams": ("\u0130mtahan", "fas fa-file-alt"),
        "exam": ("\u0130mtahan", "fas fa-file-alt"),
    }
    return mapping.get(normalized, ("Tap\u015f\u0131r\u0131q", "fas fa-file"))


def _resolve_teacher_identity_window(*, submitted_at=None, reviewed_at=None, is_reviewed=False, now=None):
    current_time = now or timezone.now()

    # Identity is always hidden while the submission has not been reviewed yet.
    # `reviewed_at` is only populated once grading has actually been completed,
    # so it reliably indicates whether the teacher has reviewed the submission.
    if not reviewed_at:
        return True, 0

    # Once reviewed, hide identity until the re-check window closes.
    reveal_at = reviewed_at + REVIEW_EDIT_WINDOW
    if current_time >= reveal_at:
        return False, 0

    return True, max(0, int((reveal_at - current_time).total_seconds()))


def _resolve_teacher_review_action(*, is_graded=False, in_recheck_window=False):
    if in_recheck_window:
        return "Yenid\u0259n yoxla"
    if is_graded:
        return "Bax"
    return "Yoxla"


def _normalize_pending_review_type(value):
    normalized = (value or "all").lower()
    if normalized in PENDING_REVIEW_TYPE_CHOICES:
        return normalized
    return "all"


def _normalize_pending_review_status(value):
    normalized = (value or "all").lower()
    if normalized in PENDING_REVIEW_STATUS_CHOICES:
        return normalized
    return "all"
