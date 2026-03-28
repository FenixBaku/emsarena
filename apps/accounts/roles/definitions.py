"""
Explicit role/property bindings for the accounts RBAC package.
"""

from __future__ import annotations

from apps.accounts.models import ProfileRole

ROLE_PROPERTY_BINDINGS = (
    ("is_teacher", "teacher"),
    ("is_student", "student"),
    ("is_assistant_teacher", "assistant_teacher"),
    ("is_moderator", "moderator"),
    ("is_rector", "rector"),
    ("is_vice_rector", "vice_rector"),
    ("is_dean", "dean"),
    ("is_vice_dean", "vice_dean"),
    ("is_department_head", "department_head"),
    ("is_professor", "professor"),
    ("is_associate_professor", "associate_professor"),
    ("is_lab_assistant", "lab_assistant"),
    ("is_director", "director"),
    ("is_vice_director", "vice_director"),
    ("is_manager", "manager"),
    ("is_senior_instructor", "senior_instructor"),
    ("is_instructor", "instructor"),
    ("is_assistant", "assistant"),
    ("is_owner", "owner"),
    ("is_org_owner", ProfileRole.ORG_OWNER),
    ("is_org_admin", ProfileRole.ORG_ADMIN),
    ("is_member", ProfileRole.MEMBER),
    ("is_hr", ProfileRole.HR),
    ("is_lead_student", ProfileRole.LEAD_STUDENT),
)

__all__ = ["ROLE_PROPERTY_BINDINGS"]
