"""
Courses admin configuration grouped by model responsibility.
"""

from .content import CourseResourceAdmin, CourseTopicAdmin
from .course import CourseAdmin
from .inlines import CourseMembershipInline, CourseTopicInline
from .membership import CourseMembershipAdmin
from .schedule import CourseGroupAdmin, CourseInstructorAdmin

__all__ = [
    "CourseAdmin",
    "CourseGroupAdmin",
    "CourseInstructorAdmin",
    "CourseMembershipAdmin",
    "CourseMembershipInline",
    "CourseResourceAdmin",
    "CourseTopicAdmin",
    "CourseTopicInline",
]
