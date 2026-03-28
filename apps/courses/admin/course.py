"""Admin registration for the core course model."""

from django.contrib import admin

from ..models.course import Course


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    """
    Kurs admin paneli.

    Neyi göstər: title, owner, status, mövzu sayı, tələbə sayı
    Neyi filter et: status, yaradılma tarixi
    Neyi aç: slug (əl ilə dəyişdirmə lazım deyil)
    """

    list_display = (
        "title",
        "owner",
        "status",
        "topic_count",
        "student_count",
        "created_at",
    )
    list_filter = ("status", "created_at", "owner")
    search_fields = ("title", "owner__username", "description")
    readonly_fields = ("slug", "created_at", "updated_at")
    fieldsets = (
        (
            "Əsas Məlumat",
            {
                "fields": ("title", "owner", "description"),
            },
        ),
        (
            "Görünüş",
            {
                "fields": ("status", "cover_image"),
            },
        ),
        (
            "Təşkilat",
            {
                "fields": ("organization", "unit", "period"),
            },
        ),
        (
            "URL",
            {
                "fields": ("slug",),
                "classes": ("collapse",),
            },
        ),
        (
            "Vaxt Məlumatı",
            {
                "fields": ("created_at", "updated_at"),
                "classes": ("collapse",),
            },
        ),
    )

    def topic_count(self, obj):
        """Mövzu sayı göstər."""
        count = obj.topic_count
        return f"{count} mövzu"

    topic_count.short_description = "Mövzular"

    def student_count(self, obj):
        """Tələbə sayı göstər."""
        count = obj.student_count
        return f"{count} tələbə"

    student_count.short_description = "Tələbələr"
