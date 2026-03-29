"""
Dashboard views package.

Splits the formerly monolithic dashboard.py into domain-specific modules
while preserving the original public API.
"""

from ._dashboards import (
    dashboard,
    grading_queue,
    student_dashboard,
    teacher_dashboard,
)
from ._student_result_detail import my_result_detail
from ._student_views import (
    assigned_courses,
    assigned_exams,
    my_results,
    pending_answers,
)
from ._teacher_results import (
    review_result_detail,
    review_results,
)
from ._teacher_review_detail import pending_review_detail
from ._teacher_review_list import pending_review

__all__ = [
    # dashboards
    "dashboard",
    "teacher_dashboard",
    "student_dashboard",
    "grading_queue",
    # student views
    "assigned_exams",
    "assigned_courses",
    "my_results",
    "pending_answers",
    "my_result_detail",
    # teacher review
    "pending_review",
    "pending_review_detail",
    # teacher results
    "review_results",
    "review_result_detail",
]
