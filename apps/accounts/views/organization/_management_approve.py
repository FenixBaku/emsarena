"""
Approve/reject membership request actions for student organization management.
"""

from django.db import transaction
from django.utils import timezone

from apps.notifications.models import StudentOrganizationRequest, StudentOrganizationRequestStatus
from core.constants import OrganizationType

from ...models import ProfileRole, UserProfile
from .._helpers import (
    STUDENT_PENDING_INVITE_TITLE,
    _close_other_pending_student_requests,
    _normalized_org_name,
    _pending_student_request_queryset,
    _set_student_org_request_status,
    _sync_profile_pending_request_snapshot,
)


def _load_pending_request_for_user(org, target_user, *, include_auto_closed=False):
    statuses = [StudentOrganizationRequestStatus.PENDING]
    if include_auto_closed:
        statuses.append(StudentOrganizationRequestStatus.AUTO_CLOSED)
    return (
        _pending_student_request_queryset(
            user=target_user,
            organization=org,
            statuses=statuses,
        )
        .order_by("-created_at")
        .first()
    )


def _approve_requested_profile(
    request,
    org,
    *,
    is_superadmin,
    user_level,
    student_role,
    target_profile,
):
    from apps.organizations.models import Membership
    from apps.organizations.services import create_audit_log

    target_user = target_profile.user
    target_request = _load_pending_request_for_user(org, target_user)

    if target_request is None:
        requested_org = target_profile.requested_organization
        requested_name = _normalized_org_name(target_profile.requested_organization_name)
        is_requested_for_org = (requested_org is not None and requested_org == org) or (
            requested_org is None and requested_name and requested_name == _normalized_org_name(org.name)
        )
        if not is_requested_for_org:
            return False, "İstifadəçi bu təşkilatı seçməyib."
        target_request = StudentOrganizationRequest.objects.create(
            user=target_user,
            organization=org,
            message=(target_profile.requested_organization_message or "").strip(),
            status=StudentOrganizationRequestStatus.PENDING,
        )

    if target_profile.organization and target_profile.organization != org:
        _set_student_org_request_status(
            request_obj=target_request,
            status=StudentOrganizationRequestStatus.AUTO_CLOSED,
            note=f"İstifadəçi artıq {target_profile.organization.name} təşkilatının üzvüdür.",
            responded_by=request.user,
        )
        _sync_profile_pending_request_snapshot(target_profile)
        return False, "İstifadəçi başqa təşkilata bağlıdır."

    if Membership.objects.filter(
        user=target_user,
        organization=org,
        is_active=False,
        title=STUDENT_PENDING_INVITE_TITLE,
    ).exists():
        return False, "Bu istifadəçi üçün dəvət göndərilib, əvvəlcə istifadəçi qəbul etməlidir."

    if student_role is None:
        return False, "Bu təşkilat üçün tələbə rolu tapılmadı."

    target_membership = (
        Membership.objects.filter(user=target_user, organization=org)
        .select_related("role")
        .order_by("-is_active", "-is_primary", "-role__level")
        .first()
    )
    if target_membership and not is_superadmin and target_membership.role.level >= user_level:
        return False, "Yalnız öz səviyyənizdən aşağı istifadəçiləri idarə edə bilərsiniz."

    with transaction.atomic():
        if target_membership:
            old_role = target_membership.role.name
            target_membership.role = student_role
            target_membership.assigned_by = request.user
            target_membership.is_active = True
            target_membership.is_primary = True
            target_membership.title = ""
            target_membership.save(
                update_fields=[
                    "role",
                    "assigned_by",
                    "is_active",
                    "is_primary",
                    "title",
                    "updated_at",
                ]
            )
        else:
            old_role = ""
            target_membership = Membership.objects.create(
                user=target_user,
                organization=org,
                role=student_role,
                assigned_by=request.user,
                is_primary=True,
                is_active=True,
                title="",
            )

        target_profile.organization = org
        target_profile.organization_type = org.org_type
        target_profile.role = ProfileRole.STUDENT
        target_profile.requested_organization = org
        target_profile.requested_organization_name = org.name
        target_profile.requested_organization_message = ""
        target_profile.student_university_name = org.name
        target_profile.student_school_identifier = (
            org.organization_identifier or org.license_identifier or ""
            if org.org_type == OrganizationType.SCHOOL
            else ""
        )
        target_profile.save(
            update_fields=[
                "organization",
                "organization_type",
                "role",
                "requested_organization",
                "requested_organization_name",
                "requested_organization_message",
                "student_university_name",
                "student_school_identifier",
                "updated_at",
            ]
        )

        _set_student_org_request_status(
            request_obj=target_request,
            status=StudentOrganizationRequestStatus.APPROVED,
            note="Təşkilat tərəfindən qəbul edildi.",
            responded_by=request.user,
        )
        now = timezone.now()
        _pending_student_request_queryset(
            user=target_user,
            organization=org,
            statuses=[StudentOrganizationRequestStatus.PENDING],
        ).exclude(id=target_request.id).update(
            status=StudentOrganizationRequestStatus.AUTO_CLOSED,
            resolution_note="Eyni təşkilat üzrə əvvəlki müraciət avtomatik bağlandı.",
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
        resource_id=target_membership.id,
        resource_repr=str(target_membership),
        old_values={"role": old_role} if old_role else None,
        new_values={
            "role": student_role.name,
            "attached_user": target_user.username,
            "action": "approve_requested_student",
        },
        request=request,
    )

    return True, ""


def _reject_requested_profile(request, org, *, target_profile):
    target_request = _load_pending_request_for_user(org, 
        target_profile.user,
        include_auto_closed=True,
    )
    if target_request is None:
        requested_org = target_profile.requested_organization
        requested_name = _normalized_org_name(target_profile.requested_organization_name)
        is_requested_for_org = (requested_org is not None and requested_org == org) or (
            requested_org is None and requested_name and requested_name == _normalized_org_name(org.name)
        )
        if not is_requested_for_org:
            return False, "İstifadəçi bu təşkilata müraciət etməyib."

        target_profile.requested_organization = None
        target_profile.requested_organization_name = ""
        target_profile.requested_organization_message = ""
        target_profile.save(
            update_fields=[
                "requested_organization",
                "requested_organization_name",
                "requested_organization_message",
                "updated_at",
            ]
        )
        return True, ""

    _set_student_org_request_status(
        request_obj=target_request,
        status=StudentOrganizationRequestStatus.REJECTED,
        note="Müraciət təşkilat tərəfindən silindi.",
        responded_by=request.user,
    )
    _sync_profile_pending_request_snapshot(target_profile)
    return True, ""
