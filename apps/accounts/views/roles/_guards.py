"""
RBAC guard checks and role resolution for role assignment.

All functions accept explicit parameters so they can live
outside the ``role_assignment()`` closure.
"""

from ._denial import _deny_assignment
from ._role_checks import _is_admin_role, _is_owner_role, _owner_membership_queryset, _parse_uuid


def _enforce_role_change_guards(
    request,
    org,
    *,
    is_superadmin,
    actor_primary_level,
    can_assign_owner_roles,
    can_assign_admin_roles,
    action_name,
    target_membership,
    target_role,
):
    from apps.organizations.services import get_user_org_role_level

    if target_membership.user_id == request.user.id:
        return _deny_assignment(
            request, org,
            "self_role_change_forbidden",
            "Öz rolunuzu dəyişdirə bilməzsiniz.",
            action_name=action_name,
            target_membership=target_membership,
            target_role=target_role,
        )

    target_primary_level = get_user_org_role_level(target_membership.user, org)
    if not is_superadmin and target_primary_level >= actor_primary_level:
        return _deny_assignment(
            request, org,
            "target_level_not_lower_than_actor",
            "Yalnız sizdən aşağı səviyyəli üzvlərin rolunu dəyişə bilərsiniz.",
            action_name=action_name,
            target_membership=target_membership,
            target_role=target_role,
            extra={"target_primary_level": target_primary_level, "actor_primary_level": actor_primary_level},
        )

    if not is_superadmin and target_role.level >= actor_primary_level:
        return _deny_assignment(
            request, org,
            "requested_role_not_lower_than_actor",
            "Yalnız sizdən aşağı səviyyəli rolları təyin edə bilərsiniz.",
            action_name=action_name,
            target_membership=target_membership,
            target_role=target_role,
            extra={"actor_primary_level": actor_primary_level},
        )

    if (_is_owner_role(target_membership.role) or _is_owner_role(target_role)) and not can_assign_owner_roles:
        return _deny_assignment(
            request, org,
            "owner_role_assignment_permission_required",
            "`org.owner.assign` icazəsi olmadan owner səviyyəli rol təyini/dəyişimi qadağandır.",
            action_name=action_name,
            target_membership=target_membership,
            target_role=target_role,
        )

    if (
        (_is_admin_role(target_membership.role) or _is_admin_role(target_role))
        and not _is_owner_role(target_membership.role)
        and not _is_owner_role(target_role)
        and not can_assign_admin_roles
    ):
        return _deny_assignment(
            request, org,
            "admin_role_assignment_permission_required",
            "`org.admin.assign` icazəsi olmadan admin səviyyəli rol təyini/dəyişimi qadağandır.",
            action_name=action_name,
            target_membership=target_membership,
            target_role=target_role,
        )

    if _is_owner_role(target_membership.role) and not _is_owner_role(target_role):
        has_other_owner = _owner_membership_queryset(org).exclude(id=target_membership.id).exists()
        if not has_other_owner:
            return _deny_assignment(
                request, org,
                "last_owner_must_remain",
                "Təşkilatda ən az bir owner qalmalıdır.",
                status=409,
                action_name=action_name,
                target_membership=target_membership,
                target_role=target_role,
            )

    return None


def _resolve_target_role(request, org, *, action_name, role_id):
    from apps.organizations.models import Role

    target_role_uuid = _parse_uuid(role_id)
    if target_role_uuid is None:
        return None, _deny_assignment(request, org, "invalid_role_id", "Düzgün `role_id` göndərilməyib.", action_name=action_name)

    target_role = Role.objects.filter(id=target_role_uuid, is_active=True).first()
    if target_role is None:
        return None, _deny_assignment(request, org, "role_not_found", "Rol tapılmadı və ya deaktivdir.", action_name=action_name)

    if target_role.organization_id != org.id:
        return None, _deny_assignment(
            request, org,
            "role_outside_active_organization",
            "Rol yalnız aktiv təşkilat scope-u daxilində təyin oluna bilər.",
            action_name=action_name,
            target_role=target_role,
        )

    return target_role, None
