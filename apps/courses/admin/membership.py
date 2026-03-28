"""Admin registration for course memberships."""

from django.contrib import admin

from ..models.enrollment import CourseMembership


@admin.register(CourseMembership)
class CourseMembershipAdmin(admin.ModelAdmin):
    """Kurs üzvlüyü admin paneli."""

    list_display = ("user", "course", "role", "group_name", "joined_at")
    list_filter = ("role", "course", "joined_at")
    search_fields = ("user__username", "course__title", "group_name")
    fieldsets = (
        (
            "Əlaqə",
            {
                "fields": ("course", "user"),
            },
        ),
        (
            "Rol və Qrup",
            {
                "fields": ("role", "group_name"),
            },
        ),
        (
            "Tarix",
            {
                "fields": ("joined_at",),
                "classes": ("collapse",),
            },
        ),
    )
    readonly_fields = ("joined_at",)
