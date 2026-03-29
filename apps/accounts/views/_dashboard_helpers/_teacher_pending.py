"""
Teacher-facing pending-review collector.
"""

from django.db.models import Q
from django.urls import reverse
from django.utils import timezone

from apps.assignments.models import Submission
from apps.courses.models import Course, CourseMembership
from apps.exams.models import Exam, ExamAttempt
from apps.labs.models import LabSubmission
from apps.projects.models import ProjectSubmission

from ._common import (
    _normalize_pending_review_status,
    _normalize_pending_review_type,
    _resolve_teacher_identity_window,
    _resolve_teacher_review_action,
    _standard_item_type_meta,
)
from apps.accounts.views._helpers import (
    REVIEW_EDIT_WINDOW,
    _append_query_params,
    _is_review_window_open,
    _pending_review_type_label,
    _tenant_scoped_courses,
    _tenant_scoped_exams,
)


def _collect_pending_review_items(request, search=None, filter_type=None, filter_status=None):
    search_query = (search if search is not None else request.GET.get("search", "")).strip()
    normalized_type = _normalize_pending_review_type(
        filter_type if filter_type is not None else request.GET.get("type", "all")
    )
    normalized_status = _normalize_pending_review_status(
        filter_status if filter_status is not None else request.GET.get("status", "all")
    )
    profile_return_url = _append_query_params(
        reverse("accounts:profile"),
        section="pending-review",
        search=search_query,
        type=normalized_type,
        status=normalized_status,
    )

    teacher_courses = _tenant_scoped_courses(request, Course.objects.filter(owner=request.user))
    teacher_exams = _tenant_scoped_exams(request, Exam.objects.filter(author=request.user))
    current_time = timezone.now()
    review_cutoff = current_time - REVIEW_EDIT_WINDOW

    student_memberships = []
    if teacher_courses.exists():
        student_memberships = CourseMembership.objects.filter(
            course__in=teacher_courses,
            role="student",
        ).values("course_id", "user_id", "group_name")

    group_map = {
        (membership["course_id"], membership["user_id"]): membership["group_name"] or ""
        for membership in student_memberships
    }
    items = []

    if normalized_type in {"all", "exams"}:
        attempts = (
            ExamAttempt.objects.filter(
                exam__in=teacher_exams,
                status__in=["submitted", "expired"],
            )
            .filter(Q(checked_by_teacher=False) | Q(checked_by_teacher=True, teacher_checked_at__gte=review_cutoff))
            .exclude(exam__exam_type="test")
            .select_related("exam", "user", "exam__course")
        )
        if search_query:
            attempts = attempts.filter(
                Q(exam__title__icontains=search_query) | Q(exam__course__title__icontains=search_query)
            )
        for attempt in attempts:
            course = attempt.exam.course
            is_recheck = bool(
                attempt.checked_by_teacher and _is_review_window_open(attempt.teacher_checked_at, now=current_time)
            )
            is_identity_hidden, identity_window_seconds_left = _resolve_teacher_identity_window(
                submitted_at=attempt.finished_at or attempt.started_at,
                reviewed_at=attempt.teacher_checked_at,
                is_reviewed=is_recheck,
                now=current_time,
            )
            student_display = (
                "Anonim t\u0259l\u0259b\u0259" if is_identity_hidden else (attempt.user.get_full_name() or attempt.user.username)
            )
            items.append(
                {
                    "type": "exam",
                    "icon": _standard_item_type_meta("exam")[1],
                    "student": attempt.user,
                    "student_display": student_display,
                    "title": attempt.exam.title,
                    "course_title": course.title if course else "-",
                    "group_name": group_map.get((course.id, attempt.user_id), "") if course else "",
                    "status": attempt.status,
                    "date": attempt.teacher_checked_at or attempt.started_at,
                    "type_label": _pending_review_type_label("exam"),
                    "is_recheck": is_recheck,
                    "review_window_seconds_left": identity_window_seconds_left if is_identity_hidden else 0,
                    "can_view_student_identity": not is_identity_hidden,
                    "countdown_mode": "recheck" if is_recheck else ("identity" if is_identity_hidden else ""),
                    "action_url": _append_query_params(
                        reverse(
                            "exams:teacher_check_attempt",
                            kwargs={"slug": attempt.exam.slug, "attempt_id": attempt.id},
                        ),
                        from_section="pending-review",
                        return_to=profile_return_url,
                    ),
                    "action_label": _resolve_teacher_review_action(
                        is_graded=bool(attempt.checked_by_teacher),
                        in_recheck_window=is_recheck,
                    ),
                }
            )

    if normalized_type in {"all", "assignments"}:
        submissions = (
            Submission.objects.filter(
                assignment__course__in=teacher_courses,
            )
            .filter(Q(status="submitted") | Q(status="graded", graded_at__gte=review_cutoff))
            .select_related("assignment", "user", "assignment__course")
        )
        if search_query:
            submissions = submissions.filter(
                Q(assignment__title__icontains=search_query) | Q(assignment__course__title__icontains=search_query)
            )
        for submission in submissions:
            course = submission.assignment.course
            is_recheck = submission.status == "graded" and _is_review_window_open(
                submission.graded_at, now=current_time
            )
            is_identity_hidden, identity_window_seconds_left = _resolve_teacher_identity_window(
                submitted_at=submission.submitted_at,
                reviewed_at=submission.graded_at,
                is_reviewed=is_recheck,
                now=current_time,
            )
            items.append(
                {
                    "type": "assignment",
                    "icon": _standard_item_type_meta("assignments")[1],
                    "student": submission.user,
                    "student_display": (
                        "Anonim t\u0259l\u0259b\u0259"
                        if is_identity_hidden
                        else (submission.user.get_full_name() or submission.user.username)
                    ),
                    "title": submission.assignment.title,
                    "course_title": course.title,
                    "group_name": group_map.get((course.id, submission.user_id), ""),
                    "status": submission.status,
                    "date": submission.graded_at or submission.submitted_at,
                    "type_label": _pending_review_type_label("assignment"),
                    "is_recheck": is_recheck,
                    "review_window_seconds_left": identity_window_seconds_left if is_identity_hidden else 0,
                    "can_view_student_identity": not is_identity_hidden,
                    "countdown_mode": "recheck" if is_recheck else ("identity" if is_identity_hidden else ""),
                    "action_url": _append_query_params(
                        reverse(
                            "accounts:pending_review_detail",
                            kwargs={"item_type": "assignment", "item_id": submission.id},
                        ),
                        return_to=profile_return_url,
                    ),
                    "action_label": _resolve_teacher_review_action(
                        is_graded=submission.status == "graded",
                        in_recheck_window=is_recheck,
                    ),
                }
            )

    if normalized_type in {"all", "projects"}:
        project_submissions = (
            ProjectSubmission.objects.filter(
                project__course__in=teacher_courses,
            )
            .filter(Q(status="pending") | Q(status="graded", graded_at__gte=review_cutoff))
            .select_related("project", "project__course", "student")
        )
        if search_query:
            project_submissions = project_submissions.filter(
                Q(project__title__icontains=search_query) | Q(project__course__title__icontains=search_query)
            )
        for submission in project_submissions:
            course = submission.project.course
            is_recheck = submission.status == "graded" and _is_review_window_open(
                submission.graded_at, now=current_time
            )
            is_identity_hidden, identity_window_seconds_left = _resolve_teacher_identity_window(
                submitted_at=submission.submitted_at,
                reviewed_at=submission.graded_at,
                is_reviewed=is_recheck,
                now=current_time,
            )
            items.append(
                {
                    "type": "project",
                    "icon": _standard_item_type_meta("projects")[1],
                    "student": submission.student,
                    "student_display": (
                        "Anonim t\u0259l\u0259b\u0259"
                        if is_identity_hidden
                        else (submission.student.get_full_name() or submission.student.username)
                    ),
                    "title": submission.project.title,
                    "course_title": course.title,
                    "group_name": group_map.get((course.id, submission.student_id), ""),
                    "status": submission.status,
                    "date": submission.graded_at or submission.submitted_at,
                    "type_label": _pending_review_type_label("project"),
                    "is_recheck": is_recheck,
                    "review_window_seconds_left": identity_window_seconds_left if is_identity_hidden else 0,
                    "can_view_student_identity": not is_identity_hidden,
                    "countdown_mode": "recheck" if is_recheck else ("identity" if is_identity_hidden else ""),
                    "action_url": _append_query_params(
                        reverse(
                            "accounts:pending_review_detail",
                            kwargs={"item_type": "project", "item_id": submission.id},
                        ),
                        return_to=profile_return_url,
                    ),
                    "action_label": _resolve_teacher_review_action(
                        is_graded=submission.status == "graded",
                        in_recheck_window=is_recheck,
                    ),
                }
            )

    if normalized_type in {"all", "labs"}:
        lab_submissions = (
            LabSubmission.objects.filter(
                assignment__lab__course__in=teacher_courses,
            )
            .filter(Q(status__in=["submitted", "late"]) | Q(status="graded", graded_at__gte=review_cutoff))
            .select_related("assignment", "assignment__lab", "assignment__lab__course", "assignment__student")
        )
        if search_query:
            lab_submissions = lab_submissions.filter(
                Q(assignment__lab__title__icontains=search_query)
                | Q(assignment__lab__course__title__icontains=search_query)
            )
        for submission in lab_submissions:
            student = submission.assignment.student
            course = submission.assignment.lab.course
            is_recheck = submission.status == "graded" and _is_review_window_open(
                submission.graded_at, now=current_time
            )
            is_identity_hidden, identity_window_seconds_left = _resolve_teacher_identity_window(
                submitted_at=submission.submitted_at,
                reviewed_at=submission.graded_at,
                is_reviewed=is_recheck,
                now=current_time,
            )
            items.append(
                {
                    "type": "lab",
                    "icon": _standard_item_type_meta("lab")[1],
                    "student": student,
                    "student_display": (
                        "Anonim t\u0259l\u0259b\u0259" if is_identity_hidden else (student.get_full_name() or student.username)
                    ),
                    "title": submission.assignment.lab.title,
                    "course_title": course.title,
                    "group_name": group_map.get((course.id, student.id), ""),
                    "status": submission.status,
                    "date": submission.graded_at or submission.submitted_at,
                    "type_label": _pending_review_type_label("lab"),
                    "is_recheck": is_recheck,
                    "review_window_seconds_left": identity_window_seconds_left if is_identity_hidden else 0,
                    "can_view_student_identity": not is_identity_hidden,
                    "countdown_mode": "recheck" if is_recheck else ("identity" if is_identity_hidden else ""),
                    "action_url": _append_query_params(
                        reverse(
                            "accounts:pending_review_detail",
                            kwargs={"item_type": "lab", "item_id": submission.id},
                        ),
                        return_to=profile_return_url,
                    ),
                    "action_label": _resolve_teacher_review_action(
                        is_graded=submission.status == "graded",
                        in_recheck_window=is_recheck,
                    ),
                }
            )

    if normalized_status != "all":
        items = [item for item in items if item["status"] == normalized_status]

    items.sort(key=lambda item: (item["date"] is not None, item["date"] or timezone.now()), reverse=True)
    return items, search_query, normalized_type, normalized_status
