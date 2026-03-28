from django.contrib import admin
from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from apps.organizations.admin import MembershipAdmin, OrganizationAdmin, RoleAdmin
from apps.organizations.models import Membership, Organization, Role

User = get_user_model()


class OrganizationsAdminRegistrationTest(TestCase):
    def test_organization_admin_models_remain_registered(self):
        self.assertIsInstance(admin.site._registry[Organization], OrganizationAdmin)
        self.assertIsInstance(admin.site._registry[Role], RoleAdmin)
        self.assertIsInstance(admin.site._registry[Membership], MembershipAdmin)


class OrganizationAdminPermissionTest(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.site = AdminSite()
        self.admin = OrganizationAdmin(Organization, self.site)
        self.superadmin = User.objects.create_superuser(
            username="org_admin_superadmin",
            email="org_admin_superadmin@example.com",
            password="StrongPass123!",
        )
        self.normal_user = User.objects.create_user(
            username="org_admin_teacher",
            email="org_admin_teacher@example.com",
            password="StrongPass123!",
        )

    def test_superadmin_can_manage_organizations_in_admin(self):
        request = self.factory.get("/admin/organizations/organization/")
        request.user = self.superadmin

        self.assertTrue(self.admin.has_module_permission(request))
        self.assertTrue(self.admin.has_add_permission(request))
        self.assertTrue(self.admin.has_change_permission(request))
        self.assertTrue(self.admin.has_delete_permission(request))

    def test_normal_user_cannot_manage_organizations_in_admin(self):
        request = self.factory.get("/admin/organizations/organization/")
        request.user = self.normal_user

        self.assertFalse(self.admin.has_module_permission(request))
        self.assertFalse(self.admin.has_add_permission(request))
        self.assertFalse(self.admin.has_change_permission(request))
        self.assertFalse(self.admin.has_delete_permission(request))
