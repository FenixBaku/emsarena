"""Membership and role-resolution services for organizations."""

from apps.accounts.models import ProfileRole
from core.constants import ROLE_LEVELS

from .organization import is_tenant_accessible_organization
from .role_sync import _membership_effective_level, _membership_role_aliases


def get_active_memberships(user, organization=None):
    """
    Return active memberships for ``user``.

    Authorization must resolve from memberships only; legacy profile fields are
    intentionally excluded from this helper.
    """
    from apps.organizations.models import Membership

    if not user or not getattr(user, "is_authenticated", False):
        return Membership.objects.none()

    queryset = (
        Membership.objects.filter(
            user=user,
            is_active=True,
            organization__is_active=True,
            organization__status="active",
        )
        .select_related("organization", "role", "scope_unit")
        .order_by("-is_primary", "-role__level", "id")
    )
    if organization is not None:
        queryset = queryset.filter(organization=organization)
    return queryset


def get_membership_role_names(user, organization):
    """Return profile-role aliases implied by the user's active memberships."""
    if not organization:
        return []

    role_names = []
    for membership in get_active_memberships(user, organization):
        for role_name in _membership_role_aliases(user, membership, organization=organization):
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


def user_has_org_role(user, organization, role_names):
    """Return whether ``user`` has any of ``role_names`` in ``organization``."""
    if not organization:
        return False

    normalized = {
        ProfileRole.normalize_membership_role_name(role_name) for role_name in (role_names or []) if role_name
    }
    if not normalized:
        return False

    for membership in get_active_memberships(user, organization):
        if normalized.intersection(_membership_role_aliases(user, membership, organization=organization)):
            return True
    return False


def get_user_organization(user):
    """Get the user's primary organization from active memberships."""
    membership = get_active_memberships(user).first()
    return membership.organization if membership else None


def get_user_org_role_level(user, organization):
    """Get the highest role level a user has in an organization."""
    if not user or not is_tenant_accessible_organization(organization):
        return 0
    if getattr(organization, "owner_id", None) == getattr(user, "id", None):
        return max(
            ProfileRole.LEVELS.get(ProfileRole.ORG_OWNER, 0),
            ROLE_LEVELS.get(ProfileRole.ORG_OWNER, 0),
        )
    levels = [
        _membership_effective_level(user, membership, organization=organization)
        for membership in get_active_memberships(user, organization)
    ]
    return max(levels, default=0)


def can_user_manage_org(user, organization):
    """Check if user has management-level access to the organization (level >= 80)."""
    if not is_tenant_accessible_organization(organization):
        return False
    return get_user_org_role_level(user, organization) >= 80


def can_user_assign_role(assigner, target_role_level, organization):
    """
    Check if assigner can assign a role of the given level.
    Assigner must have a higher role level than the target role.
    """
    assigner_level = get_user_org_role_level(assigner, organization)
    return assigner_level > target_role_level
