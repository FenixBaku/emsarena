"""
Organizations admin configuration grouped by model responsibility.
"""

from .base import SuperadminBypassAdminMixin
from .membership import MembershipAdmin, RoleAdmin
from .organization import AcademicPeriodAdmin, OrganizationAdmin, OrgUnitAdmin, OrgUnitInline
from .reference import CountryAdmin, InstitutionAdmin

__all__ = [
    "AcademicPeriodAdmin",
    "CountryAdmin",
    "InstitutionAdmin",
    "MembershipAdmin",
    "OrganizationAdmin",
    "OrgUnitAdmin",
    "OrgUnitInline",
    "RoleAdmin",
    "SuperadminBypassAdminMixin",
]
