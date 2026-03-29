"""
Pure role-classification utilities and owner-membership queryset builder.

These functions have zero closure dependencies and are safe to call
from any context that can supply the required arguments.
"""

from uuid import UUID

from django.db.models import Q

from apps.organizations.models import Membership

from ...models import ProfileRole


def _parse_uuid(raw_value):
    try:
        return UUID(str(raw_value))
    except (TypeError, ValueError, AttributeError):
        return None


def _is_owner_role(role):
    if role is None:
        return False
    role_name = (role.name or "").strip().lower()
    return role.level >= 100 or "owner" in role_name or role_name in {"rector", "director", "manager"}


def _is_admin_role(role):
    if role is None:
        return False
    role_name = (role.name or "").strip().lower()
    return (
        _is_owner_role(role)
        or role.level >= ProfileRole.LEVELS.get(ProfileRole.ORG_ADMIN, 80)
        or "admin" in role_name
    )


def _owner_membership_queryset(org):
    return Membership.objects.filter(
        organization=org,
        is_active=True,
        role__is_active=True,
    ).filter(
        Q(role__level__gte=100)
        | Q(role__name__icontains="owner")
        | Q(role__name__iexact="rector")
        | Q(role__name__iexact="director")
        | Q(role__name__iexact="manager")
    )
