"""
Helpers for middleware that redirect or downgrade access based on org status.
"""


def get_status_enforced_organization(request):
    """
    Return the organization whose status should drive redirect/read-only logic.

    ``blocked_organization`` takes priority so downstream middleware can still
    react when tenant resolution intentionally withheld ``request.organization``.
    """
    return getattr(request, "blocked_organization", None) or getattr(request, "organization", None)
