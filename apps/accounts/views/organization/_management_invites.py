"""
Invite and revoke actions for student organization management.
"""

from django.db import transaction
from django.utils import timezone

from apps.notifications.models import MembershipRequestRoleType, StudentOrganizationRequestStatus

from ...models import UserProfile
from .._helpers import (
    STUDENT_PENDING_INVITE_TITLE,
    _map_org_role_to_profile_role,
    _membership_request_role_label,
    _membership_request_role_type_for_profile_role,
    _pending_student_request_queryset,
    _profile_role_for_membership_request_type,
    _resolve_membership_role,
    _sync_profile_pending_request_snapshot,
)


def _invite_user_for_role(request, org, *, target_user, role_type):
    from apps.organizations.models import Membership
    from apps.organizations.services import create_audit_log

    target_profile, _ = UserProfile.objects.get_or_create(user=target_user)
    target_profile_role = _profile_role_for_membership_request_type(role_type)
    target_role_label = _membership_request_role_label(role_type).lower()
    membership_role = _resolve_membership_role(org, target_profile_role)

    if membership_role is None:
        return False, "Bu təşkilat üçün uyğun rol tapılmadı."

    if target_profile.organization and target_profile.organization != org:
        return False, "İstifadəçi başqa təşkilata bağlıdır."
    if target_profile.organization == org:
        return False, "İstifadəçi artıq bu təşkilatdadır."

    existing_invite = Membership.objects.filter(
        user=target_user,
        organization=org,
        is_active=False,
        title=STUDENT_PENDING_INVITE_TITLE,
    ).first()
    if existing_invite:
        return False, "Bu istifadəçi üçün artıq dəvət göndərilib."

    with transaction.atomic():
        invite_membership, _ = Membership.objects.update_or_create(
            user=target_user,
            organization=org,
            role=membership_role,
            scope_unit=None,
            defaults={
                "assigned_by": request.user,
                "is_primary": False,
                "is_active": False,
                "title": STUDENT_PENDING_INVITE_TITLE,
            },
        )

        target_profile.requested_organization = org
        target_profile.requested_organization_name = org.name
        target_profile.requested_organization_message = ""
        target_profile.save(
            update_fields=[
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
        ).filter(role_type=role_type).update(
            status=StudentOrganizationRequestStatus.AUTO_CLOSED,
            resolution_note="Təşkilat dəvəti göndərildiyi üçün müraciət bağlandı.",
            responded_by=request.user,
            responded_at=now,
            updated_at=now,
        )

    create_audit_log(
        user=request.user,
        organization=org,
        action="create",
        resource_type="membership_invite",
        resource_id=invite_membership.id,
        resource_repr=f"{target_user.username} pending invite",
        old_values=None,
        new_values={
            "action": f"invite_{target_role_label}",
            "invited_user": target_user.username,
            "role": membership_role.name,
        },
        request=request,
    )
    return True, ""


def _revoke_sent_invite_for_user(request, org, *, target_user, role_type=None):
    from apps.organizations.models import Membership
    from apps.organizations.services import create_audit_log

    target_profile, _ = UserProfile.objects.get_or_create(user=target_user)
    invite_queryset = Membership.objects.filter(
        user=target_user,
        organization=org,
        is_active=False,
        title=STUDENT_PENDING_INVITE_TITLE,
    ).select_related("role")
    if role_type is not None:
        target_profile_role = _profile_role_for_membership_request_type(role_type)
        invite_queryset = invite_queryset.filter(role=_resolve_membership_role(org, target_profile_role))
    invite_membership = invite_queryset.first()
    if invite_membership is None:
        return False, "Geri çəkiləcək aktiv dəvət tapılmadı."

    invite_id = str(invite_membership.id)
    mapped_role_type = role_type or _membership_request_role_type_for_profile_role(
        _map_org_role_to_profile_role(invite_membership.role)
    )
    with transaction.atomic():
        invite_membership.delete()
        now = timezone.now()
        _pending_student_request_queryset(
            user=target_user,
            organization=org,
            statuses=[StudentOrganizationRequestStatus.PENDING],
        ).filter(role_type=mapped_role_type).update(
            status=StudentOrganizationRequestStatus.CANCELLED,
            resolution_note="Təşkilat dəvəti geri çəkildiyi üçün müraciət ləğv edildi.",
            responded_by=request.user,
            responded_at=now,
            updated_at=now,
        )
        _sync_profile_pending_request_snapshot(target_profile)

    create_audit_log(
        user=request.user,
        organization=org,
        action="delete",
        resource_type="membership_invite",
        resource_id=invite_id,
        resource_repr=f"{target_user.username} invite revoked",
        old_values={"status": "pending"},
        new_values={"status": "revoked_by_org"},
        request=request,
    )
    return True, ""
