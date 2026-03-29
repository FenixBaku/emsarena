"""
Shared constants and small utilities used by multiple service sub-modules.
"""

from django.utils.translation import pgettext

from apps.notifications.models import MembershipRequestRoleType

STUDENT_PENDING_INVITE_TITLE = "__student_pending_invite__"

MEMBERSHIP_REQUEST_ROLE_LABELS = {
    MembershipRequestRoleType.STUDENT: "Student",
    MembershipRequestRoleType.TEACHER: "Teacher",
    MembershipRequestRoleType.STAFF: "Staff",
}


def get_membership_request_role_label(role_type: str) -> str:
    return pgettext(
        "membership_request.role",
        MEMBERSHIP_REQUEST_ROLE_LABELS.get(role_type, "Member"),
    )


def _display_name(user) -> str:
    return (user.get_full_name() or getattr(user, "username", "") or str(user)).strip()
