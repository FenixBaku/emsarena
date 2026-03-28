"""
Organization role management views.
"""

from __future__ import annotations

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import pgettext

from apps.organizations.models import Organization
from apps.organizations.permissions import PERMISSION_CATEGORIES

from ._shared import _can_manage_organization


@login_required
def organization_roles(request, slug):
    """
    Role management with permission matrix.
    """
    organization = get_object_or_404(Organization, slug=slug, is_active=True)

    if not _can_manage_organization(request.user, organization):
        messages.error(request, pgettext("organizations.views.message", "no_org_access"))
        return redirect("organizations:select")

    context = {
        "organization": organization,
        "roles": organization.roles.all().order_by("-level"),
        "permission_categories": PERMISSION_CATEGORIES,
    }

    return render(request, "organizations/roles.html", context)


__all__ = ["organization_roles"]
