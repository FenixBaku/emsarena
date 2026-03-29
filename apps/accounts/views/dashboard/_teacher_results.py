"""
Teacher evaluated results views.
"""

from pathlib import PurePosixPath

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import pgettext_lazy

from apps.assignments.models import Submission
from apps.courses.models import Course
from apps.labs.models import LabAnswer, LabSubmission
from apps.projects.models import ProjectSubmission

from .._dashboard_helpers import _collect_evaluated_review_items
from .._helpers import (
    _extract_assignment_attachments,
    _normalize_review_result_item_type,
    _role_capabilities,
    _safe_same_origin_redirect_path,
    _tenant_scoped_courses,
)

@login_required
def review_results(request):
    """Teacher evaluated results across exams, assignments, labs, and projects."""
    profile = getattr(request.user, "profile", None)
    capabilities = _role_capabilities(request.user, profile)
    if not capabilities["can_review_submissions"]:
        messages.error(request, pgettext_lazy("accounts.pending_review.message", "teacher_only"))
        return redirect("accounts:profile")

    (
        evaluated_items,
        evaluated_search,
        evaluated_filter_type,
        evaluated_filter_group,
        evaluated_available_groups,
    ) = _collect_evaluated_review_items(request)

    context = {
        "evaluated_review_items": evaluated_items,
        "evaluated_review_search_query": evaluated_search,
        "evaluated_review_filter_type": evaluated_filter_type,
        "evaluated_review_filter_group": evaluated_filter_group,
        "evaluated_review_available_groups": evaluated_available_groups,
        "evaluated_review_total_count": len(evaluated_items),
    }
    return render(request, "accounts/review_results.html", context)


@login_required
def review_result_detail(request, item_type, item_id):
    """Teacher-facing detail page for graded assignment/project/lab results."""
    profile = getattr(request.user, "profile", None)
    capabilities = _role_capabilities(request.user, profile)
    if not capabilities["can_review_submissions"]:
        messages.error(request, pgettext_lazy("accounts.pending_review.message", "teacher_only"))
        return redirect("accounts:profile")

    normalized_type = _normalize_review_result_item_type(item_type)
    if not normalized_type:
        return redirect(f"{reverse('accounts:profile')}?section=review-results")

    default_back_url = f"{reverse('accounts:profile')}?section=review-results"
    back_url = _safe_same_origin_redirect_path(
        request,
        request.GET.get("return_to") or request.GET.get("next"),
    )
    if not back_url:
        back_url = default_back_url

    teacher_courses = _tenant_scoped_courses(request, Course.objects.filter(owner=request.user))

    if normalized_type == "assignment":
        submission = get_object_or_404(
            Submission.objects.select_related("assignment", "assignment__course", "user", "graded_by"),
            id=item_id,
            assignment__course__in=teacher_courses,
        )
        context = {
            "item_type": normalized_type,
            "item_type_label": "Sərbəst iş",
            "item_title": submission.assignment.title,
            "course_title": submission.assignment.course.title,
            "student": submission.user,
            "status_display": submission.get_status_display(),
            "score_display": submission.grade if submission.grade is not None else "-",
            "submitted_at": submission.submitted_at,
            "graded_at": submission.graded_at,
            "feedback": submission.feedback,
            "content_text": submission.content,
            "attachments": _extract_assignment_attachments(submission),
            "back_url": back_url,
        }
        return render(request, "accounts/review_result_detail.html", context)

    if normalized_type == "project":
        submission = get_object_or_404(
            ProjectSubmission.objects.select_related("project", "project__course", "student", "graded_by"),
            id=item_id,
            project__course__in=teacher_courses,
        )
        attachments = []
        if submission.file:
            attachments.append({"name": PurePosixPath(submission.file.name).name, "url": submission.file.url})

        context = {
            "item_type": normalized_type,
            "item_type_label": "Kurs işi",
            "item_title": submission.project.title,
            "course_title": submission.project.course.title,
            "student": submission.student,
            "status_display": submission.get_status_display(),
            "score_display": submission.grade if submission.grade is not None else "-",
            "submitted_at": submission.submitted_at,
            "graded_at": submission.graded_at,
            "feedback": submission.feedback,
            "content_text": submission.content,
            "attachments": attachments,
            "back_url": back_url,
        }
        return render(request, "accounts/review_result_detail.html", context)

    submission = get_object_or_404(
        LabSubmission.objects.select_related(
            "assignment", "assignment__lab", "assignment__lab__course", "assignment__student"
        ),
        id=item_id,
        assignment__lab__course__in=teacher_courses,
    )
    lab_answers = list(
        submission.answers.select_related("question", "question__block").order_by(
            "question__block__order",
            "question__question_number",
        )
    )
    if not lab_answers:
        lab_answers = list(
            LabAnswer.objects.filter(
                lab=submission.assignment.lab,
                student=submission.assignment.student,
                attempt_number=submission.attempt_number,
                is_draft=False,
            )
            .select_related("question", "question__block")
            .order_by("question__block__order", "question__question_number")
        )

    attachments = []
    if submission.submission_file:
        attachments.append(
            {
                "name": PurePosixPath(submission.submission_file.name).name,
                "url": submission.submission_file.url,
            }
        )
    if submission.submission_link:
        attachments.append({"name": submission.submission_link, "url": submission.submission_link})

    context = {
        "item_type": normalized_type,
        "item_type_label": "Lab işi",
        "item_title": submission.assignment.lab.title,
        "course_title": submission.assignment.lab.course.title,
        "student": submission.assignment.student,
        "status_display": submission.get_status_display(),
        "score_display": submission.score if submission.score is not None else "-",
        "submitted_at": submission.submitted_at,
        "graded_at": submission.graded_at,
        "feedback": submission.feedback,
        "content_text": submission.submission_text,
        "attachments": attachments,
        "lab_answers": lab_answers,
        "back_url": back_url,
    }
    return render(request, "accounts/review_result_detail.html", context)
