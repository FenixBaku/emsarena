"""
Dashboard helper functions for data collection.

This package splits the formerly monolithic _dashboard_helpers.py into
domain-specific modules while preserving the original public API.
"""

from ._common import (
    _normalize_pending_review_status,
    _normalize_pending_review_type,
    _resolve_teacher_identity_window,
    _resolve_teacher_review_action,
    _standard_item_type_meta,
)
from ._student_collectors import _collect_assigned_tasks
from ._student_pending import _collect_pending_answer_items
from ._student_results import _collect_my_results
from ._teacher_evaluated import _collect_evaluated_review_items
from ._teacher_pending import _collect_pending_review_items

__all__ = [
    # common utilities
    "_standard_item_type_meta",
    "_resolve_teacher_identity_window",
    "_resolve_teacher_review_action",
    "_normalize_pending_review_type",
    "_normalize_pending_review_status",
    # student collectors
    "_collect_assigned_tasks",
    "_collect_my_results",
    "_collect_pending_answer_items",
    # teacher collectors
    "_collect_pending_review_items",
    "_collect_evaluated_review_items",
]
