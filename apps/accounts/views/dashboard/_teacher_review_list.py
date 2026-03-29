"""
Teacher pending-review listing view.
"""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils.translation import pgettext_lazy

from .._dashboard_helpers import _collect_pending_review_items
from .._helpers import _role_capabilities


@login_required
def pending_review(request):
    """Teacher review queue across exams, assignments, labs, and projects."""
    profile = getattr(request.user, "profile", None)
    capabilities = _role_capabilities(request.user, profile)
    if not capabilities["can_review_submissions"]:
        messages.error(request, pgettext_lazy("accounts.pending_review.message", "teacher_only"))
        return redirect("accounts:profile")

    items, search, filter_type, filter_status = _collect_pending_review_items(request)
    context = {
        "review_items": items,
        "search_query": search,
        "filter_type": filter_type,
        "filter_status": filter_status,
        "total_count": len(items),
    }
    return render(request, "accounts/pending_review.html", context)
