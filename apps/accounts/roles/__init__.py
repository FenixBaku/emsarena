"""
Organization-scoped role system for the User model.

Authorization resolves from active organization memberships only.
Legacy Django auth groups are not used for role checks.
"""

from __future__ import annotations

from .assignments import attach_role_helpers
from .definitions import ROLE_PROPERTY_BINDINGS
from .permissions import (
    _can_assign_role,
    _clear_active_organization_context,
    _get_active_organization,
    _get_all_roles,
    _get_profile_safe,
    _has_role,
    _highest_role_level,
    _is_admin_level,
    _is_authenticated_user,
    _is_moderator_or_above,
    _is_teacher_or_above,
    _is_top_admin,
    _membership_effective_level,
    _membership_role_aliases,
    _resolve_active_organization_context,
    _set_active_organization_context,
)

attach_role_helpers()

__all__ = [
    "ROLE_PROPERTY_BINDINGS",
    "_can_assign_role",
    "_clear_active_organization_context",
    "_get_active_organization",
    "_get_all_roles",
    "_get_profile_safe",
    "_has_role",
    "_highest_role_level",
    "_is_admin_level",
    "_is_authenticated_user",
    "_is_moderator_or_above",
    "_is_teacher_or_above",
    "_is_top_admin",
    "_membership_effective_level",
    "_membership_role_aliases",
    "_resolve_active_organization_context",
    "_set_active_organization_context",
    "attach_role_helpers",
]
