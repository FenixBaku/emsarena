"""
Organization membership management views.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import pgettext

from apps.organizations.models import Organization

from ._shared import _can_manage_organization


@login_required
def organization_members(request, slug):
    """
    Member management with filters and search.
    """
    organization = get_object_or_404(Organization, slug=slug, is_active=True)

    if not _can_manage_organization(request.user, organization):
        messages.error(request, pgettext("organizations.views.message", "no_org_access"))
        return redirect("organizations:select")

    members = organization.memberships.filter(is_active=True).select_related("user", "role", "scope_unit")

    role_filter = request.GET.get("role")
    if role_filter:
        members = members.filter(role__name=role_filter)

    search = request.GET.get("search")
    if search:
        members = members.filter(
            Q(user__username__icontains=search)
            | Q(user__email__icontains=search)
            | Q(user__first_name__icontains=search)
            | Q(user__last_name__icontains=search)
        )

    roles = organization.roles.filter(is_active=True).order_by("name")

    context = {
        "organization": organization,
        "members": members,
        "roles": roles,
        "current_role": role_filter,
        "search_query": search,
    }

    return render(request, "organizations/members.html", context)


__all__ = ["organization_members"]
