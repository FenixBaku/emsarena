"""
Denial, audit-logging, and operation-token utilities for role assignment.

All functions accept ``request`` and ``org`` as explicit parameters
so they can live outside the ``role_assignment()`` closure.
"""

from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse

from .._helpers import (
    ROLE_ASSIGNMENT_OPERATION_TOKEN_MAX_AGE_SECONDS,
    ROLE_ASSIGNMENT_OPERATION_TOKEN_SALT,
)


def _wants_json_response(request):
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return True
    accepted = request.headers.get("Accept", "")
    return "application/json" in accepted.lower()


def _resolve_request_id(request):
    raw_request_id = (
        getattr(request, "request_id", None)
        or request.META.get("HTTP_X_REQUEST_ID")
        or request.META.get("HTTP_X_CORRELATION_ID")
    )
    return str(raw_request_id).strip() if raw_request_id else ""


def _build_role_assignment_audit_values(
    request,
    org,
    *,
    status,
    action_name,
    target_role=None,
    target_membership=None,
    target_user=None,
    old_role=None,
    reason_code="",
    extra=None,
):
    resolved_target_user = target_user or (target_membership.user if target_membership is not None else None)
    resolved_old_role = old_role or (target_membership.role if target_membership is not None else None)

    values = {
        "status": status,
        "action_type": action_name or request.POST.get("action", ""),
        "actor_user_id": str(request.user.id),
        "org_id": str(org.id),
        "target_user_id": str(resolved_target_user.id) if resolved_target_user is not None else "",
        "membership_id": str(target_membership.id) if target_membership is not None else "",
        "old_role_id": str(resolved_old_role.id) if resolved_old_role is not None else "",
        "old_role_name": (resolved_old_role.display_name if resolved_old_role is not None else ""),
        "new_role_id": str(target_role.id) if target_role is not None else "",
        "new_role_name": (target_role.display_name if target_role is not None else ""),
        "reason_code": reason_code or "",
        "request_id": _resolve_request_id(request),
    }
    if extra:
        values.update(extra)
    return values


def _deny_assignment(
    request,
    org,
    reason_code,
    reason_message,
    *,
    status=403,
    action_name=None,
    target_membership=None,
    target_user=None,
    target_role=None,
    extra=None,
    force_json=False,
):
    from apps.organizations.services import create_audit_log

    resource_type = "role_assignment"
    resource_id = ""
    resource_repr = action_name or (request.POST.get("action", "") if request.method == "POST" else "")

    if target_membership is not None:
        resource_type = "membership"
        resource_id = str(target_membership.id)
        resource_repr = str(target_membership)
    elif target_user is not None:
        resource_type = "user"
        resource_id = str(target_user.id)
        resource_repr = target_user.username

    denied_values = _build_role_assignment_audit_values(
        request,
        org,
        status="denied",
        action_name=action_name,
        target_role=target_role,
        target_membership=target_membership,
        target_user=target_user,
        old_role=(target_membership.role if target_membership is not None else None),
        reason_code=reason_code,
        extra={
            "action": action_name or request.POST.get("action", ""),
            "active_organization_id": str(org.id),
            "requested_membership_id": request.POST.get("membership_id"),
            "requested_user_id": request.POST.get("user_id"),
            "requested_role_id": request.POST.get("role_id"),
            "reason": reason_message,
        },
    )
    if target_role is not None:
        denied_values["requested_role_name"] = target_role.name
        denied_values["requested_role_level"] = target_role.level
    if extra:
        denied_values.update(extra)

    create_audit_log(
        user=request.user,
        organization=org,
        action="update",
        resource_type=resource_type,
        resource_id=resource_id,
        resource_repr=resource_repr,
        old_values=None,
        new_values=denied_values,
        reason=reason_message,
        request=request,
    )

    if force_json or _wants_json_response(request):
        payload = {
            "success": False,
            "reason_code": reason_code,
            "message": reason_message,
        }
        if extra:
            payload["details"] = extra
        return JsonResponse(payload, status=status)

    if status == 403:
        return HttpResponseForbidden(reason_message)
    return HttpResponse(reason_message, status=status)


def _validate_operation_token(request, org, *, action_name, target_role, target_membership=None, target_user=None):
    raw_token = (request.POST.get("operation_token") or "").strip()
    if not raw_token:
        return None

    try:
        operation_signer = TimestampSigner(salt=ROLE_ASSIGNMENT_OPERATION_TOKEN_SALT)
        payload = operation_signer.unsign_object(
            raw_token,
            max_age=ROLE_ASSIGNMENT_OPERATION_TOKEN_MAX_AGE_SECONDS,
        )
    except SignatureExpired:
        return _deny_assignment(
            request, org,
            "operation_token_expired",
            "Əməliyyat tokeninin vaxtı bitib. Yenidən təsdiqləyin.",
            status=409,
            action_name=action_name,
            target_membership=target_membership,
            target_user=target_user,
            target_role=target_role,
        )
    except BadSignature:
        return _deny_assignment(
            request, org,
            "operation_token_invalid",
            "Əməliyyat tokeni etibarsızdır.",
            action_name=action_name,
            target_membership=target_membership,
            target_user=target_user,
            target_role=target_role,
        )

    expected_target_id = str(target_membership.id if target_membership is not None else target_user.id)
    if (
        str(payload.get("actor_user_id")) != str(request.user.id)
        or str(payload.get("organization_id")) != str(org.id)
        or str(payload.get("target_action")) != str(action_name)
        or str(payload.get("target_id")) != expected_target_id
        or str(payload.get("role_id")) != str(target_role.id)
    ):
        return _deny_assignment(
            request, org,
            "operation_token_mismatch",
            "Təsdiq tokeni seçilmiş əməliyyatla uyğun gəlmir.",
            action_name=action_name,
            target_membership=target_membership,
            target_user=target_user,
            target_role=target_role,
        )

    return None


def _build_operation_token(request, org, *, action_name, target_role, target_membership=None, target_user=None):
    if target_membership is None and target_user is None:
        return None

    target_id = str(target_membership.id if target_membership is not None else target_user.id)
    payload = {
        "actor_user_id": str(request.user.id),
        "organization_id": str(org.id),
        "target_action": action_name,
        "target_id": target_id,
        "role_id": str(target_role.id),
    }
    operation_signer = TimestampSigner(salt=ROLE_ASSIGNMENT_OPERATION_TOKEN_SALT)
    return operation_signer.sign_object(payload)
