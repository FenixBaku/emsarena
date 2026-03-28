"""
User model patching for the accounts RBAC package.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model

from apps.accounts.models import ProfileRole

from .definitions import ROLE_PROPERTY_BINDINGS
from .permissions import (
    _can_assign_role,
    _clear_active_organization_context,
    _get_active_organization,
    _get_all_roles,
    _get_profile_safe,
    _has_role,
    _highest_role_level,
    _is_admin_level,
    _is_moderator_or_above,
    _is_teacher_or_above,
    _is_top_admin,
    _set_active_organization_context,
)


def _superadmin_property(self):
    return bool(
        self.is_superuser or getattr(_get_profile_safe(self), "role", None) == ProfileRole.SUPERADMIN
    )


def attach_role_helpers(user_model=None):
    user_model = user_model or get_user_model()
    if getattr(user_model, "_accounts_roles_attached", False):
        return user_model

    user_model.add_to_class("set_active_organization_context", _set_active_organization_context)
    user_model.add_to_class("clear_active_organization_context", _clear_active_organization_context)
    user_model.add_to_class("get_active_organization", _get_active_organization)
    user_model.add_to_class("active_organization", property(_get_active_organization))

    for property_name, role_name in ROLE_PROPERTY_BINDINGS:
        user_model.add_to_class(
            property_name,
            property(lambda self, role_name=role_name: _has_role(self, role_name)),
        )

    user_model.add_to_class("is_superadmin", property(_superadmin_property))
    user_model.add_to_class("is_teacher_or_above", property(_is_teacher_or_above))
    user_model.add_to_class("is_moderator_or_above", property(_is_moderator_or_above))
    user_model.add_to_class("is_admin_level", property(_is_admin_level))
    user_model.add_to_class("is_top_admin", property(_is_top_admin))

    user_model.add_to_class("get_all_roles", _get_all_roles)
    user_model.add_to_class("_get_all_roles", _get_all_roles)
    user_model.add_to_class("_highest_role_level", _highest_role_level)
    user_model.add_to_class("highest_role_level", property(_highest_role_level))
    user_model.add_to_class("has_role", _has_role)
    user_model.add_to_class("can_assign_role", _can_assign_role)
    user_model._accounts_roles_attached = True
    return user_model


__all__ = ["attach_role_helpers"]
