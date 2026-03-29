"""
Read-only notification queries and profile state builders.
"""

from django.db.models import Q
from django.utils import timezone

from apps.accounts.models import ProfileRole
from apps.accounts.policies.roles import map_org_role_to_profile_role
from apps.notifications.models import (
    InAppNotification,
    MembershipRequestRoleType,
    StudentOrganizationRequest,
    StudentOrganizationRequestStatus,
)
from apps.organizations.models import Membership

from ._helpers import (
    STUDENT_PENDING_INVITE_TITLE,
    get_membership_request_role_label,
)


def get_user_notifications(*, user, filter_by: str = "all", notification_type: str = "", search_query: str = ""):
    """
    Return a QuerySet of non-deleted notifications for *user*, ordered
    newest-first.

    Args:
        user: The recipient user.
        filter_by: ``"all"`` | ``"unread"`` | ``"read"``
        notification_type: Optional ``NotificationType`` value to narrow results.
        search_query: Optional search term matched against notification title/message.
    """
    qs = InAppNotification.objects.filter(
        recipient=user,
        deleted_at__isnull=True,
    ).order_by("-created_at")

    if filter_by == "unread":
        qs = qs.filter(is_read=False)
    elif filter_by == "read":
        qs = qs.filter(is_read=True)

    if notification_type:
        qs = qs.filter(notification_type=notification_type)

    normalized_search_query = " ".join(str(search_query or "").split()).strip()
    if normalized_search_query:
        qs = qs.filter(Q(title__icontains=normalized_search_query) | Q(message__icontains=normalized_search_query))

    return qs


def get_unread_count(*, user) -> int:
    """Return the number of non-deleted unread notifications for *user*."""
    return InAppNotification.objects.filter(
        recipient=user,
        deleted_at__isnull=True,
        is_read=False,
    ).count()


def build_profile_notification_state(*, user, profile):
    pending_student_invites = list(
        Membership.objects.filter(
            user=user,
            is_active=False,
            title=STUDENT_PENDING_INVITE_TITLE,
            organization__is_active=True,
            organization__status="active",
        )
        .select_related("organization", "assigned_by", "role")
        .order_by("organization__name")
    )
    for pending_invite in pending_student_invites:
        invite_role_name = getattr(getattr(pending_invite, "role", None), "name", "")
        if invite_role_name in {
            "teacher",
            "instructor",
            "professor",
            "associate_professor",
            "assistant_teacher",
            "assistant",
        }:
            pending_invite.role_label = get_membership_request_role_label(MembershipRequestRoleType.TEACHER)
        elif invite_role_name == "student":
            pending_invite.role_label = get_membership_request_role_label(MembershipRequestRoleType.STUDENT)
        else:
            pending_invite.role_label = get_membership_request_role_label(MembershipRequestRoleType.STAFF)
        pending_invite.role_label_lower = str(pending_invite.role_label).lower()

    pending_student_join_requests = []
    pending_student_join_org_name = ""
    pending_student_join_message = ""
    if profile.organization is None:
        pending_student_join_requests = list(
            StudentOrganizationRequest.objects.filter(
                user=user,
                status=StudentOrganizationRequestStatus.PENDING,
                organization__is_active=True,
                organization__status="active",
            )
            .select_related("organization")
            .order_by("-created_at")
        )

        for pending_request in pending_student_join_requests:
            pending_request.role_label = get_membership_request_role_label(pending_request.role_type)
            pending_request.role_label_lower = str(pending_request.role_label).lower()
            pending_request.can_cancel = True

        if pending_student_join_requests:
            latest_request = pending_student_join_requests[0]
            pending_student_join_org_name = latest_request.organization.name
            pending_student_join_message = (latest_request.message or "").strip()

    active_membership = None
    membership_profile_role = None
    if profile.organization:
        active_membership = (
            Membership.objects.filter(
                user=user,
                organization=profile.organization,
                is_active=True,
            )
            .select_related("role")
            .order_by("-is_primary", "-role__level")
            .first()
        )
        membership_profile_role = map_org_role_to_profile_role(getattr(active_membership, "role", None))

    student_can_leave_org = bool(
        profile.organization
        and getattr(profile.organization, "owner_id", None) != user.id
        and (
            membership_profile_role
            in {
                ProfileRole.STUDENT,
                ProfileRole.LEAD_STUDENT,
                ProfileRole.TEACHER,
                ProfileRole.ASSISTANT_TEACHER,
                ProfileRole.MEMBER,
                ProfileRole.HR,
            }
            or (
                active_membership is None
                and profile.role
                in {
                    ProfileRole.STUDENT,
                    ProfileRole.LEAD_STUDENT,
                    ProfileRole.TEACHER,
                    ProfileRole.ASSISTANT_TEACHER,
                    ProfileRole.MEMBER,
                    ProfileRole.HR,
                }
            )
        )
    )

    unread_count = len(pending_student_invites) + len(pending_student_join_requests)

    return {
        "pending_student_invites": pending_student_invites,
        "pending_student_join_requests": pending_student_join_requests,
        "pending_student_join_org_name": pending_student_join_org_name,
        "pending_student_join_message": pending_student_join_message,
        "student_can_leave_org": student_can_leave_org,
        "unread_count": unread_count,
    }
