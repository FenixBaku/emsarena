"""
Teacher-facing evaluated-review collector.
"""

from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import pgettext_lazy

from apps.assignments.models import Submission
from apps.courses.models import Course, CourseMembership
from apps.exams.models import Exam, ExamAttempt
from apps.labs.models import LabSubmission
from apps.projects.models import ProjectSubmission

from ._common import _normalize_pending_review_type
from apps.accounts.views._helpers import (
    REVIEW_EDIT_WINDOW,
    _append_query_params,
    _tenant_scoped_courses,
    _tenant_scoped_exams,
)


def _collect_evaluated_review_items(request, search=None, filter_type=None, filter_group=None):
    search_query = (search if search is not None else request.GET.get("evaluated_search", "")).strip()
    normalized_type = _normalize_pending_review_type(
        filter_type if filter_type is not None else request.GET.get("evaluated_type", "all")
    )
    selected_group = (filter_group if filter_group is not None else request.GET.get("evaluated_group", "")).strip()

    teacher_courses = _tenant_scoped_courses(request, Course.objects.filter(owner=request.user))
    teacher_exams = _tenant_scoped_exams(request, Exam.objects.filter(author=request.user))
    review_cutoff = timezone.now() - REVIEW_EDIT_WINDOW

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
    available_groups = sorted(
        {
            membership["group_name"].strip()
            for membership in student_memberships
            if (membership.get("group_name") or "").strip()
        },
        key=str.lower,
    )
    if selected_group and selected_group not in available_groups:
        selected_group = ""

    profile_return_url = _append_query_params(
        reverse("accounts:profile"),
        section="review-results",
        evaluated_search=search_query,
        evaluated_type=normalized_type,
        evaluated_group=selected_group,
    )

    items = []

    if normalized_type in {"all", "exams"}:
        attempts = (
            ExamAttempt.objects.filter(
                exam__in=teacher_exams,
                status__in=["submitted", "expired"],
            )
            .filter(
                Q(exam__exam_type="test")
                | Q(checked_by_teacher=True, teacher_checked_at__isnull=True)
                | Q(checked_by_teacher=True, teacher_checked_at__lte=review_cutoff)
            )
            .select_related("exam", "user", "exam__course")
        )
        if search_query:
            attempts = attempts.filter(
                Q(user__username__icontains=search_query)
                | Q(user__first_name__icontains=search_query)
                | Q(user__last_name__icontains=search_query)
                | Q(exam__title__icontains=search_query)
                | Q(exam__course__title__icontains=search_query)
            )
        for attempt in attempts:
            course = attempt.exam.course
            score_value = attempt.teacher_score if attempt.teacher_score is not None else attempt.score_percent
            items.append(
                {
                    "type": "exam",
                    "student": attempt.user,
                    "title": attempt.exam.title,
                    "course_title": course.title if course else "-",
                    "group_name": group_map.get((course.id, attempt.user_id), "") if course else "",
                    "score_display": f"{score_value}%" if score_value is not None else "-",
                    "date": attempt.teacher_checked_at or attempt.finished_at or attempt.started_at,
                    "action_url": _append_query_params(
                        reverse(
                            "exams:teacher_view_attempt",
                            kwargs={"slug": attempt.exam.slug, "attempt_id": attempt.id},
                        ),
                        from_section="review-results",
                        return_to=profile_return_url,
                    ),
                    "action_label": pgettext_lazy("profile.pending_review.action", "review"),
                }
            )

    if normalized_type in {"all", "assignments"}:
        submissions = (
            Submission.objects.filter(
                assignment__course__in=teacher_courses,
                status="graded",
            )
            .filter(Q(graded_at__isnull=True) | Q(graded_at__lte=review_cutoff))
            .select_related("assignment", "assignment__course", "user")
        )
        if search_query:
            submissions = submissions.filter(
                Q(user__username__icontains=search_query)
                | Q(user__first_name__icontains=search_query)
                | Q(user__last_name__icontains=search_query)
                | Q(assignment__title__icontains=search_query)
                | Q(assignment__course__title__icontains=search_query)
            )
        for submission in submissions:
            course = submission.assignment.course
            items.append(
                {
                    "type": "assignment",
                    "student": submission.user,
                    "title": submission.assignment.title,
                    "course_title": course.title if course else "-",
                    "group_name": group_map.get((course.id, submission.user_id), "") if course else "",
                    "score_display": submission.grade if submission.grade is not None else "-",
                    "date": submission.graded_at or submission.submitted_at,
                    "action_url": _append_query_params(
                        reverse(
                            "accounts:review_result_detail",
                            kwargs={"item_type": "assignment", "item_id": submission.id},
                        ),
                        return_to=profile_return_url,
                    ),
                    "action_label": pgettext_lazy("profile.pending_review.action", "open_assignment"),
                }
            )

    if normalized_type in {"all", "projects"}:
        project_submissions = (
            ProjectSubmission.objects.filter(
                project__course__in=teacher_courses,
                status="graded",
            )
            .filter(Q(graded_at__isnull=True) | Q(graded_at__lte=review_cutoff))
            .select_related("project", "project__course", "student")
        )
        if search_query:
            project_submissions = project_submissions.filter(
                Q(student__username__icontains=search_query)
                | Q(student__first_name__icontains=search_query)
                | Q(student__last_name__icontains=search_query)
                | Q(project__title__icontains=search_query)
                | Q(project__course__title__icontains=search_query)
            )
        for submission in project_submissions:
            course = submission.project.course
            items.append(
                {
                    "type": "project",
                    "student": submission.student,
                    "title": submission.project.title,
                    "course_title": course.title if course else "-",
                    "group_name": group_map.get((course.id, submission.student_id), "") if course else "",
                    "score_display": submission.grade if submission.grade is not None else "-",
                    "date": submission.graded_at or submission.submitted_at,
                    "action_url": _append_query_params(
                        reverse(
                            "accounts:review_result_detail",
                            kwargs={"item_type": "project", "item_id": submission.id},
                        ),
                        return_to=profile_return_url,
                    ),
                    "action_label": pgettext_lazy("profile.pending_review.action", "open_project"),
                }
            )

    if normalized_type in {"all", "labs"}:
        lab_submissions = (
            LabSubmission.objects.filter(
                assignment__lab__course__in=teacher_courses,
                status="graded",
            )
            .filter(Q(graded_at__isnull=True) | Q(graded_at__lte=review_cutoff))
            .select_related("assignment", "assignment__lab", "assignment__lab__course", "assignment__student")
        )
        if search_query:
            lab_submissions = lab_submissions.filter(
                Q(assignment__student__username__icontains=search_query)
                | Q(assignment__student__first_name__icontains=search_query)
                | Q(assignment__student__last_name__icontains=search_query)
                | Q(assignment__lab__title__icontains=search_query)
                | Q(assignment__lab__course__title__icontains=search_query)
            )
        for submission in lab_submissions:
            student = submission.assignment.student
            course = submission.assignment.lab.course
            items.append(
                {
                    "type": "lab",
                    "student": student,
                    "title": submission.assignment.lab.title,
                    "course_title": course.title if course else "-",
                    "group_name": group_map.get((course.id, student.id), "") if course else "",
                    "score_display": submission.score if submission.score is not None else "-",
                    "date": submission.graded_at or submission.submitted_at,
                    "action_url": _append_query_params(
                        reverse(
                            "accounts:review_result_detail",
                            kwargs={"item_type": "lab", "item_id": submission.id},
                        ),
                        return_to=profile_return_url,
                    ),
                    "action_label": pgettext_lazy("profile.pending_review.action", "grade"),
                }
            )

    if selected_group:
        items = [item for item in items if item.get("group_name") == selected_group]

    items.sort(key=lambda item: (item["date"] is not None, item["date"] or timezone.now()), reverse=True)
    return items, search_query, normalized_type, selected_group, available_groups
