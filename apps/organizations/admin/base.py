"""Shared admin mixins for organization-domain models."""


class SuperadminBypassAdminMixin:
    """Allow platform superadmins to manage org models from Django admin."""

    @staticmethod
    def _is_platform_superadmin(user):
        return bool(user and user.is_authenticated and (user.is_superuser or getattr(user, "is_superadmin", False)))

    def has_module_permission(self, request):
        if self._is_platform_superadmin(request.user):
            return True
        return super().has_module_permission(request)

    def has_view_permission(self, request, obj=None):
        if self._is_platform_superadmin(request.user):
            return True
        return super().has_view_permission(request, obj=obj)

    def has_add_permission(self, request):
        if self._is_platform_superadmin(request.user):
            return True
        return super().has_add_permission(request)

    def has_change_permission(self, request, obj=None):
        if self._is_platform_superadmin(request.user):
            return True
        return super().has_change_permission(request, obj=obj)

    def has_delete_permission(self, request, obj=None):
        if self._is_platform_superadmin(request.user):
            return True
        return super().has_delete_permission(request, obj=obj)
