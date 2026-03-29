"""
Student listing views: assigned exams/courses, results, and pending answers.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils.translation import pgettext_lazy

from .._dashboard_helpers import (
    _collect_my_results,
    _collect_pending_answer_items,
)
from .._helpers import (
    _assigned_courses_queryset,
    _assigned_exams_queryset,
    _role_capabilities,
)


@login_required
def assigned_exams(request):
    """Assigned exams list for the current user."""
    profile = getattr(request.user, "profile", None)
    capabilities = _role_capabilities(request.user, profile)
    if not capabilities["can_view_student_assignments"]:
        messages.error(request, pgettext_lazy("accounts.student_assignments.message", "student_or_member_only"))
        return redirect("accounts:profile")

    exams = _assigned_exams_queryset(request, request.user, active_only=True).order_by("-start_datetime", "-created_at")

    search = request.GET.get("search", "")
    if search:
        exams = exams.filter(Q(title__icontains=search) | Q(description__icontains=search))

    exam_items = []
    for exam in exams:
        can_start_without_code, _ = exam.can_user_start(request.user, code=None)
        exam_items.append(
            {
                "exam": exam,
                "requires_code": bool(exam.access_code and not can_start_without_code),
            }
        )

    context = {
        "exam_items": exam_items,
        "search_query": search,
    }
    return render(request, "accounts/assigned_exams.html", context)


@login_required
def assigned_courses(request):
    """Assigned courses list for the current user."""
    profile = getattr(request.user, "profile", None)
    capabilities = _role_capabilities(request.user, profile)
    if not capabilities["can_view_student_assignments"]:
        messages.error(request, pgettext_lazy("accounts.student_assignments.message", "student_or_member_only"))
        return redirect("accounts:profile")

    courses = _assigned_courses_queryset(request, request.user).order_by("-created_at")

    search = request.GET.get("search", "")
    if search:
        courses = courses.filter(Q(title__icontains=search) | Q(description__icontains=search))

    context = {
        "courses": courses,
        "search_query": search,
    }
    return render(request, "accounts/assigned_courses.html", context)


@login_required
def my_results(request):
    """Unified submission/result list for students and member-level users."""
    profile = getattr(request.user, "profile", None)
    capabilities = _role_capabilities(request.user, profile)
    if not capabilities["can_view_student_assignments"]:
        messages.error(request, pgettext_lazy("accounts.student_assignments.message", "student_or_member_only"))
        return redirect("accounts:profile")

    items, counts, active_filter = _collect_my_results(request, filter_type=request.GET.get("type"))
    context = {
        "items": items,
        "counts": counts,
        "active_filter": active_filter,
    }
    return render(request, "accounts/my_results.html", context)


@login_required
def pending_answers(request):
    """Pending (not yet finalized) answer list for students."""
    profile = getattr(request.user, "profile", None)
    capabilities = _role_capabilities(request.user, profile)
    if not capabilities["can_view_student_assignments"]:
        messages.error(request, pgettext_lazy("accounts.student_assignments.message", "student_or_member_only"))
        return redirect("accounts:profile")

    pending_search = request.GET.get("pending_search")
    if pending_search is None:
        pending_search = request.GET.get("search")
    pending_type = request.GET.get("pending_type")
    if pending_type is None:
        pending_type = request.GET.get("type")

    items, counts, active_filter, search_query = _collect_pending_answer_items(
        request,
        search=pending_search,
        filter_type=pending_type,
    )
    context = {
        "pending_answer_items": items,
        "pending_answer_counts": counts,
        "pending_answers_active_filter": active_filter,
        "pending_answers_search_query": search_query,
        "pending_answers_total_count": counts.get("all", 0),
    }
    return render(request, "accounts/pending_answers.html", context)
