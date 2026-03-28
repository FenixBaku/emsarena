from django.test import SimpleTestCase


class CoursesArchitectureModulesTest(SimpleTestCase):
    def test_forms_package_re_exports_public_api(self):
        from apps.courses import forms

        self.assertTrue(hasattr(forms, "CourseForm"))
        self.assertTrue(hasattr(forms, "CourseTopicForm"))
        self.assertTrue(hasattr(forms, "CourseResourceForm"))
