"""
Access-control rules for protected media paths.
"""

from __future__ import annotations

# Paths that are considered public and do not require authentication.
_PUBLIC_PREFIXES: tuple[str, ...] = (
    "post_images/",
    "course_covers/",
)

# Paths that always require authentication.
_PRIVATE_PREFIXES: tuple[str, ...] = (
    "avatars/",
    "course_resources/",
    "projects/submissions/",
    "exam_uploads/",
    "exam_paints/",
    "labs/",
    "question_media/",
)

# Minimum role level considered "teacher-level" for access to sensitive files.
_TEACHER_MIN_LEVEL = 50


def _is_private(path: str) -> bool:
    """Return True if the path prefix belongs to sensitive private storage."""
    clean = path.lstrip("/")
    return clean.startswith(_PRIVATE_PREFIXES)


def _user_has_org_membership(user, organization, *, min_level: int = 0) -> bool:
    """Return True if *user* has an active membership in *organization*."""
    return user.memberships.filter(
        organization=organization,
        is_active=True,
        role__level__gte=min_level,
    ).exists()


def _check_exam_upload_access(user, path: str) -> bool:
    """
    Verify access to ``exam_uploads/`` files.

    The student who submitted the file or any teacher-level member of the
    exam's organization may access it.
    """
    try:
        from apps.exams.domain.attempts import ExamAnswerFile

        answer_file = ExamAnswerFile.objects.select_related(
            "answer__attempt__user",
            "answer__attempt__exam__organization",
        ).get(file=path)
        attempt = answer_file.answer.attempt
        if attempt.user_id == user.id:
            return True
        org = attempt.exam.organization
        return _user_has_org_membership(user, org, min_level=_TEACHER_MIN_LEVEL)
    except ExamAnswerFile.DoesNotExist:
        return False


def _check_exam_paint_access(user, path: str) -> bool:
    """
    Verify access to ``exam_paints/`` files.

    The student whose answer painting it is, or any teacher-level member of
    the exam's organization, may access it.
    """
    try:
        from apps.exams.domain.attempts import ExamAnswer

        answer = ExamAnswer.objects.select_related(
            "attempt__user",
            "attempt__exam__organization",
        ).get(paint_image=path)
        attempt = answer.attempt
        if attempt.user_id == user.id:
            return True
        org = attempt.exam.organization
        return _user_has_org_membership(user, org, min_level=_TEACHER_MIN_LEVEL)
    except ExamAnswer.DoesNotExist:
        return False


def _check_project_submission_access(user, path: str) -> bool:
    """
    Verify access to ``projects/submissions/`` files.

    The student who submitted, or any teacher-level member of the project's
    course organization, may access it.
    """
    try:
        from apps.projects.models import ProjectSubmission

        submission = ProjectSubmission.objects.select_related(
            "student",
            "project__course__organization",
        ).get(file=path)
        if submission.student_id == user.id:
            return True
        org = submission.project.course.organization
        return _user_has_org_membership(user, org, min_level=_TEACHER_MIN_LEVEL)
    except ProjectSubmission.DoesNotExist:
        return False


def _check_lab_file_access(user, path: str) -> bool:
    """
    Verify access to ``labs/`` files.

    Handles four storage sub-paths:
    * ``labs/teacher_files/`` – teacher-level org membership only.
    * ``labs/questions/``     – any member of the org.
    * ``labs/submissions/``   – student owner or teacher-level org membership.
    * ``labs/answers/``       – student owner or teacher-level org membership.
    """
    clean = path.lstrip("/")

    if clean.startswith("labs/teacher_files/"):
        try:
            from apps.labs.models import Lab

            lab = Lab.objects.select_related("course__organization").get(teacher_files=path)
            return _user_has_org_membership(user, lab.course.organization, min_level=_TEACHER_MIN_LEVEL)
        except Lab.DoesNotExist:
            return False

    if clean.startswith("labs/questions/"):
        try:
            from apps.labs.models import LabQuestion

            lab_question = LabQuestion.objects.select_related("block__lab__course__organization").get(attachment=path)
            return _user_has_org_membership(user, lab_question.block.lab.course.organization, min_level=0)
        except LabQuestion.DoesNotExist:
            return False

    if clean.startswith("labs/submissions/"):
        try:
            from apps.labs.models import LabSubmission

            submission = LabSubmission.objects.select_related(
                "assignment__student",
                "assignment__lab__course__organization",
            ).get(submission_file=path)
            if submission.assignment.student_id == user.id:
                return True
            org = submission.assignment.lab.course.organization
            return _user_has_org_membership(user, org, min_level=_TEACHER_MIN_LEVEL)
        except LabSubmission.DoesNotExist:
            return False

    if clean.startswith("labs/answers/"):
        try:
            from apps.labs.models import LabAnswer

            answer = LabAnswer.objects.select_related(
                "student",
                "lab__course__organization",
            ).get(answer_file=path)
            if answer.student_id == user.id:
                return True
            return _user_has_org_membership(user, answer.lab.course.organization, min_level=_TEACHER_MIN_LEVEL)
        except LabAnswer.DoesNotExist:
            return False

    return False


def _check_question_media_access(user, path: str) -> bool:
    """
    Verify access to ``question_media/`` files.

    Access is granted to any user who holds an active membership in the exam's
    organization. Unknown or malformed paths are denied by default.
    """
    clean = path.lstrip("/")
    parts = clean.split("/")
    if len(parts) < 2:
        return False

    exam_segment = parts[1]
    if not exam_segment.startswith("exam_"):
        return False

    exam_id_str = exam_segment[len("exam_") :]
    if not exam_id_str.isdigit():
        return False

    try:
        from apps.exams.models import Exam

        exam = Exam.objects.select_related("organization").get(pk=int(exam_id_str))
        if exam.organization is None:
            return False
        return _user_has_org_membership(user, exam.organization, min_level=0)
    except (Exam.DoesNotExist, ValueError):
        return False


def _check_course_resource_access(user, path: str) -> bool:
    """
    Verify access to ``course_resources/`` files.

    Any active member of the resource's course organization may access it.
    """
    try:
        from apps.courses.models import CourseResource

        resource = CourseResource.objects.select_related("course__organization").get(file=path)
        return _user_has_org_membership(user, resource.course.organization, min_level=0)
    except CourseResource.DoesNotExist:
        return False


def _check_avatar_access(user, path: str) -> bool:  # noqa: ARG001
    """Profile avatars are low-risk; any authenticated user may access them."""
    return True


_ACCESS_CHECKERS: dict[str, object] = {
    "avatars/": _check_avatar_access,
    "exam_uploads/": _check_exam_upload_access,
    "exam_paints/": _check_exam_paint_access,
    "projects/submissions/": _check_project_submission_access,
    "labs/": _check_lab_file_access,
    "course_resources/": _check_course_resource_access,
    "question_media/": _check_question_media_access,
}


def _check_private_media_access(request, path: str) -> bool:
    """
    Return True if the requesting user is authorised to access the private
    media file at *path*.

    Unknown private prefixes are denied by default.
    """
    user = request.user
    if not user.is_authenticated:
        return False

    if getattr(user, "is_superuser", False) or getattr(user, "is_staff", False):
        return True

    clean = path.lstrip("/")
    for prefix, checker in _ACCESS_CHECKERS.items():
        if clean.startswith(prefix):
            return checker(user, path)

    return False
