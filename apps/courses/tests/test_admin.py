from django.contrib import admin
from django.test import TestCase

from apps.courses.admin import (
    CourseAdmin,
    CourseGroupAdmin,
    CourseInstructorAdmin,
    CourseMembershipAdmin,
    CourseResourceAdmin,
    CourseTopicAdmin,
)
from apps.courses.models import Course, CourseMembership, CourseResource, CourseTopic
from apps.courses.models.schedule import CourseGroup, CourseInstructor


class CoursesAdminRegistrationTest(TestCase):
    def test_course_admin_models_remain_registered(self):
        self.assertIsInstance(admin.site._registry[Course], CourseAdmin)
        self.assertIsInstance(admin.site._registry[CourseTopic], CourseTopicAdmin)
        self.assertIsInstance(admin.site._registry[CourseResource], CourseResourceAdmin)
        self.assertIsInstance(admin.site._registry[CourseMembership], CourseMembershipAdmin)
        self.assertIsInstance(admin.site._registry[CourseInstructor], CourseInstructorAdmin)
        self.assertIsInstance(admin.site._registry[CourseGroup], CourseGroupAdmin)
