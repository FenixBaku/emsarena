"""
Attach-target resolution for role assignment.
"""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import redirect
from django.utils.translation import pgettext_lazy

from apps.notifications.models import StudentOrganizationRequestStatus
from apps.organizations.models import Membership

from ...models import UserProfile
from ._denial import (
    _build_role_assignment_audit_values,
    _deny_assignment,
    _wants_json_response,
)
from ._guards import _enforce_role_change_guards
from ._role_checks import _is_admin_role, _is_owner_role
from .._helpers import _normalized_org_name, _pending_student_request_queryset

User = get_user_model()


def _resolve_attach_target(
    request,
    org,
    *,
    is_superadmin,
    actor_primary_level,
    can_assign_owner_roles,
    can_assign_admin_roles,
    next_url,
    action_name,
    target_role,
):
    from apps.organizations.services import create_audit_log, get_user_org_role_level

    user_id = request.POST.get("user_id")
    try:
        target_user_id = int(str(user_id))
    except (TypeError, ValueError):
        return (
            None,
            None,
            None,
            _deny_assignment(
                request, org,
                "invalid_user_id",
                "Düzgün `user_id` göndərilməyib.",
                action_name=action_name,
                target_role=target_role,
            ),
        )

    target_user = User.objects.filter(id=target_user_id, is_active=True).first()
    if target_user is None:
        return (
            None,
            None,
            None,
            _deny_assignment(
                request, org,
                "target_user_not_found",
                "İstifadəçi tapılmadı.",
                action_name=action_name,
                target_role=target_role,
            ),
        )

    if target_user.id == request.user.id:
        return (
            None,
            None,
            None,
            _deny_assignment(
                request, org,
                "self_role_change_forbidden",
                "Öz rolunuzu dəyişdirə bilməzsiniz.",
                action_name=action_name,
                target_user=target_user,
                target_role=target_role,
            ),
        )

    target_profile, _ = UserProfile.objects.get_or_create(user=target_user)

    if target_profile.organization and target_profile.organization != org:
        return (
            None,
            None,
            None,
            _deny_assignment(
                request, org,
                "user_bound_to_other_org",
                "İstifadəçi başqa təşkilata bağlıdır.",
                action_name=action_name,
                target_user=target_user,
                target_role=target_role,
            ),
        )

    if Membership.objects.filter(user=target_user, is_active=True).exclude(organization=org).exists():
        return (
            None,
            None,
            None,
            _deny_assignment(
                request, org,
                "user_has_membership_in_other_org",
                "İstifadəçi başqa təşkilat üzvlüyünə malikdir.",
                action_name=action_name,
                target_user=target_user,
                target_role=target_role,
            ),
        )

    target_primary_level = get_user_org_role_level(target_user, org)
    if not is_superadmin and target_primary_level >= actor_primary_level:
        return (
            None,
            None,
            None,
            _deny_assignment(
                request, org,
                "target_level_not_lower_than_actor",
                "Yalnız sizdən aşağı səviyyəli üzvlərin rolunu dəyişə bilərsiniz.",
                action_name=action_name,
                target_user=target_user,
                target_role=target_role,
                extra={"target_primary_level": target_primary_level, "actor_primary_level": actor_primary_level},
            ),
        )

    if not is_superadmin and target_role.level >= actor_primary_level:
        return (
            None,
            None,
            None,
            _deny_assignment(
                request, org,
                "requested_role_not_lower_than_actor",
                "Yalnız sizdən aşağı səviyyəli rolları təyin edə bilərsiniz.",
                action_name=action_name,
                target_user=target_user,
                target_role=target_role,
                extra={"actor_primary_level": actor_primary_level},
            ),
        )

    if _is_owner_role(target_role) and not can_assign_owner_roles:
        return (
            None,
            None,
            None,
            _deny_assignment(
                request, org,
                "owner_role_assignment_permission_required",
                "`org.owner.assign` icazəsi olmadan owner səviyyəli rol təyin etmək olmaz.",
                action_name=action_name,
                target_user=target_user,
                target_role=target_role,
            ),
        )

    if _is_admin_role(target_role) and not _is_owner_role(target_role) and not can_assign_admin_roles:
        return (
            None,
            None,
            None,
            _deny_assignment(
                request, org,
                "admin_role_assignment_permission_required",
                "`org.admin.assign` icazəsi olmadan admin səviyyəli rol təyin etmək olmaz.",
                action_name=action_name,
                target_user=target_user,
                target_role=target_role,
            ),
        )

    if not is_superadmin:
        is_requested_for_org = _pending_student_request_queryset(
            user=target_user,
            organization=org,
            statuses=[StudentOrganizationRequestStatus.PENDING],
        ).exists()
        if not is_requested_for_org:
            requested_org = target_profile.requested_organization
            requested_name = _normalized_org_name(target_profile.requested_organization_name)
            is_requested_for_org = (requested_org is not None and requested_org == org) or (
                requested_org is None and requested_name and requested_name == _normalized_org_name(org.name)
            )
        if not is_requested_for_org:
            signup_mismatch_message = pgettext_lazy(
                "accounts.role_assignment.message",
                "user_did_not_select_this_org_on_signup",
            )
            if _wants_json_response(request) or request.POST.get("action") == "prepare_operation":
                return (
                    None,
                    None,
                    None,
                    _deny_assignment(
                        request, org,
                        "user_did_not_select_this_org_on_signup",
                        signup_mismatch_message,
                        action_name=action_name,
                        target_user=target_user,
                        target_role=target_role,
                    ),
                )
            create_audit_log(
                user=request.user,
                organization=org,
                action="update",
                resource_type="user",
                resource_id=target_user.id,
                resource_repr=target_user.username,
                old_values=None,
                new_values=_build_role_assignment_audit_values(
                    request, org,
                    status="denied",
                    action_name=action_name,
                    target_role=target_role,
                    target_user=target_user,
                    reason_code="user_did_not_select_this_org_on_signup",
                    extra={
                        "requested_membership_id": request.POST.get("membership_id"),
                        "requested_user_id": request.POST.get("user_id"),
                        "requested_role_id": request.POST.get("role_id"),
                        "reason": str(signup_mismatch_message),
                    },
                ),
                reason=str(signup_mismatch_message),
                request=request,
            )
            messages.error(request, signup_mismatch_message)
            return None, None, None, redirect(next_url)

    existing_membership = (
        Membership.objects.filter(user=target_user, organization=org)
        .select_related("role", "organization", "user")
        .first()
    )
    if existing_membership is not None:
        denied_response = _enforce_role_change_guards(
            request, org,
            is_superadmin=is_superadmin,
            actor_primary_level=actor_primary_level,
            can_assign_owner_roles=can_assign_owner_roles,
            can_assign_admin_roles=can_assign_admin_roles,
            action_name=action_name,
            target_membership=existing_membership,
            target_role=target_role,
        )
        if denied_response:
            return None, None, None, denied_response

    return target_user, target_profile, existing_membership, None
