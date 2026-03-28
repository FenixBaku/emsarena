"""
Organization and membership pytest fixtures.
"""

from contextlib import contextmanager

from django.contrib.auth import get_user_model
from django.db import connection
from django.db.models.signals import post_save

import pytest


@contextmanager
def _suppress_default_roles():
    from apps.organizations.models import Organization
    from apps.organizations.signals import create_default_roles

    post_save.disconnect(create_default_roles, sender=Organization)
    try:
        yield
    finally:
        post_save.connect(create_default_roles, sender=Organization)


@pytest.fixture(autouse=True)
def _rls_bypass_for_tests(db):
    """Automatically bypass RLS for all tests that touch the database."""
    if connection.vendor != "postgresql":
        yield
        return

    with connection.cursor() as cur:
        cur.execute("SELECT set_config('app.bypass_rls', 'on', false)")
    try:
        yield
    finally:
        with connection.cursor() as cur:
            cur.execute("SELECT set_config('app.bypass_rls', 'off', false)")
            cur.execute("SELECT set_config('app.current_org_id', '', false)")


@pytest.fixture
def organization(db):
    """
    Fixture that creates a single Organization with default roles disabled,
    so tests can control role/membership setup precisely.
    """
    from apps.organizations.models import Organization
    from core.constants import OrganizationType

    owner = get_user_model().objects.create_user(
        username="org_owner",
        email="org_owner@example.com",
        password="testpass123",
    )

    with _suppress_default_roles():
        org = Organization.objects.create(
            name="Test Organization",
            slug="test-organization",
            org_type=OrganizationType.UNIVERSITY,
            owner=owner,
            status="active",
            is_active=True,
        )

    return org


@pytest.fixture
def role(organization, db):
    """
    Fixture that creates a teacher-level Role in the given organization.
    """
    from apps.organizations.models import Role
    from core.constants import RoleScopeType

    return Role.objects.create(
        organization=organization,
        name="teacher",
        display_name="Teacher",
        level=60,
        scope_type=RoleScopeType.COURSE,
        permissions=["course.*"],
        is_active=True,
    )


@pytest.fixture
def membership(organization, role, db):
    """
    Fixture that creates a Membership linking the organization owner to the
    organization with the teacher role.
    """
    from apps.organizations.models import Membership

    return Membership.objects.create(
        user=organization.owner,
        organization=organization,
        role=role,
        is_primary=True,
        is_active=True,
    )


@pytest.fixture
def multi_org_user(db):
    """
    Fixture that creates a user who is a member of two separate organizations.
    Returns a dict with keys: ``user``, ``org_a``, ``org_b``,
    ``membership_a``, ``membership_b``.
    """
    from apps.organizations.models import Membership, Organization, Role
    from core.constants import OrganizationType, RoleScopeType

    user = get_user_model().objects.create_user(
        username="multi_org_user",
        email="multi_org@example.com",
        password="testpass123",
    )

    with _suppress_default_roles():
        org_a = Organization.objects.create(
            name="Org Alpha",
            slug="org-alpha",
            org_type=OrganizationType.UNIVERSITY,
            owner=user,
            status="active",
            is_active=True,
        )
        org_b = Organization.objects.create(
            name="Org Beta",
            slug="org-beta",
            org_type=OrganizationType.SCHOOL,
            owner=user,
            status="active",
            is_active=True,
        )

    role_a = Role.objects.create(
        organization=org_a,
        name="teacher",
        display_name="Teacher",
        level=60,
        scope_type=RoleScopeType.COURSE,
        permissions=["course.*"],
        is_active=True,
    )
    role_b = Role.objects.create(
        organization=org_b,
        name="member",
        display_name="Member",
        level=20,
        scope_type=RoleScopeType.ORGANIZATION,
        permissions=[],
        is_active=True,
    )

    membership_a = Membership.objects.create(
        user=user,
        organization=org_a,
        role=role_a,
        is_primary=True,
        is_active=True,
    )
    membership_b = Membership.objects.create(
        user=user,
        organization=org_b,
        role=role_b,
        is_primary=False,
        is_active=True,
    )

    return {
        "user": user,
        "org_a": org_a,
        "org_b": org_b,
        "membership_a": membership_a,
        "membership_b": membership_b,
    }


__all__ = [
    "_rls_bypass_for_tests",
    "membership",
    "multi_org_user",
    "organization",
    "role",
]
