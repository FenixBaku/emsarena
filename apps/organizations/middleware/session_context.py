"""
Helpers for request/session organization context state.
"""

from core.tenancy import TRUSTED_OWNER_CONTEXT_ATTR

ACTIVE_ORGANIZATION_SESSION_KEY = "active_organization"


def initialize_request_organization_context(request):
    request.organization = None
    request.blocked_organization = None
    request.org_memberships = []
    request.org_permissions = []
    request._all_org_memberships = []
    setattr(request, TRUSTED_OWNER_CONTEXT_ATTR, False)


def get_active_organization_slug(request):
    return request.session.get(ACTIVE_ORGANIZATION_SESSION_KEY)


def store_active_organization(request, organization):
    request.session[ACTIVE_ORGANIZATION_SESSION_KEY] = organization.slug


def clear_active_organization(request):
    request.session.pop(ACTIVE_ORGANIZATION_SESSION_KEY, None)


def set_resolved_organization(request, organization, *, memberships=None, trusted_owner=False):
    request.organization = organization
    request.org_memberships = list(memberships or [])
    setattr(request, TRUSTED_OWNER_CONTEXT_ATTR, bool(trusted_owner))


def clear_resolved_organization(request):
    request.organization = None
    request.org_memberships = []
    request.org_permissions = []
    setattr(request, TRUSTED_OWNER_CONTEXT_ATTR, False)


def mark_blocked_organization(request, organization):
    request.blocked_organization = organization


def set_all_memberships(request, memberships):
    request._all_org_memberships = list(memberships or [])


def sync_user_organization_context(request):
    user = getattr(request, "user", None)
    if hasattr(user, "set_active_organization_context"):
        user.set_active_organization_context(
            request.organization,
            memberships=request.org_memberships,
            permissions=request.org_permissions,
        )
