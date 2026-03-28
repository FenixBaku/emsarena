"""
Public API for the courses forms package.

Existing imports stay stable:
``from apps.courses.forms import CourseForm`` still works.
"""

from .course import CourseForm
from .resource import CourseResourceForm
from .topic import CourseTopicForm

__all__ = [
    "CourseForm",
    "CourseTopicForm",
    "CourseResourceForm",
]
