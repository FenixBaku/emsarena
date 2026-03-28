"""
Regression tests for the accounts RBAC package.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.accounts.models import ProfileRole
from apps.organizations.models import Membership, Organization
from core.constants import OrganizationType

User = get_user_model()


def _assign_membership(user, organization, role_name, *, is_primary=False):
    return Membership.objects.create(
        user=user,
        organization=organization,
        role=organization.roles.get(name=role_name),
        is_primary=is_primary,
        is_active=True,
    )


class AccountsRolesPackageTest(TestCase):
    def test_get_all_roles_returns_sorted_unique_profile_aliases(self):
        owner = User.objects.create_user(
            username="rbac_owner",
            email="rbac_owner@example.com",
            password="StrongPass123!",
        )
        organization = Organization.objects.create(
            name="RBAC Alias Org",
            org_type=OrganizationType.UNIVERSITY,
            owner=owner,
            status="active",
            is_active=True,
        )
        _assign_membership(owner, organization, "rector", is_primary=True)
        _assign_membership(owner, organization, "teacher")

        owner.set_active_organization_context(organization)

        self.assertEqual(
            owner.get_all_roles(),
            [ProfileRole.ORG_OWNER, ProfileRole.ORG_ADMIN, ProfileRole.TEACHER],
        )

    def test_can_assign_role_requires_strictly_higher_level(self):
        actor = User.objects.create_user(
            username="rbac_teacher",
            email="rbac_teacher@example.com",
            password="StrongPass123!",
        )
        owner = User.objects.create_user(
            username="rbac_teacher_owner",
            email="rbac_teacher_owner@example.com",
            password="StrongPass123!",
        )
        organization = Organization.objects.create(
            name="RBAC Boundary Org",
            org_type=OrganizationType.SCHOOL,
            owner=owner,
            status="active",
            is_active=True,
        )
        _assign_membership(actor, organization, "teacher", is_primary=True)

        actor.set_active_organization_context(organization)

        self.assertTrue(actor.can_assign_role(ProfileRole.STUDENT))
        self.assertFalse(actor.can_assign_role(ProfileRole.TEACHER))
        self.assertFalse(actor.can_assign_role(ProfileRole.ORG_ADMIN))

    def test_cached_memberships_without_active_org_do_not_authorize(self):
        user = User.objects.create_user(
            username="rbac_cached_user",
            email="rbac_cached_user@example.com",
            password="StrongPass123!",
        )
        owner = User.objects.create_user(
            username="rbac_cached_owner",
            email="rbac_cached_owner@example.com",
            password="StrongPass123!",
        )
        organization = Organization.objects.create(
            name="RBAC Cached Org",
            org_type=OrganizationType.SCHOOL,
            owner=owner,
            status="active",
            is_active=True,
        )
        membership = _assign_membership(user, organization, "teacher", is_primary=True)

        user.set_active_organization_context(None, memberships=[membership], permissions=["course.create"])

        self.assertFalse(user.has_role(ProfileRole.TEACHER))
        self.assertEqual(user._highest_role_level(), 0)
        self.assertEqual(user.get_all_roles(), [])

    def test_clear_active_organization_context_revokes_membership_authorization(self):
        user = User.objects.create_user(
            username="rbac_clear_user",
            email="rbac_clear_user@example.com",
            password="StrongPass123!",
        )
        owner = User.objects.create_user(
            username="rbac_clear_owner",
            email="rbac_clear_owner@example.com",
            password="StrongPass123!",
        )
        organization = Organization.objects.create(
            name="RBAC Clear Org",
            org_type=OrganizationType.SCHOOL,
            owner=owner,
            status="active",
            is_active=True,
        )
        _assign_membership(user, organization, "teacher", is_primary=True)

        user.set_active_organization_context(organization)
        self.assertTrue(user.has_role(ProfileRole.TEACHER))

        user.clear_active_organization_context()

        self.assertFalse(user.has_role(ProfileRole.TEACHER))
        self.assertFalse(user.is_teacher_or_above)
        self.assertEqual(user._highest_role_level(), 0)
        self.assertEqual(user.get_all_roles(), [])
