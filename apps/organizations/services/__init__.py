"""
Organization service layer grouped by business capability.

This package re-exports the previous ``apps.organizations.services`` public API
so existing imports continue to work while the implementation lives in
feature-focused modules.
"""

from .membership import (
    can_user_assign_role,
    can_user_manage_org,
    get_active_memberships,
    get_membership_role_names,
    get_user_org_role_level,
    get_user_organization,
    user_has_org_role,
)
from .organization import (
    create_audit_log,
    get_org_members,
    get_org_roles,
    is_tenant_accessible_organization,
    organization_role_user_queryset,
    organization_user_queryset,
    tenant_filter,
)

__all__ = [
    "can_user_assign_role",
    "can_user_manage_org",
    "create_audit_log",
    "get_active_memberships",
    "get_membership_role_names",
    "get_org_members",
    "get_org_roles",
    "get_user_org_role_level",
    "get_user_organization",
    "is_tenant_accessible_organization",
    "organization_role_user_queryset",
    "organization_user_queryset",
    "tenant_filter",
    "user_has_org_role",
]
