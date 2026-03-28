"""
Permission-domain helpers for organization RBAC models.
"""

from django.db import models


def build_role_permissions_field(**overrides):
    """
    Return the JSON field used to persist organization role permissions.

    Keeping the field definition in one place makes the permission boundary
    explicit without changing the underlying schema or migration state.
    """

    defaults = {
        "default": list,
        "blank": True,
    }
    defaults.update(overrides)
    return models.JSONField(**defaults)
