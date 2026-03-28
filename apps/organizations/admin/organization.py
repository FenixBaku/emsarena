"""Admin registration for organization structure and academic models."""

from django.contrib import admin

from ..models import AcademicPeriod, Organization, OrgUnit
from .base import SuperadminBypassAdminMixin


class OrgUnitInline(admin.TabularInline):
    """Inline admin for OrgUnit under Organization."""

    model = OrgUnit
    extra = 0
    fields = ["name", "unit_type", "parent", "code", "head", "is_active"]
    raw_id_fields = ["parent", "head"]


@admin.register(Organization)
class OrganizationAdmin(SuperadminBypassAdminMixin, admin.ModelAdmin):
    """Admin interface for Organization model."""

    list_display = [
        "name",
        "org_type",
        "status",
        "owner",
        "is_active",
        "created_at",
    ]
    list_filter = ["org_type", "status", "is_active", "created_at"]
    search_fields = ["name", "slug", "description", "email"]
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ["id", "created_at", "updated_at"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": [
                    "name",
                    "slug",
                    "org_type",
                    "status",
                    "owner",
                    "country",
                    "organization_identifier",
                    "license_identifier",
                    "logo",
                    "description",
                ]
            },
        ),
        (
            "Contact Information",
            {"fields": ["email", "phone", "address", "website"]},
        ),
        (
            "Configuration",
            {"fields": ["enabled_apps", "settings", "is_active", "suspended_at", "suspension_reason"]},
        ),
        ("Metadata", {"fields": ["id", "created_at", "updated_at"]}),
    ]
    inlines = [OrgUnitInline]
    actions = ["activate", "deactivate"]

    def activate(self, request, queryset):
        """Activate selected organizations."""
        count = queryset.update(is_active=True)
        self.message_user(request, f"{count} organization(s) activated.")

    activate.short_description = "Activate selected organizations"

    def deactivate(self, request, queryset):
        """Deactivate selected organizations."""
        count = queryset.update(is_active=False)
        self.message_user(request, f"{count} organization(s) deactivated.")

    deactivate.short_description = "Deactivate selected organizations"


@admin.register(OrgUnit)
class OrgUnitAdmin(SuperadminBypassAdminMixin, admin.ModelAdmin):
    """Admin interface for OrgUnit model with tree display."""

    list_display = [
        "name",
        "organization",
        "unit_type",
        "parent",
        "level",
        "head",
        "is_active",
    ]
    list_filter = ["organization", "unit_type", "is_active", "level"]
    search_fields = ["name", "slug", "code"]
    prepopulated_fields = {"slug": ("name",)}
    readonly_fields = ["id", "level", "path", "created_at", "updated_at"]
    raw_id_fields = ["parent", "head"]
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": [
                    "organization",
                    "parent",
                    "unit_type",
                    "name",
                    "slug",
                    "code",
                ]
            },
        ),
        ("Leadership", {"fields": ["head"]}),
        ("Hierarchy", {"fields": ["level", "path", "order"]}),
        ("Configuration", {"fields": ["settings", "is_active"]}),
        ("Metadata", {"fields": ["id", "created_at", "updated_at"]}),
    ]
    actions = ["activate", "deactivate"]

    def activate(self, request, queryset):
        """Activate selected units."""
        count = queryset.update(is_active=True)
        self.message_user(request, f"{count} unit(s) activated.")

    activate.short_description = "Activate selected units"

    def deactivate(self, request, queryset):
        """Deactivate selected units."""
        count = queryset.update(is_active=False)
        self.message_user(request, f"{count} unit(s) deactivated.")

    deactivate.short_description = "Deactivate selected units"


@admin.register(AcademicPeriod)
class AcademicPeriodAdmin(SuperadminBypassAdminMixin, admin.ModelAdmin):
    """Admin interface for AcademicPeriod model."""

    list_display = [
        "name",
        "organization",
        "period_type",
        "academic_year",
        "start_date",
        "end_date",
        "is_current",
        "is_active",
    ]
    list_filter = ["organization", "period_type", "is_current", "is_active"]
    search_fields = ["name", "academic_year"]
    readonly_fields = ["id", "created_at", "updated_at"]
    date_hierarchy = "start_date"
    fieldsets = [
        (
            "Basic Information",
            {
                "fields": [
                    "organization",
                    "name",
                    "period_type",
                    "academic_year",
                ]
            },
        ),
        ("Dates", {"fields": ["start_date", "end_date"]}),
        ("Status", {"fields": ["is_current", "is_active"]}),
        ("Metadata", {"fields": ["id", "created_at", "updated_at"]}),
    ]
    actions = ["set_current", "activate", "deactivate"]

    def set_current(self, request, queryset):
        """Set selected period as current."""
        if queryset.count() != 1:
            self.message_user(request, "Please select exactly one period.", level="error")
            return

        period = queryset.first()
        AcademicPeriod.objects.filter(organization=period.organization, is_current=True).update(is_current=False)
        period.is_current = True
        period.save()
        self.message_user(request, f"{period.name} set as current period.")

    set_current.short_description = "Set as current period"

    def activate(self, request, queryset):
        """Activate selected periods."""
        count = queryset.update(is_active=True)
        self.message_user(request, f"{count} period(s) activated.")

    activate.short_description = "Activate selected periods"

    def deactivate(self, request, queryset):
        """Deactivate selected periods."""
        count = queryset.update(is_active=False)
        self.message_user(request, f"{count} period(s) deactivated.")

    deactivate.short_description = "Deactivate selected periods"
