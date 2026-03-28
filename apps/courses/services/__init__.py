"""
Courses service layer grouped by business capability.

This package re-exports the previous ``apps.courses.services`` public API so
existing imports continue to work while the implementation lives in smaller,
feature-focused modules.
"""

from .course_management import archive_course, publish_course, update_course_status
from .enrollment import (
    add_students_from_group_to_course,
    bulk_add_members_to_course,
    enroll_user_in_course,
    get_available_student_groups,
    get_course_groups,
    get_course_members,
    is_user_enrolled_in_course,
    remove_group_from_course,
    remove_user_from_course,
    update_member_group,
)
from .materials import create_course_resource, delete_course_resource

__all__ = [
    "add_students_from_group_to_course",
    "archive_course",
    "bulk_add_members_to_course",
    "create_course_resource",
    "delete_course_resource",
    "enroll_user_in_course",
    "get_available_student_groups",
    "get_course_groups",
    "get_course_members",
    "is_user_enrolled_in_course",
    "publish_course",
    "remove_group_from_course",
    "remove_user_from_course",
    "update_course_status",
    "update_member_group",
]
