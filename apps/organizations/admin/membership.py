"""Admin registration for organization roles and memberships."""

from django.contrib import admin

from ..models import Membership, Role
from .base import SuperadminBypassAdminMixin


@admin.register(Role)
class RoleAdmin(SuperadminBypassAdminMixin, admin.ModelAdmin):
    """Admin interface for Role model."""

    list_display = [
        "display_name",
        "name",
        "organization",
        "level",
        "scope_type",
        "is_system",
        "is_active",
    ]
    list_filter = ["organization", "scope_type", "is_system", "is_active", "level"]
    search_fields = ["name", "display_name", "description"]
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": [
                    "organization",
                    "name",
                    "display_name",
                    "description",
                ]
            },
        ),
        ("Configuration", {"fields": ["level", "scope_type", "permissions"]}),
        ("Status", {"fields": ["is_system", "is_active"]}),
        ("Metadata", {"fields": ["id", "created_at", "updated_at"]}),
    ]
    actions = ["activate", "deactivate"]

    def activate(self, request, queryset):
        """Activate selected roles."""
        count = queryset.update(is_active=True)
        self.message_user(request, f"{count} role(s) activated.")

    activate.short_description = "Activate selected roles"

    def deactivate(self, request, queryset):
        """Deactivate selected roles."""
        count = queryset.update(is_active=False)
        self.message_user(request, f"{count} role(s) deactivated.")

    deactivate.short_description = "Deactivate selected roles"


@admin.register(Membership)
class MembershipAdmin(SuperadminBypassAdminMixin, admin.ModelAdmin):
    """Admin interface for Membership model."""

    list_display = [
        "user",
        "organization",
        "role",
        "scope_unit",
        "is_primary",
        "is_active",
    ]
    list_filter = ["organization", "role", "is_primary", "is_active"]
    search_fields = [
        "user__username",
        "user__email",
        "title",
        "employee_id",
    ]
    readonly_fields = ["id", "created_at", "updated_at"]
    raw_id_fields = ["user", "scope_unit", "assigned_by"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": [
                    "user",
                    "organization",
                    "role",
                    "scope_unit",
                ]
            },
        ),
        ("Additional Info", {"fields": ["title", "employee_id", "assigned_by"]}),
        ("Status", {"fields": ["is_primary", "is_active"]}),
        ("Metadata", {"fields": ["id", "created_at", "updated_at"]}),
    ]
    actions = ["activate", "deactivate", "set_primary"]

    def activate(self, request, queryset):
        """Activate selected memberships."""
        count = queryset.update(is_active=True)
        self.message_user(request, f"{count} membership(s) activated.")

    activate.short_description = "Activate selected memberships"

    def deactivate(self, request, queryset):
        """Deactivate selected memberships."""
        count = queryset.update(is_active=False)
        self.message_user(request, f"{count} membership(s) deactivated.")

    deactivate.short_description = "Deactivate selected memberships"

    def set_primary(self, request, queryset):
        """Set selected membership as primary."""
        if queryset.count() != 1:
            self.message_user(request, "Please select exactly one membership.", level="error")
            return

        membership = queryset.first()
        Membership.objects.filter(
            user=membership.user,
            organization=membership.organization,
            is_primary=True,
        ).update(is_primary=False)
        membership.is_primary = True
        membership.save()
        self.message_user(request, "Membership set as primary.")

    set_primary.short_description = "Set as primary membership"
