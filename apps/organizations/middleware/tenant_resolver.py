"""
Tenant resolution helpers for request middleware.

Organization resolution order
------------------------------
1. If ``active_organization`` is set in the session, load that org and verify
   the current user has an active membership (or is a super-admin).
   If the org is inactive or the user is no longer a member the
   slug is removed from the session and resolution continues.

2. If no session org is present, query the user's **active** memberships
   without first materializing anything.
   Exactly 1 active org  -> auto-select it and persist the slug to the
   session as a convenience.
   0 active orgs         -> leave ``request.organization = None``.
   2+ active orgs        -> leave ``request.organization = None``.
"""

from apps.organizations.services import is_tenant_accessible_organization

from .session_context import (
    clear_active_organization,
    clear_resolved_organization,
    get_active_organization_slug,
    mark_blocked_organization,
    set_all_memberships,
    set_resolved_organization,
    store_active_organization,
)


def fetch_active_memberships(user):
    """Return all active memberships for ``user`` across active organizations."""
    return list(
        user.memberships.filter(is_active=True, organization__is_active=True)
        .filter(organization__status="active")
        .select_related("organization", "role", "scope_unit")
        .order_by("-is_primary", "-role__level")
    )


def unique_orgs(memberships):
    """Return an ``{org_id: Organization}`` mapping from a membership list."""
    result = {}
    for membership in memberships:
        result.setdefault(membership.organization_id, membership.organization)
    return result


def build_org_permissions(memberships):
    permissions_set = set()
    for membership in memberships:
        role = getattr(membership, "role", None)
        role_permissions = getattr(role, "permissions", None) or []
        permissions_set.update(role_permissions)
        if getattr(role, "name", "") == "teacher":
            # Back-compat: older teacher roles may miss course.create.
            permissions_set.add("course.create")
    return list(permissions_set)


def resolve_request_organization(request):
    org_slug = get_active_organization_slug(request)
    if org_slug:
        _resolve_session_organization(request, org_slug)

    if request.organization is None and request.blocked_organization is None:
        active_memberships = fetch_active_memberships(request.user)
        unique_organizations = unique_orgs(active_memberships)

        if len(unique_organizations) == 1:
            organization = next(iter(unique_organizations.values()))
            set_resolved_organization(
                request,
                organization,
                memberships=[m for m in active_memberships if m.organization_id == organization.id],
            )
            store_active_organization(request, organization)

        set_all_memberships(request, active_memberships)
    else:
        set_all_memberships(request, fetch_active_memberships(request.user))

    finalize_resolved_organization(request)


def finalize_resolved_organization(request):
    if is_tenant_accessible_organization(request.organization):
        request.org_permissions = build_org_permissions(request.org_memberships)
        return

    if request.organization is not None:
        clear_resolved_organization(request)
        clear_active_organization(request)


def _resolve_session_organization(request, org_slug):
    memberships = list(
        request.user.memberships.filter(
            organization__slug=org_slug,
            organization__is_active=True,
            is_active=True,
        )
        .select_related("organization", "role", "scope_unit")
        .order_by("-is_primary", "-role__level")
    )

    if memberships:
        _apply_session_organization_candidate(request, memberships[0].organization, memberships=memberships)
        return

    if _is_superuser(request.user):
        from apps.organizations.models import Organization

        try:
            session_org = Organization.objects.get(slug=org_slug, is_active=True)
        except Organization.DoesNotExist:
            clear_active_organization(request)
            return

        _apply_session_organization_candidate(request, session_org, memberships=[])
        return

    from apps.organizations.models import Organization

    owner_org = Organization.objects.filter(
        slug=org_slug,
        is_active=True,
        owner=request.user,
    ).first()
    if owner_org is not None:
        _apply_session_organization_candidate(request, owner_org, memberships=[], trusted_owner=True)
    else:
        clear_active_organization(request)


def _apply_session_organization_candidate(request, organization, *, memberships, trusted_owner=False):
    if getattr(organization, "status", "") == "active":
        set_resolved_organization(request, organization, memberships=memberships, trusted_owner=trusted_owner)
    else:
        mark_blocked_organization(request, organization)


def _is_superuser(user):
    return getattr(user, "is_superuser", False) or getattr(user, "is_superadmin", False)
