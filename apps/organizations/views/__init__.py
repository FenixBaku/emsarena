"""
Views for the organizations app.
"""

from ._shared import _can_access_organization, _can_manage_organization
from .membership_views import organization_members
from .organization_views import (
    organization_dashboard,
    organization_settings,
    organization_structure,
    select_organization,
    switch_organization,
)
from .role_views import organization_roles

__all__ = [
    "_can_access_organization",
    "_can_manage_organization",
    "organization_dashboard",
    "organization_members",
    "organization_roles",
    "organization_settings",
    "organization_structure",
    "select_organization",
    "switch_organization",
]
