"""
Organization-scoped role assignment view with strict RBAC enforcement.
"""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import pgettext_lazy

from apps.notifications.models import StudentOrganizationRequestStatus
from apps.organizations.models import Membership

from ...models import UserProfile
from ._denial import (
    _build_operation_token,
    _build_role_assignment_audit_values,
    _deny_assignment,
    _validate_operation_token,
    _wants_json_response,
)
from ._role_checks import _is_admin_role, _is_owner_role, _owner_membership_queryset, _parse_uuid
from .._helpers import (
    ROLE_ASSIGNMENT_OPERATION_TOKEN_MAX_AGE_SECONDS,
    _append_query_params,
    _close_other_pending_student_requests,
    _collect_actor_permissions,
    _ensure_profile_admin_membership,
    _get_active_organization,
    _is_superadmin_user,
    _map_org_role_to_profile_role,
    _normalized_org_name,
    _pending_student_request_queryset,
    _resolve_next_url,
)

User = get_user_model()

@login_required
def role_assignment(request):
    """Organization-scoped role assignment UI with strict server-side permission checks."""
    from apps.organizations.models import Membership, Role
    from apps.organizations.permissions import has_permission
    from apps.organizations.services import create_audit_log, get_user_org_role_level

    org = _get_active_organization(request)
    if not org:
        messages.error(request, pgettext_lazy("accounts.role_assignment.message", "active_organization_not_found"))
        return redirect("accounts:profile")

    _ensure_profile_admin_membership(request.user, org)

    is_superadmin = _is_superadmin_user(request.user)
    actor_memberships = Membership.objects.filter(user=request.user, organization=org, is_active=True).select_related(
        "role"
    )
    actor_primary_membership = actor_memberships.order_by("-role__level").first()
    actor_primary_level = (
        999 if is_superadmin else (actor_primary_membership.role.level if actor_primary_membership else 0)
    )
    actor_permissions, _ = _collect_actor_permissions(request.user, org)
    actor_permission_list = list(actor_permissions)
    can_manage_members = (
        is_superadmin
        or has_permission(actor_permission_list, "role.assign")
        or has_permission(actor_permission_list, "org.manage_members")
    )
    can_assign_owner_roles = is_superadmin or has_permission(actor_permission_list, "org.owner.assign")
    can_assign_admin_roles = (
        is_superadmin or can_assign_owner_roles or has_permission(actor_permission_list, "org.admin.assign")
    )

    def _enforce_role_change_guards(*, action_name, target_membership, target_role):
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

    def _resolve_target_role(*, action_name, role_id):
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

    def _resolve_attach_target(*, action_name, target_role):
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
                action_name=action_name,
                target_membership=existing_membership,
                target_role=target_role,
            )
            if denied_response:
                return None, None, None, denied_response

        return target_user, target_profile, existing_membership, None

    def _resolve_update_target(*, action_name, target_role):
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
            action_name=action_name,
            target_membership=target_membership,
            target_role=target_role,
        )
        if denied_response:
            return None, denied_response

        return target_membership, None

    # Keep legacy minimum-level gate for accessing the assignment endpoint.
    # Actual assignment authorization is enforced by explicit permission checks below.
    if not is_superadmin and actor_primary_level < 50:
        messages.error(request, pgettext_lazy("accounts.role_assignment.message", "teacher_or_higher_only"))
        return redirect("accounts:profile")

    search = request.GET.get("q", request.GET.get("search", ""))
    unassigned_search = request.GET.get("unassigned_search", "")
    profile_section_url = _append_query_params(
        reverse("accounts:profile"),
        section="role-assignment",
        q=search,
        unassigned_search=unassigned_search,
        role_members_page=request.GET.get("role_members_page", ""),
        role_pending_page=request.GET.get("role_pending_page", ""),
    )

    if request.method != "POST":
        return redirect(profile_section_url)

    if request.method == "POST":
        action = request.POST.get("action", "update_member")
        next_url = _resolve_next_url(request, profile_section_url)
        requested_action = action
        role_id = request.POST.get("role_id")

        if action == "prepare_operation":
            requested_action = (request.POST.get("target_action") or "").strip()
            role_id = request.POST.get("new_role_id") or role_id

        if requested_action not in {"attach_user", "update_member"}:
            return _deny_assignment(request, org, "unknown_action", "Bilinməyən əməliyyat.", action_name=requested_action or action)

        if not is_superadmin and actor_primary_membership is None:
            return _deny_assignment(
                request, org,
                "actor_not_member_of_active_organization",
                "Aktiv təşkilatda üzvlük tapılmadı.",
                action_name=requested_action,
            )

        if not can_manage_members:
            return _deny_assignment(
                request, org,
                "missing_member_management_permission",
                "`role.assign` və ya `org.manage_members` icazəsi tələb olunur.",
                action_name=requested_action,
            )

        target_role, role_error = _resolve_target_role(action_name=requested_action, role_id=role_id)
        if role_error:
            return role_error

        target_membership = None
        target_user = None
        target_profile = None
        existing_membership = None

        if requested_action == "attach_user":
            target_user, target_profile, existing_membership, attach_error = _resolve_attach_target(
                action_name=requested_action,
                target_role=target_role,
            )
            if attach_error:
                return attach_error
        else:
            target_membership, membership_error = _resolve_update_target(
                action_name=requested_action,
                target_role=target_role,
            )
            if membership_error:
                return membership_error

        if action == "prepare_operation":
            operation_token = _build_operation_token(
                request, org,
                action_name=requested_action,
                target_role=target_role,
                target_membership=target_membership,
                target_user=target_user,
            )
            old_role_label = (
                target_membership.role.display_name
                if target_membership is not None
                else (existing_membership.role.display_name if existing_membership is not None else "Üzvlük yoxdur")
            )
            return JsonResponse(
                {
                    "success": True,
                    "operation_token": operation_token,
                    "expires_in_seconds": ROLE_ASSIGNMENT_OPERATION_TOKEN_MAX_AGE_SECONDS,
                    "action": requested_action,
                    "target": {
                        "organization_id": str(org.id),
                        "target_id": str(target_membership.id if target_membership is not None else target_user.id),
                        "old_role": old_role_label,
                        "new_role": target_role.display_name,
                    },
                }
            )

        token_error = _validate_operation_token(
            request, org,
            action_name=requested_action,
            target_role=target_role,
            target_membership=target_membership,
            target_user=target_user,
        )
        if token_error:
            return token_error

        if requested_action == "attach_user":
            attach_old_role = existing_membership.role if existing_membership is not None else None
            membership, created = Membership.objects.get_or_create(
                user=target_user,
                organization=org,
                defaults={
                    "role": target_role,
                    "assigned_by": request.user,
                    "is_primary": True,
                    "is_active": True,
                },
            )
            if not created:
                denied_response = _enforce_role_change_guards(
                    action_name=requested_action,
                    target_membership=membership,
                    target_role=target_role,
                )
                if denied_response:
                    return denied_response
                membership.role = target_role
                membership.assigned_by = request.user
                membership.is_active = True
                membership.save(update_fields=["role", "assigned_by", "is_active", "updated_at"])

            target_profile.organization = org
            target_profile.organization_type = org.org_type
            target_profile.role = _map_org_role_to_profile_role(target_role)
            target_profile.requested_organization = org
            target_profile.requested_organization_name = org.name
            target_profile.requested_organization_message = ""
            target_profile.save(
                update_fields=[
                    "organization",
                    "organization_type",
                    "role",
                    "requested_organization",
                    "requested_organization_name",
                    "requested_organization_message",
                    "updated_at",
                ]
            )

            now = timezone.now()
            _pending_student_request_queryset(
                user=target_user,
                organization=org,
                statuses=[StudentOrganizationRequestStatus.PENDING],
            ).update(
                status=StudentOrganizationRequestStatus.APPROVED,
                resolution_note="Təşkilat tərəfindən qəbul edildi.",
                responded_by=request.user,
                responded_at=now,
                updated_at=now,
            )
            _close_other_pending_student_requests(
                user=target_user,
                accepted_organization=org,
                responded_by=request.user,
            )

            create_audit_log(
                user=request.user,
                organization=org,
                action="update",
                resource_type="membership",
                resource_id=membership.id,
                resource_repr=str(membership),
                old_values={
                    "old_role_id": str(attach_old_role.id) if attach_old_role is not None else "",
                    "old_role_name": (attach_old_role.display_name if attach_old_role is not None else ""),
                },
                new_values=_build_role_assignment_audit_values(
                    request, org,
                    status="success",
                    action_name=requested_action,
                    target_role=target_role,
                    target_membership=membership,
                    target_user=target_user,
                    old_role=attach_old_role,
                    reason_code="",
                    extra={"attached_user": target_user.username},
                ),
                request=request,
            )

            success_message = f"Uğurla əlavə edildi: {target_user.username} → {target_role.display_name}."
            if _wants_json_response(request):
                return JsonResponse({"success": True, "message": success_message, "redirect_url": next_url})

            messages.success(request, success_message)
            return redirect(next_url)

        # Default action: update existing org membership
        old_role = target_membership.role
        target_membership.role = target_role
        target_membership.assigned_by = request.user
        target_membership.save(update_fields=["role", "assigned_by", "updated_at"])

        target_profile, _ = UserProfile.objects.get_or_create(user=target_membership.user)
        target_profile.role = _map_org_role_to_profile_role(target_role)
        target_profile.organization = org
        target_profile.organization_type = org.org_type
        target_profile.requested_organization = org
        target_profile.requested_organization_name = org.name
        target_profile.requested_organization_message = ""
        target_profile.save(
            update_fields=[
                "role",
                "organization",
                "organization_type",
                "requested_organization",
                "requested_organization_name",
                "requested_organization_message",
                "updated_at",
            ]
        )

        now = timezone.now()
        _pending_student_request_queryset(
            user=target_membership.user,
            organization=org,
            statuses=[StudentOrganizationRequestStatus.PENDING],
        ).update(
            status=StudentOrganizationRequestStatus.APPROVED,
            resolution_note="Üzvlük aktiv olduğuna görə müraciət bağlandı.",
            responded_by=request.user,
            responded_at=now,
            updated_at=now,
        )
        _close_other_pending_student_requests(
            user=target_membership.user,
            accepted_organization=org,
            responded_by=request.user,
        )

        create_audit_log(
            user=request.user,
            organization=org,
            action="update",
            resource_type="membership",
            resource_id=target_membership.id,
            resource_repr=str(target_membership),
            old_values={
                "old_role_id": str(old_role.id) if old_role is not None else "",
                "old_role_name": (old_role.display_name if old_role is not None else ""),
            },
            new_values=_build_role_assignment_audit_values(
                request, org,
                status="success",
                action_name=requested_action,
                target_role=target_role,
                target_membership=target_membership,
                target_user=target_membership.user,
                old_role=old_role,
            ),
            request=request,
        )

        success_message = f"Uğurla yeniləndi: {target_membership.user.username} → {target_role.display_name}."
        if _wants_json_response(request):
            return JsonResponse({"success": True, "message": success_message, "redirect_url": next_url})

        messages.success(request, success_message)
        return redirect(next_url)

    return redirect(profile_section_url)
