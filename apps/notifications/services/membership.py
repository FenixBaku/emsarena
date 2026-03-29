"""
Notifications for organization membership events: join requests, removals,
course enrolment, and group assignments.
"""

from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.urls import reverse

from apps.accounts.models import ProfileRole
from apps.notifications.models import (
    MembershipRequestRoleType,
    NotificationType,
    StudentOrganizationRequest,
    StudentOrganizationRequestStatus,
)
from apps.organizations.models import Membership

from ._helpers import _display_name, get_membership_request_role_label
from .crud import create_notification, create_notification_for_users

MEMBERSHIP_REQUEST_STATUS_TITLES = {
    StudentOrganizationRequestStatus.APPROVED: "Müraciətiniz təsdiqləndi",
    StudentOrganizationRequestStatus.REJECTED: "Müraciətiniz rədd edildi",
    StudentOrganizationRequestStatus.CANCELLED: "Müraciətiniz ləğv edildi",
    StudentOrganizationRequestStatus.AUTO_CLOSED: "Müraciətiniz bağlandı",
}


def notify_org_admins_of_new_request(*, request_obj: StudentOrganizationRequest) -> list:
    """
    Send a membership-request notification to organization owners/admins/HR.
    """
    UserModel = get_user_model()
    actor_name = _display_name(request_obj.user)
    role_label = get_membership_request_role_label(request_obj.role_type).lower()
    admin_user_ids = list(
        Membership.objects.filter(
            organization=request_obj.organization,
            is_active=True,
            role__name__in=["org_owner", "org_admin", "hr"],
        ).values_list("user_id", flat=True)
    )
    if request_obj.organization.owner_id and request_obj.organization.owner_id not in admin_user_ids:
        admin_user_ids.append(request_obj.organization.owner_id)

    if request_obj.role_type in {MembershipRequestRoleType.TEACHER, MembershipRequestRoleType.STAFF}:
        admin_user_ids.extend(
            UserModel.objects.filter(Q(is_superuser=True) | Q(profile__role=ProfileRole.SUPERADMIN)).values_list(
                "id", flat=True
            )
        )

    admin_user_ids = sorted({user_id for user_id in admin_user_ids if user_id and user_id != request_obj.user_id})

    if not admin_user_ids:
        return []

    return create_notification_for_users(
        recipients=UserModel.objects.filter(pk__in=admin_user_ids, is_active=True).distinct(),
        title=f"Yeni {role_label} müraciəti: {actor_name}",
        message=_membership_request_notification_message(request_obj),
        link=_membership_request_management_link(request_obj),
        notification_type=NotificationType.APPROVAL,
        metadata={
            "organization_id": request_obj.organization_id,
            "request_id": request_obj.id,
            "role_type": request_obj.role_type,
            "user_id": request_obj.user_id,
            "link_label": "Müraciəti aç və cavablandır",
            "organization_name": request_obj.organization.name,
            "applicant_name": request_obj.user.get_full_name() or request_obj.user.username,
            "applicant_username": request_obj.user.username,
            "applicant_email": request_obj.user.email,
        },
    )


def notify_membership_request_resolution(*, request_obj: StudentOrganizationRequest):
    """
    Notify the applicant when their membership request receives a response.
    """
    if request_obj.status not in MEMBERSHIP_REQUEST_STATUS_TITLES:
        return None

    if (
        request_obj.status == StudentOrganizationRequestStatus.CANCELLED
        and request_obj.responded_by_id == request_obj.user_id
    ):
        return None

    role_label = get_membership_request_role_label(request_obj.role_type).lower()
    status_title = MEMBERSHIP_REQUEST_STATUS_TITLES[request_obj.status]
    resolution_note = (request_obj.resolution_note or "").strip()
    message = f"{request_obj.organization.name} təşkilatına {role_label} müraciətiniz üzrə cavab əlavə olundu."
    if request_obj.status == StudentOrganizationRequestStatus.APPROVED:
        message = f"{request_obj.organization.name} təşkilatına {role_label} müraciətiniz qəbul edildi."
    elif request_obj.status == StudentOrganizationRequestStatus.REJECTED:
        message = f"{request_obj.organization.name} təşkilatına {role_label} müraciətiniz rədd edildi."
    elif request_obj.status == StudentOrganizationRequestStatus.AUTO_CLOSED:
        message = f"{request_obj.organization.name} təşkilatına {role_label} müraciətiniz avtomatik bağlandı."
    if resolution_note:
        message = f"{message} Qeyd: {resolution_note}"

    return create_notification(
        recipient=request_obj.user,
        title=status_title,
        message=message,
        link=f"{reverse('accounts:profile')}?{urlencode({'section': 'notifications'})}",
        notification_type=NotificationType.APPROVAL,
        metadata={
            "organization_id": request_obj.organization_id,
            "request_id": request_obj.id,
            "role_type": request_obj.role_type,
            "status": request_obj.status,
        },
    )


def notify_member_removed_from_organization(*, removed_user, organization, removed_by=None, reason: str = ""):
    """
    Notify a user that they were removed from an organization by an admin.
    """
    actor_name = _display_name(removed_by) if removed_by is not None else ""
    message = (
        f"Siz {organization.name} təşkilatından uzaqlaşdırıldınız. "
        'İstəsəniz profilinizdəki "Təşkilata qoşul" bölməsindən yenidən müraciət göndərə bilərsiniz.'
    )
    if actor_name:
        message = f"{message} Əməliyyatı icra edən: {actor_name}."
    if reason:
        message = f"{message} Səbəb: {reason.strip()}"

    return create_notification(
        recipient=removed_user,
        title="Təşkilatdan uzaqlaşdırıldınız",
        message=message,
        link=f"{reverse('accounts:profile')}?{urlencode({'section': 'student-organization-request'})}",
        notification_type=NotificationType.SYSTEM,
        metadata={
            "organization_id": getattr(organization, "id", None),
            "organization_name": getattr(organization, "name", ""),
            "removed_by_id": getattr(removed_by, "id", None),
            "link_label": "Təşkilata qoşul bölməsini aç",
            "removal_reason": reason.strip(),
        },
    )


def notify_course_membership_assigned(*, membership, created: bool, previous_group_name: str = ""):
    """
    Notify a student when they are added to a course or moved to a group.
    """
    role_name = getattr(membership, "role", "")
    if role_name != "student":
        return None

    course_title = getattr(getattr(membership, "course", None), "title", "")
    current_group_name = (membership.group_name or "").strip()
    previous_group_name = (previous_group_name or "").strip()

    if created:
        title = f"Yeni kurs təyin olundu: {course_title}"
        message = f"Siz {course_title} kursuna əlavə olundunuz."
        if current_group_name:
            message = f"{message} Qrup: {current_group_name}."
    elif current_group_name and current_group_name != previous_group_name:
        title = f"Kurs qrupu yeniləndi: {course_title}"
        message = f"{course_title} kursunda qrupunuz {current_group_name} olaraq yeniləndi."
    else:
        return None

    return create_notification(
        recipient=membership.user,
        title=title,
        message=message,
        link=reverse("courses:course_dashboard", args=[membership.course_id]),
        notification_type=NotificationType.COURSE,
        metadata={
            "course_id": membership.course_id,
            "organization_id": getattr(membership.course, "organization_id", None),
            "group_name": current_group_name,
        },
    )


def notify_group_assignment(*, group, student_ids=None, teacher_ids=None) -> list:
    """
    Notify newly assigned students/teachers about a student-group assignment.
    """
    UserModel = get_user_model()
    notifications = []
    student_ids = sorted({int(user_id) for user_id in (student_ids or [])})
    teacher_ids = sorted({int(user_id) for user_id in (teacher_ids or [])})

    if student_ids:
        notifications.extend(
            create_notification_for_users(
                recipients=UserModel.objects.filter(pk__in=student_ids, is_active=True),
                title=f"Qrupa əlavə olundunuz: {group.name}",
                message=f"Siz {group.name} qrupuna əlavə olundunuz.",
                link=f"{reverse('accounts:profile')}?{urlencode({'section': 'profile-info'})}",
                notification_type=NotificationType.COURSE,
                metadata={"group_id": group.id, "organization_id": group.organization_id},
            )
        )

    if teacher_ids:
        notifications.extend(
            create_notification_for_users(
                recipients=UserModel.objects.filter(pk__in=teacher_ids, is_active=True),
                title=f"Yeni qrup təyin olundu: {group.name}",
                message=f"{group.name} qrupu sizə təyin olundu və artıq idarə edə bilərsiniz.",
                link=reverse("exams:teacher_group_list"),
                notification_type=NotificationType.COURSE,
                metadata={"group_id": group.id, "organization_id": group.organization_id},
            )
        )

    return notifications


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _membership_request_management_link(request_obj: StudentOrganizationRequest) -> str:
    profile_query = {
        "section": "student-organization-management",
        "management_view": "students",
        "student_tab": "pending",
        "highlight_request": request_obj.id,
    }

    if request_obj.role_type == MembershipRequestRoleType.TEACHER:
        profile_query.update(
            {
                "management_view": "teachers",
                "teacher_tab": "requests",
            }
        )
        profile_query.pop("student_tab", None)
    elif request_obj.role_type == MembershipRequestRoleType.STAFF:
        profile_query.update(
            {
                "management_view": "staff",
                "staff_tab": "requests",
            }
        )
        profile_query.pop("student_tab", None)

    next_url = f"{reverse('accounts:profile')}?{urlencode(profile_query)}"
    return f"{reverse('organizations:switch', kwargs={'slug': request_obj.organization.slug})}?{urlencode({'next': next_url})}"


def _membership_request_notification_message(request_obj: StudentOrganizationRequest) -> str:
    profile = getattr(request_obj.user, "profile", None)
    role_label = get_membership_request_role_label(request_obj.role_type)
    full_name = (request_obj.user.get_full_name() or "").strip() or request_obj.user.username
    lines = [
        f"Təşkilat: {request_obj.organization.name}",
        f"Ad soyad: {full_name}",
        f"Username: @{request_obj.user.username}",
        f"Email: {request_obj.user.email}",
        f"Müraciət növü: {role_label}",
    ]

    if profile is not None:
        department = (getattr(profile, "department", "") or "").strip()
        staff_position = (getattr(profile, "staff_position", "") or "").strip()
        student_specialization = (getattr(profile, "student_specialization", "") or "").strip()
        student_group_number = (getattr(profile, "student_group_number", "") or "").strip()

        if department:
            lines.append(f"Kafedra / Departament: {department}")
        if staff_position:
            lines.append(f"Vəzifə: {staff_position}")
        if request_obj.role_type == MembershipRequestRoleType.STUDENT and student_specialization:
            lines.append(f"İxtisas / Fakültə: {student_specialization}")
        if request_obj.role_type == MembershipRequestRoleType.STUDENT and student_group_number:
            lines.append(f"Qrup / Sinif: {student_group_number}")

    if request_obj.message:
        lines.append(f"Müraciət mesajı: {request_obj.message}")

    return "\n".join(lines)
