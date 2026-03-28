"""Organization-scoped query and audit services."""

from uuid import UUID

from django.contrib.auth import get_user_model
from django.db.models import QuerySet

from core.utils import get_client_ip

from .role_sync import _candidate_membership_role_names

User = get_user_model()


def is_tenant_accessible_organization(organization) -> bool:
    """Return whether an organization may be used as an active tenant context."""
    return bool(
        organization and getattr(organization, "is_active", False) and getattr(organization, "status", "") == "active"
    )


def organization_user_queryset(organization, queryset=None):
    """Return active users who belong to ``organization``."""
    base_queryset = queryset if queryset is not None else User.objects.all()
    if not is_tenant_accessible_organization(organization):
        return base_queryset.none()

    return base_queryset.filter(
        memberships__organization=organization,
        memberships__organization__is_active=True,
        memberships__organization__status="active",
        memberships__is_active=True,
    ).distinct()


def organization_role_user_queryset(organization, role_names, queryset=None):
    """Return active organization users whose memberships match ``role_names``."""
    base_queryset = organization_user_queryset(organization, queryset=queryset)
    candidate_role_names = _candidate_membership_role_names(role_names)
    if not candidate_role_names:
        return base_queryset.none()

    return base_queryset.filter(
        memberships__organization=organization,
        memberships__organization__is_active=True,
        memberships__is_active=True,
        memberships__role__name__in=candidate_role_names,
    ).distinct()


def tenant_filter(queryset: QuerySet, organization, field_name="organization"):
    """
    Filter a queryset to only include objects belonging to the given organization.
    Returns empty queryset if organization is None.
    """
    if not is_tenant_accessible_organization(organization):
        return queryset.none()
    return queryset.filter(**{field_name: organization})


def get_org_members(organization):
    """Get all active memberships for an organization."""
    from apps.organizations.models import Membership

    if not is_tenant_accessible_organization(organization):
        return Membership.objects.none()

    return (
        Membership.objects.filter(
            organization=organization,
            organization__is_active=True,
            organization__status="active",
            is_active=True,
            user__is_active=True,
        )
        .select_related("user", "role", "organization")
        .order_by("user__username", "-role__level", "id")
    )


def get_org_roles(organization):
    """Get all active roles for an organization."""
    if not is_tenant_accessible_organization(organization):
        return []

    from apps.organizations.models import Role

    return Role.objects.filter(organization=organization, is_active=True).order_by("-level")


def create_audit_log(
    user,
    organization,
    action,
    resource_type="",
    resource_id="",
    resource_repr="",
    old_values=None,
    new_values=None,
    reason="",
    request=None,
):
    """Create an audit log entry."""
    from apps.audit.models import AuditLog

    request_id = None
    if request:
        raw_request_id = (
            getattr(request, "request_id", None)
            or request.META.get("HTTP_X_REQUEST_ID")
            or request.META.get("HTTP_X_CORRELATION_ID")
        )
        if raw_request_id:
            try:
                request_id = UUID(str(raw_request_id))
            except (TypeError, ValueError, AttributeError):
                request_id = None

    kwargs = {
        "user": user,
        "organization": organization,
        "action": action,
        "resource_type": resource_type,
        "resource_id": str(resource_id or ""),
        "resource_repr": resource_repr,
        "old_values": old_values,
        "new_values": new_values,
        "reason": reason,
        "request_id": request_id,
    }
    if request:
        kwargs["ip_address"] = get_client_ip(request)
        kwargs["user_agent"] = request.META.get("HTTP_USER_AGENT", "")[:500]

    return AuditLog.objects.create(**kwargs)
