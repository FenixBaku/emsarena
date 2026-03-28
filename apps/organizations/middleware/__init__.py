"""
Organization middleware orchestration.
"""

from core.rls import clear_rls_tenant, reset_rls_context, set_rls_bypass, set_rls_tenant, set_rls_user


class OrganizationMiddleware:
    """
    Middleware to set organization context on each request.
    Sets request.organization, request.org_memberships, and request.org_permissions.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from .session_context import initialize_request_organization_context, sync_user_organization_context
        from .tenant_resolver import resolve_request_organization

        initialize_request_organization_context(request)

        try:
            if not request.user.is_authenticated:
                return self.get_response(request)

            resolve_request_organization(request)
            sync_user_organization_context(request)
            self._apply_rls_context(request)

            return self.get_response(request)
        finally:
            # Prevent pooled DB connections from leaking tenant state.
            reset_rls_context(only_if_connection_open=True)

    @staticmethod
    def _apply_rls_context(request):
        # User-scoped policies also receive the authenticated user id.
        set_rls_user(request.user.pk)

        is_superuser = getattr(request.user, "is_superuser", False) or getattr(request.user, "is_superadmin", False)
        if is_superuser:
            set_rls_bypass(True)
            return

        set_rls_bypass(False)
        if request.organization is not None:
            set_rls_tenant(request.organization.pk)
        else:
            clear_rls_tenant()


__all__ = ["OrganizationMiddleware"]
