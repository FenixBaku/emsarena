"""
Student organization management view.
"""

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from apps.notifications.models import (
    MembershipRequestRoleType,
    StudentOrganizationRequest,
    StudentOrganizationRequestStatus,
)

from ...models import ProfileRole, UserProfile
from ._management_approve import _approve_requested_profile, _reject_requested_profile
from ._management_invites import _invite_user_for_role, _revoke_sent_invite_for_user
from ._management_remove import _remove_org_member
from .._helpers import (
    STUDENT_ORG_MANAGEMENT_MIN_LEVEL,
    _build_student_org_management_section,
    _csv_to_int_set,
    _ensure_profile_admin_membership,
    _get_active_organization,
    _is_superadmin_user,
    _membership_request_role_label,
    _resolve_membership_role,
    _resolve_next_url,
    _set_student_org_request_status,
    _sync_profile_pending_request_snapshot,
)

User = get_user_model()


@login_required
def student_organization_management(request):
    """Manage student membership add/remove operations for high-level organization roles."""
    from apps.organizations.models import Membership
    from apps.organizations.services import create_audit_log, get_user_org_role_level

    org = _get_active_organization(request)
    if not org:
        messages.error(request, "Aktiv təşkilat tapılmadı.")
        return redirect("accounts:profile")

    _ensure_profile_admin_membership(request.user, org)

    is_superadmin = _is_superadmin_user(request.user)
    user_level = 999 if is_superadmin else get_user_org_role_level(request.user, org)
    if not is_superadmin and user_level < STUDENT_ORG_MANAGEMENT_MIN_LEVEL:
        messages.error(
            request,
            "Bu bölmədən istifadə üçün minimum HR, təşkilat admini və ya daha yüksək səlahiyyət tələb olunur.",
        )
        return redirect("accounts:profile")

    student_role = _resolve_membership_role(org, ProfileRole.STUDENT)

    if request.method == "POST":
        action = (request.POST.get("action") or "").strip().lower()
        next_url = _resolve_next_url(request, reverse("accounts:student_organization_management"))

        if action in {"approve_requested_student", "add_student"}:
            target_user_id = request.POST.get("user_id")
            target_profile = get_object_or_404(UserProfile.objects.select_related("user"), user_id=target_user_id)
            is_ok, error_message = _approve_requested_profile(
                request, org,
                is_superadmin=is_superadmin,
                user_level=user_level,
                student_role=student_role,
                target_profile=target_profile,
            )
            if not is_ok:
                messages.error(request, error_message)
                return redirect(next_url)
            messages.success(request, f"Uğurla əlavə edildi: {target_profile.user.username}.")
            return redirect(next_url)

        if action == "bulk_approve_requested_students":
            single_user_id = (request.POST.get("single_user_id") or "").strip()
            reject_user_id = (request.POST.get("reject_user_id") or "").strip()
            bulk_reject_mode = (request.POST.get("bulk_reject") or "").strip() == "1"
            selected_user_ids = _csv_to_int_set(request.POST.get("selected_user_ids"))
            is_single_approve = False
            is_single_reject = False
            if single_user_id.isdigit():
                selected_user_ids = {int(single_user_id)}
                is_single_approve = True
            elif reject_user_id.isdigit():
                selected_user_ids = {int(reject_user_id)}
                is_single_reject = True
            if not selected_user_ids:
                selected_user_ids = {
                    int(user_id) for user_id in request.POST.getlist("selected_pending_user_ids") if user_id.isdigit()
                }
            if not selected_user_ids:
                if bulk_reject_mode:
                    messages.error(request, "Silmək üçün ən azı bir tələbə seçin.")
                else:
                    messages.error(request, "Təsdiq üçün ən azı bir tələbə seçin.")
                return redirect(next_url)

            processed_count = 0
            failed_usernames = []
            pending_profiles = (
                UserProfile.objects.filter(user_id__in=selected_user_ids)
                .select_related("user", "requested_organization")
                .order_by("user__username")
            )
            for pending_profile in pending_profiles:
                if bulk_reject_mode or is_single_reject:
                    is_ok, _ = _reject_requested_profile(
                        request, org, target_profile=pending_profile,
                    )
                else:
                    is_ok, _ = _approve_requested_profile(
                        request, org,
                        is_superadmin=is_superadmin,
                        user_level=user_level,
                        student_role=student_role,
                        target_profile=pending_profile,
                    )
                if is_ok:
                    processed_count += 1
                else:
                    failed_usernames.append(pending_profile.user.username)

            if processed_count:
                if bulk_reject_mode or is_single_reject:
                    if is_single_reject and processed_count == 1:
                        messages.success(request, "Uğurla yeniləndi: tələbə müraciəti silindi.")
                    else:
                        messages.success(request, f"Uğurla yeniləndi: {processed_count} tələbənin müraciəti silindi.")
                else:
                    if is_single_approve and processed_count == 1:
                        messages.success(request, "Uğurla əlavə edildi: 1 tələbə əlavə edildi.")
                    else:
                        messages.success(request, f"Uğurla əlavə edildi: {processed_count} tələbə əlavə edildi.")
            if failed_usernames:
                messages.warning(
                    request,
                    "Bu istifadəçilər üçün əməliyyat tamamlanmadı: " + ", ".join(failed_usernames[:8]),
                )
            return redirect(next_url)

        if action in {"invite_student", "bulk_invite_students", "invite_teacher_staff", "bulk_invite_teacher_staff"}:
            invite_role_type = (
                (request.POST.get("invite_role_type") or MembershipRequestRoleType.STUDENT).strip().lower()
            )
            if invite_role_type not in {
                MembershipRequestRoleType.STUDENT,
                MembershipRequestRoleType.TEACHER,
                MembershipRequestRoleType.STAFF,
            }:
                invite_role_type = MembershipRequestRoleType.STUDENT
            invite_role_label = _membership_request_role_label(invite_role_type).lower()

            if action in {"invite_student", "invite_teacher_staff"}:
                single_user_id = (request.POST.get("user_id") or "").strip()
            else:
                single_user_id = (request.POST.get("single_invite_user_id") or "").strip()

            selected_user_ids = _csv_to_int_set(request.POST.get("selected_user_ids"))
            is_single_invite = False
            if single_user_id.isdigit():
                selected_user_ids = {int(single_user_id)}
                is_single_invite = True
            if not selected_user_ids:
                field_name = "selected_unassigned_user_ids"
                if invite_role_type == MembershipRequestRoleType.TEACHER:
                    field_name = "selected_unassigned_teacher_user_ids"
                elif invite_role_type == MembershipRequestRoleType.STAFF:
                    field_name = "selected_unassigned_staff_user_ids"
                selected_user_ids = {int(user_id) for user_id in request.POST.getlist(field_name) if user_id.isdigit()}
            if not selected_user_ids:
                messages.error(request, f"Dəvət göndərmək üçün ən azı bir {invite_role_label} seçin.")
                return redirect(next_url)

            processed_count = 0
            failed_usernames = []
            target_users = User.objects.filter(id__in=selected_user_ids, is_active=True).order_by("username")
            for target_user in target_users:
                is_ok, _ = _invite_user_for_role(
                    request, org, target_user=target_user, role_type=invite_role_type,
                )
                if is_ok:
                    processed_count += 1
                else:
                    failed_usernames.append(target_user.username)

            if processed_count:
                if is_single_invite and processed_count == 1:
                    messages.success(
                        request,
                        f"Uğurla əlavə edildi: {target_users.first().username} üçün dəvət göndərildi.",
                    )
                else:
                    messages.success(
                        request,
                        f"Uğurla əlavə edildi: {processed_count} {invite_role_label} istifadəçiyə dəvət göndərildi.",
                    )
            if failed_usernames:
                messages.warning(
                    request,
                    "Bu istifadəçilər üçün dəvət göndərilmədi: " + ", ".join(failed_usernames[:8]),
                )
            return redirect(next_url)

        if action in {"revoke_sent_invites", "revoke_teacher_staff_invites"}:
            revoke_role_type = (
                (request.POST.get("revoke_role_type") or MembershipRequestRoleType.STUDENT).strip().lower()
            )
            if revoke_role_type not in {
                MembershipRequestRoleType.STUDENT,
                MembershipRequestRoleType.TEACHER,
                MembershipRequestRoleType.STAFF,
            }:
                revoke_role_type = MembershipRequestRoleType.STUDENT
            single_revoke_user_id = (request.POST.get("single_revoke_user_id") or "").strip()
            selected_user_ids = _csv_to_int_set(request.POST.get("selected_user_ids"))
            is_single_revoke = False
            if single_revoke_user_id.isdigit():
                selected_user_ids = {int(single_revoke_user_id)}
                is_single_revoke = True
            if not selected_user_ids:
                field_name = "selected_sent_invite_user_ids"
                if revoke_role_type == MembershipRequestRoleType.TEACHER:
                    field_name = "selected_sent_teacher_invite_user_ids"
                elif revoke_role_type == MembershipRequestRoleType.STAFF:
                    field_name = "selected_sent_staff_invite_user_ids"
                selected_user_ids = {int(user_id) for user_id in request.POST.getlist(field_name) if user_id.isdigit()}
            if not selected_user_ids:
                messages.error(request, "Geri çəkmək üçün ən azı bir dəvət seçin.")
                return redirect(next_url)

            processed_count = 0
            failed_usernames = []
            target_users = User.objects.filter(id__in=selected_user_ids, is_active=True).order_by("username")
            for target_user in target_users:
                is_ok, _ = _revoke_sent_invite_for_user(
                    request, org, target_user=target_user, role_type=revoke_role_type,
                )
                if is_ok:
                    processed_count += 1
                else:
                    failed_usernames.append(target_user.username)

            if processed_count:
                if is_single_revoke and processed_count == 1:
                    messages.success(request, "Dəvət geri çəkildi.")
                else:
                    messages.success(request, f"{processed_count} dəvət geri çəkildi.")
            if failed_usernames:
                messages.warning(
                    request,
                    "Bu istifadəçilər üçün geri çəkmə tamamlanmadı: " + ", ".join(failed_usernames[:8]),
                )
            return redirect(next_url)

        if action in {"remove_student", "remove_org_member"}:
            target_user_id = request.POST.get("user_id")
            remove_reason = (request.POST.get("remove_reason") or "").strip()
            target_user = get_object_or_404(User, id=target_user_id, is_active=True)
            is_ok, error_message = _remove_org_member(
                request, org,
                is_superadmin=is_superadmin,
                user_level=user_level,
                target_user=target_user,
                remove_reason=remove_reason,
            )
            if not is_ok:
                messages.error(request, error_message)
                return redirect(next_url)
            messages.success(request, f"Uğurla uzaqlaşdırıldı: {target_user.username}.")
            return redirect(next_url)

        if action in {"approve_teacher_staff_request", "reject_teacher_staff_request"}:
            from apps.notifications.models import MembershipRequestRoleType as MRR

            request_id = (request.POST.get("request_id") or request.POST.get("ts_request_id") or "").strip()
            if not request_id.isdigit():
                messages.error(request, "Keçərsiz müraciət ID-si.")
                return redirect(next_url)

            ts_request = StudentOrganizationRequest.objects.filter(
                id=int(request_id),
                organization=org,
                status=StudentOrganizationRequestStatus.PENDING,
                role_type__in=[MRR.TEACHER, MRR.STAFF],
            ).first()
            if ts_request is None:
                messages.error(request, "Müraciət tapılmadı və ya artıq cavablandırılıb.")
                return redirect(next_url)

            if action == "approve_teacher_staff_request":
                with transaction.atomic():
                    target_profile, _ = UserProfile.objects.get_or_create(user=ts_request.user)
                    _set_student_org_request_status(
                        request_obj=ts_request,
                        status=StudentOrganizationRequestStatus.APPROVED,
                        note="Qəbul edildi.",
                        responded_by=request.user,
                    )
                    # Assign teacher/staff membership role
                    from apps.organizations.models import Membership  # noqa: F811

                    role_name = "teacher" if ts_request.role_type == MRR.TEACHER else "member"
                    role_obj = org.roles.filter(name=role_name, is_active=True).first()
                    if role_obj is None:
                        role_obj = org.roles.filter(is_active=True).order_by("level").first()
                    if role_obj:
                        Membership.objects.update_or_create(
                            user=ts_request.user,
                            organization=org,
                            defaults={
                                "role": role_obj,
                                "is_active": True,
                                "is_primary": not Membership.objects.filter(
                                    user=ts_request.user, is_active=True, is_primary=True
                                )
                                .exclude(organization=org)
                                .exists(),
                            },
                        )
                        target_profile.organization = org
                        target_profile.organization_type = org.org_type
                        target_profile.role = (
                            ProfileRole.TEACHER if ts_request.role_type == MRR.TEACHER else ProfileRole.MEMBER
                        )
                        target_profile.requested_organization = None
                        target_profile.requested_organization_name = ""
                        target_profile.save(
                            update_fields=[
                                "organization",
                                "organization_type",
                                "role",
                                "requested_organization",
                                "requested_organization_name",
                                "updated_at",
                            ]
                        )
                messages.success(
                    request,
                    f"{ts_request.user.get_full_name() or ts_request.user.username} qəbul edildi.",
                )
            else:
                target_profile, _ = UserProfile.objects.get_or_create(user=ts_request.user)
                _set_student_org_request_status(
                    request_obj=ts_request,
                    status=StudentOrganizationRequestStatus.REJECTED,
                    note="Müraciət rədd edildi.",
                    responded_by=request.user,
                )
                _sync_profile_pending_request_snapshot(target_profile)
                messages.success(
                    request,
                    f"{ts_request.user.get_full_name() or ts_request.user.username} müraciəti rədd edildi.",
                )
            return redirect(next_url)

        messages.error(request, "Naməlum əməliyyat.")
        return redirect(next_url)

    context = _build_student_org_management_section(
        request=request,
        organization=org,
        is_superadmin=is_superadmin,
        user_level=user_level,
    )
    return render(request, "accounts/student_organization_management.html", context)

