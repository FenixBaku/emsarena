"""
Shared access helpers for organizations views.
"""

from __future__ import annotations

from apps.organizations.services import can_user_manage_org, is_tenant_accessible_organization


def _is_superadmin(user):
    return getattr(user, "is_superuser", False) or getattr(user, "is_superadmin", False)


def _can_access_organization(user, organization):
    if not getattr(user, "is_authenticated", False):
        return False

    if not is_tenant_accessible_organization(organization):
        return False

    if _is_superadmin(user):
        return True

    if getattr(organization, "owner_id", None) == user.id:
        return True

    return user.memberships.filter(organization=organization, organization__status="active", is_active=True).exists()


def _can_manage_organization(user, organization):
    if not _can_access_organization(user, organization):
        return False

    if _is_superadmin(user):
        return True

    return can_user_manage_org(user, organization)


__all__ = ["_can_access_organization", "_can_manage_organization", "_is_superadmin"]
