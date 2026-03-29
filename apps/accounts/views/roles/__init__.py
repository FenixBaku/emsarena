"""
Organization-scoped role management views.

Public surface (re-exported):
    manage_roles        – profile-role multi-assignment
    permission_editor   – per-org permission editor
    role_assignment     – full RBAC role-assignment flow
"""

from ._manage_roles import manage_roles
from ._permission_editor import permission_editor
from ._role_assignment import role_assignment

__all__ = [
    "manage_roles",
    "permission_editor",
    "role_assignment",
]
