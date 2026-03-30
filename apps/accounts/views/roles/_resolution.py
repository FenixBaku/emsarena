"""
Target resolution for role assignment actions.
"""

from apps.organizations.models import Membership

from ._denial import _deny_assignment
from ._guards import _enforce_role_change_guards
from ._role_checks import _parse_uuid


def _resolve_update_target(
    request,
    org,
    *,
    is_superadmin,
    actor_primary_level,
    can_assign_owner_roles,
    can_assign_admin_roles,
    action_name,
    target_role,
):
    membership_id = request.POST.get("membership_id")
    target_membership_uuid = _parse_uuid(membership_id)
    if target_membership_uuid is None:
        return None, _deny_assignment(
            request, org,
            "invalid_membership_id",
            "Düzgün `membership_id` göndərilməyib.",
            action_name=action_name,
            target_role=target_role,
        )

    target_membership = (
        Membership.objects.select_related("role", "user", "organization")
        .filter(id=target_membership_uuid, is_active=True)
        .first()
    )
    if target_membership is None:
        return None, _deny_assignment(
            request, org,
            "membership_not_found",
            "Üzvlük tapılmadı.",
            action_name=action_name,
            target_role=target_role,
        )

    if target_membership.organization_id != org.id:
        return None, _deny_assignment(
            request, org,
            "membership_outside_active_organization",
            "Üzvlük yalnız aktiv təşkilat scope-u daxilində idarə oluna bilər.",
            action_name=action_name,
            target_membership=target_membership,
            target_role=target_role,
        )

    denied_response = _enforce_role_change_guards(
        request, org,
        is_superadmin=is_superadmin,
        actor_primary_level=actor_primary_level,
        can_assign_owner_roles=can_assign_owner_roles,
        can_assign_admin_roles=can_assign_admin_roles,
        action_name=action_name,
        target_membership=target_membership,
        target_role=target_role,
    )
    if denied_response:
        return None, denied_response

    return target_membership, None
