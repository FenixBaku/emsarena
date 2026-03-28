"""Admin registration for course topics and resources."""

from django.contrib import admin

from ..models.material import CourseResource, CourseTopic


@admin.register(CourseTopic)
class CourseTopicAdmin(admin.ModelAdmin):
    """Mövzu admin paneli."""

    list_display = ("title", "course", "order", "created_at")
    list_filter = ("course", "created_at")
    search_fields = ("title", "course__title")
    ordering = ("course", "order")
    fieldsets = (
        (
            "Əsas Məlumat",
            {
                "fields": ("course", "title", "order"),
            },
        ),
        (
            "Açıqlama",
            {
                "fields": ("description",),
            },
        ),
    )


@admin.register(CourseResource)
class CourseResourceAdmin(admin.ModelAdmin):
    """Resurs admin paneli."""

    list_display = (
        "title",
        "course",
        "topic",
        "resource_type",
        "is_file_or_link",
        "created_at",
    )
    list_filter = ("resource_type", "course", "topic", "created_at")
    search_fields = ("title", "description", "course__title")
    fieldsets = (
        (
            "Əsas Məlumat",
            {
                "fields": ("course", "topic", "title", "description"),
            },
        ),
        (
            "Resurs Tipi",
            {
                "fields": ("resource_type", "file", "url"),
            },
        ),
    )

    def is_file_or_link(self, obj):
        """Fayl yoxsa link?"""
        if obj.file:
            return f"📄 Fayl ({obj.file.name.split('/')[-1]})"
        if obj.url:
            return "🔗 Link"
        return "⚠️ Boş"

    is_file_or_link.short_description = "Tür"
