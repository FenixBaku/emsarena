"""
Organization selection, dashboard, structure, and settings views.
"""

from __future__ import annotations

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import pgettext

from apps.organizations.models import Organization
from core.helpers import _safe_same_origin_redirect_path

from ._shared import _can_access_organization, _is_superadmin


@login_required
def select_organization(request):
    """
    View for selecting/switching active organization.
    """
    is_superadmin = _is_superadmin(request.user)

    user_memberships = request.user.memberships.filter(is_active=True, organization__status="active").select_related(
        "organization", "role"
    )

    organizations = {}
    for membership in user_memberships:
        organization = membership.organization
        if organization.is_active:
            if organization.id not in organizations:
                organizations[organization.id] = {
                    "organization": organization,
                    "memberships": [],
                }
            organizations[organization.id]["memberships"].append(membership)

    owned_organizations = Organization.objects.filter(owner=request.user, is_active=True, status="active").order_by(
        "name"
    )
    for organization in owned_organizations:
        organizations.setdefault(
            organization.id,
            {
                "organization": organization,
                "memberships": [],
            },
        )

    if is_superadmin:
        for organization in (
            Organization.objects.filter(is_active=True, status="active").select_related("owner").order_by("name")
        ):
            organizations.setdefault(
                organization.id,
                {
                    "organization": organization,
                    "memberships": [],
                },
            )

    next_url = request.GET.get("next", "")
    for org_data in organizations.values():
        role_labels = [membership.role.display_name for membership in org_data["memberships"]]
        if org_data["organization"].owner_id == request.user.id and "Təşkilat Sahibi" not in role_labels:
            role_labels.insert(0, "Təşkilat Sahibi")
        if is_superadmin and not role_labels:
            role_labels.append("Super Admin")
        org_data["role_labels"] = role_labels
        default_next_url = reverse("organizations:dashboard", kwargs={"slug": org_data["organization"].slug})
        target_next_url = next_url or default_next_url
        org_data["switch_url"] = "{}?{}".format(
            reverse("organizations:switch", kwargs={"slug": org_data["organization"].slug}),
            urlencode({"next": target_next_url}),
        )

    context = {
        "organizations": sorted(organizations.values(), key=lambda item: item["organization"].name.lower()),
        "current_org": request.organization,
    }

    return render(request, "organizations/select_organization.html", context)


@login_required
def switch_organization(request, slug):
    """
    Switch to a different organization.
    """
    organization = get_object_or_404(Organization, slug=slug, is_active=True)

    if not _can_access_organization(request.user, organization):
        messages.error(request, pgettext("organizations.views.message", "no_org_access"))
        return redirect("organizations:select")

    request.session["active_organization"] = organization.slug
    messages.success(
        request,
        pgettext("organizations.views.message", "switched_to_org").format(organization=organization.name),
    )

    next_url = request.GET.get("next", "")
    safe_path = _safe_same_origin_redirect_path(request, next_url)
    if safe_path:
        return redirect(safe_path)
    return redirect("organizations:dashboard", slug=organization.slug)


@login_required
def organization_dashboard(request, slug):
    """
    Organization dashboard with stats and recent activity.
    """
    from apps.audit.models import AuditLog

    organization = get_object_or_404(Organization, slug=slug, is_active=True)

    if not _can_access_organization(request.user, organization):
        messages.error(request, pgettext("organizations.views.message", "no_org_access"))
        return redirect("organizations:select")

    request.session["active_organization"] = organization.slug

    stats = {
        "total_members": organization.memberships.filter(is_active=True).count(),
        "total_units": organization.units.filter(is_active=True).count(),
        "total_roles": organization.roles.filter(is_active=True).count(),
    }

    recent_activity = (
        AuditLog.objects.filter(organization=organization).select_related("user").order_by("-created_at")[:10]
    )

    user_memberships = request.user.memberships.filter(organization=organization, is_active=True).select_related("role")

    context = {
        "organization": organization,
        "stats": stats,
        "recent_activity": recent_activity,
        "user_memberships": user_memberships,
    }

    return render(request, "organizations/dashboard.html", context)


@login_required
def organization_structure(request, slug):
    """
    Organization structure management with tree view of units.
    """
    organization = get_object_or_404(Organization, slug=slug, is_active=True)

    if not _can_access_organization(request.user, organization):
        messages.error(request, pgettext("organizations.views.message", "no_org_access"))
        return redirect("organizations:select")

    units = organization.units.filter(parent=None).prefetch_related("children", "children__children").order_by("order")

    context = {
        "organization": organization,
        "units": units,
    }

    return render(request, "organizations/structure.html", context)


@login_required
def organization_settings(request, slug):
    """
    Organization settings page.
    """
    organization = get_object_or_404(Organization, slug=slug, is_active=True)

    if not _can_access_organization(request.user, organization):
        messages.error(request, pgettext("organizations.views.message", "no_org_access"))
        return redirect("organizations:select")

    is_superadmin = _is_superadmin(request.user)
    is_owner = organization.owner == request.user

    if not is_superadmin and not is_owner:
        has_admin = request.user.memberships.filter(
            organization=organization,
            organization__status="active",
            role__level__gte=90,
            is_active=True,
        ).exists()

        if not has_admin:
            messages.error(request, pgettext("organizations.views.message", "no_settings_access"))
            return redirect("organizations:dashboard", slug=slug)

    if request.method == "POST":
        organization.description = request.POST.get("description", "")
        organization.email = request.POST.get("email", "")
        organization.phone = request.POST.get("phone", "")
        organization.address = request.POST.get("address", "")
        organization.website = request.POST.get("website", "")
        organization.save()

        messages.success(request, pgettext("organizations.views.message", "settings_updated"))
        return redirect("organizations:settings", slug=slug)

    context = {
        "organization": organization,
        "is_owner": is_owner or is_superadmin,
    }

    return render(request, "organizations/settings.html", context)


__all__ = [
    "organization_dashboard",
    "organization_settings",
    "organization_structure",
    "select_organization",
    "switch_organization",
]
