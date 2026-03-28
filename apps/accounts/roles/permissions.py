"""
Membership-driven RBAC evaluation helpers for the User model.
"""

from __future__ import annotations

from django.core.exceptions import ObjectDoesNotExist

from apps.accounts.models import ProfileRole
from apps.organizations.services import get_active_memberships
from core.constants import (
    ROLE_LEVEL_ADMIN,
    ROLE_LEVEL_MODERATOR,
    ROLE_LEVEL_TEACHER,
    ROLE_LEVEL_TOP_ADMIN,
    ROLE_LEVELS,
)


def _get_profile_safe(self):
    try:
        return self.profile
    except (ObjectDoesNotExist, AttributeError):
        return None


def _is_authenticated_user(self):
    return bool(self and getattr(self, "is_authenticated", False))


def _set_active_organization_context(self, organization=None, *, memberships=None, permissions=None):
    self._active_organization = organization
    self._active_org_memberships = list(memberships) if memberships is not None else None
    self._active_org_permissions = list(permissions) if permissions is not None else None
    return self


def _clear_active_organization_context(self):
    self._active_organization = None
    self._active_org_memberships = None
    self._active_org_permissions = None
    return self


def _resolve_active_organization_context(self):
    if not _is_authenticated_user(self):
        return None, []

    cached_memberships = getattr(self, "_active_org_memberships", None)
    active_organization = getattr(self, "_active_organization", None)

    if cached_memberships is not None:
        memberships = [membership for membership in cached_memberships if getattr(membership, "is_active", False)]
        if active_organization is None:
            return None, []
        memberships = [
            membership
            for membership in memberships
            if getattr(membership, "organization_id", None) == active_organization.id
        ]
        return active_organization, memberships

    if active_organization is None:
        return None, []

    memberships = list(get_active_memberships(self, active_organization))
    self._active_org_memberships = memberships
    return active_organization, memberships


def _get_active_organization(self):
    organization, _memberships = _resolve_active_organization_context(self)
    return organization


def _membership_role_aliases(self, membership, active_organization):
    role = getattr(membership, "role", None)
    role_name = ProfileRole.normalize_membership_role_name(getattr(role, "name", ""))
    is_org_owner = bool(active_organization and getattr(active_organization, "owner_id", None) == self.id)
    return ProfileRole.aliases_for_membership_role(
        role_name,
        level=getattr(role, "level", 0),
        is_org_owner=is_org_owner,
    )


def _membership_effective_level(self, membership, active_organization):
    role = getattr(membership, "role", None)
    role_name = ProfileRole.normalize_membership_role_name(getattr(role, "name", ""))
    aliases = _membership_role_aliases(self, membership, active_organization)

    candidate_levels = [getattr(role, "level", 0), ROLE_LEVELS.get(role_name, 0)]
    candidate_levels.extend(ROLE_LEVELS.get(alias, 0) for alias in aliases)
    candidate_levels.extend(ProfileRole.LEVELS.get(alias, 0) for alias in aliases)
    return max(candidate_levels, default=0)


def _get_all_roles(self):
    if not _is_authenticated_user(self):
        return []

    active_organization, memberships = _resolve_active_organization_context(self)
    if not active_organization or not memberships:
        return []

    role_names = []
    for membership in memberships:
        aliases = _membership_role_aliases(self, membership, active_organization)
        for role_name in aliases:
            if role_name in ProfileRole.LEVELS and role_name not in role_names:
                role_names.append(role_name)

    role_names.sort(
        key=lambda role_name: (
            ProfileRole.LEVELS.get(role_name, ROLE_LEVELS.get(role_name, 0)),
            role_name,
        ),
        reverse=True,
    )
    return role_names


def _highest_role_level(self):
    if not _is_authenticated_user(self):
        return 0
    if self.is_superuser:
        return 999

    active_organization, memberships = _resolve_active_organization_context(self)
    if not active_organization or not memberships:
        return 0

    levels = [_membership_effective_level(self, membership, active_organization) for membership in memberships]
    return max(levels, default=0)


def _has_role(self, role_name: str) -> bool:
    if not _is_authenticated_user(self):
        return False

    normalized_role_name = ProfileRole.normalize_membership_role_name(role_name)
    if normalized_role_name == ProfileRole.SUPERADMIN:
        profile = _get_profile_safe(self)
        return bool(self.is_superuser or getattr(profile, "role", None) == ProfileRole.SUPERADMIN)

    active_organization, memberships = _resolve_active_organization_context(self)
    if not active_organization or not memberships:
        return False

    for membership in memberships:
        if normalized_role_name in _membership_role_aliases(self, membership, active_organization):
            return True
    return False


def _can_assign_role(self, target_role_name: str) -> bool:
    if not _is_authenticated_user(self):
        return False
    user_level = self._highest_role_level()
    normalized_target_role = ProfileRole.normalize_membership_role_name(target_role_name)
    target_level = max(
        ProfileRole.LEVELS.get(normalized_target_role, 0),
        ROLE_LEVELS.get(normalized_target_role, 0),
    )
    return user_level > target_level


def _is_teacher_or_above(self):
    if self.is_superuser:
        return True
    return self._highest_role_level() >= ROLE_LEVEL_TEACHER


def _is_moderator_or_above(self):
    if self.is_superuser:
        return True
    return self._highest_role_level() >= ROLE_LEVEL_MODERATOR


def _is_admin_level(self):
    if self.is_superuser:
        return True
    return self._highest_role_level() >= ROLE_LEVEL_ADMIN


def _is_top_admin(self):
    if self.is_superuser:
        return True
    return self._highest_role_level() >= ROLE_LEVEL_TOP_ADMIN


__all__ = [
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
]
