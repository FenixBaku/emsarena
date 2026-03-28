"""
User-centric pytest fixtures.
"""

from django.contrib.auth import get_user_model

import pytest


def _get_user_model():
    return get_user_model()


def _attach_user_to_owned_org(*, user, org_name: str, org_slug: str, profile_role, membership_role_name: str):
    from apps.organizations.models import Membership, Organization
    from core.constants import OrganizationType

    org = Organization.objects.create(
        name=org_name,
        slug=org_slug,
        org_type=OrganizationType.UNIVERSITY,
        owner=user,
        status="active",
        is_active=True,
    )

    profile = user.profile
    profile.organization = org
    profile.organization_type = org.org_type
    profile.role = profile_role
    profile.save(update_fields=["organization", "organization_type", "role", "updated_at"])

    Membership.objects.create(
        user=user,
        organization=org,
        role=org.roles.get(name=membership_role_name),
        is_primary=True,
        is_active=True,
    )
    return user


@pytest.fixture
def create_user():
    """
    Fixture to create a user.
    """

    def _create_user(username="testuser", email="test@example.com", password="testpass123", **kwargs):
        return _get_user_model().objects.create_user(username=username, email=email, password=password, **kwargs)

    return _create_user


@pytest.fixture
def teacher_user(create_user, db):
    """
    Fixture to create a teacher user with RBAC membership.
    """
    from apps.accounts.models import ProfileRole

    user = create_user(username="teacher", email="teacher@example.com")
    return _attach_user_to_owned_org(
        user=user,
        org_name="Teacher Test Org",
        org_slug="teacher-test-org",
        profile_role=ProfileRole.TEACHER,
        membership_role_name="teacher",
    )


@pytest.fixture
def student_user(create_user, db):
    """
    Fixture to create a student user with RBAC membership.
    """
    from apps.accounts.models import ProfileRole

    user = create_user(username="student", email="student@example.com")
    return _attach_user_to_owned_org(
        user=user,
        org_name="Student Test Org",
        org_slug="student-test-org",
        profile_role=ProfileRole.STUDENT,
        membership_role_name="student",
    )


__all__ = [
    "create_user",
    "student_user",
    "teacher_user",
]
