"""Admin registration for course scheduling and instructor models."""

from django.contrib import admin

from ..models.schedule import CourseGroup, CourseInstructor


@admin.register(CourseInstructor)
class CourseInstructorAdmin(admin.ModelAdmin):
    """Kurs müəllimləri admin paneli."""

    list_display = ("user", "course", "role", "created_at")
    list_filter = ("role", "course", "created_at")
    search_fields = ("user__username", "course__title")
    fieldsets = (
        (
            "Əsas Məlumat",
            {
                "fields": ("course", "user", "role"),
            },
        ),
        (
            "Səlahiyyətlər",
            {
                "fields": ("permissions",),
                "classes": ("collapse",),
            },
        ),
    )
    readonly_fields = ("created_at",)


@admin.register(CourseGroup)
class CourseGroupAdmin(admin.ModelAdmin):
    """Kurs qrupları admin paneli."""

    list_display = (
        "name",
        "course",
        "instructor",
        "student_count_display",
        "max_students",
        "created_at",
    )
    list_filter = ("course", "instructor", "created_at")
    search_fields = ("name", "course__title", "instructor__username")
    fieldsets = (
        (
            "Əsas Məlumat",
            {
                "fields": ("course", "name", "instructor", "max_students"),
            },
        ),
        (
            "Cədvəl",
            {
                "fields": ("schedule",),
                "classes": ("collapse",),
            },
        ),
        (
            "Üzvlər",
            {
                "fields": ("members",),
            },
        ),
    )
    filter_horizontal = ("members",)
    readonly_fields = ("created_at",)

    def student_count_display(self, obj):
        """Tələbə sayı göstər."""
        return f"{obj.student_count} / {obj.max_students}"

    student_count_display.short_description = "Tələbə Sayı"
