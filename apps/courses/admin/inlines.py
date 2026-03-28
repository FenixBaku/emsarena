"""Reusable inlines for courses admin views."""

from django.contrib import admin

from ..models.enrollment import CourseMembership
from ..models.material import CourseTopic


class CourseMembershipInline(admin.TabularInline):
    """
    Kurs üzvlərini inline (eyni səhifədə) redaktə et.

    Misal: Kurs səhifəsində tələbə əlavə et.
    """

    model = CourseMembership
    extra = 1
    fields = ("user", "role", "group_name", "joined_at")
    readonly_fields = ("joined_at",)
    raw_id_fields = ("user",)


class CourseTopicInline(admin.TabularInline):
    """Mövzuları inline redaktə et."""

    model = CourseTopic
    extra = 1
    fields = ("title", "order", "created_at")
    readonly_fields = ("created_at",)
