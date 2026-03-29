"""
Notifications for task-related events: assignment, submission, and feedback
for exams, labs, assignments, and projects.
"""

import logging

from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.notifications.models import InAppNotification, NotificationType

from ._helpers import _display_name
from .crud import create_notification, create_notification_for_users

logger = logging.getLogger(__name__)

TASK_NOTIFICATION_META = {
    "assignment": {
        "label": "s\u0259rb\u0259st i\u015f",
        "assigned_title": "Yeni s\u0259rb\u0259st i\u015f t\u0259yin olundu: {title}",
        "assigned_message": '{course} kursunda "{title}" i\u015fi siz\u0259 t\u0259yin olundu.',
        "submission_title": "Yeni s\u0259rb\u0259st i\u015f cavab\u0131: {student}",
        "submission_message": '"{title}" i\u015fi \u00fc\u00e7\u00fcn {student} cavab g\u00f6nd\u0259rdi.',
        "graded_title": "S\u0259rb\u0259st i\u015f n\u0259tic\u0259niz haz\u0131rd\u0131r: {title}",
        "graded_message": '"{title}" i\u015fi \u00fc\u00e7\u00fcn m\u00fc\u0259llim r\u0259y v\u0259 ya bal \u0259lav\u0259 etdi.',
        "notification_type": NotificationType.ASSIGNMENT,
    },
    "project": {
        "label": "layih\u0259",
        "assigned_title": "Yeni layih\u0259 t\u0259yin olundu: {title}",
        "assigned_message": '{course} kursunda "{title}" layih\u0259si siz\u0259 t\u0259yin olundu.',
        "submission_title": "Yeni layih\u0259 cavab\u0131: {student}",
        "submission_message": '"{title}" layih\u0259si \u00fc\u00e7\u00fcn {student} cavab g\u00f6nd\u0259rdi.',
        "graded_title": "Layih\u0259 n\u0259tic\u0259niz haz\u0131rd\u0131r: {title}",
        "graded_message": '"{title}" layih\u0259si \u00fc\u00e7\u00fcn m\u00fc\u0259llim r\u0259y v\u0259 ya bal \u0259lav\u0259 etdi.',
        "notification_type": NotificationType.ASSIGNMENT,
    },
    "lab": {
        "label": "lab",
        "assigned_title": "Yeni lab t\u0259yin olundu: {title}",
        "assigned_message": '{course} kursunda "{title}" lab i\u015fi sizin \u00fc\u00e7\u00fcn aktivdir.',
        "submission_title": "Yeni lab g\u00f6nd\u0259ri\u015fi: {student}",
        "submission_message": '"{title}" lab\u0131 \u00fc\u00e7\u00fcn {student} cavab g\u00f6nd\u0259rdi.',
        "graded_title": "Lab n\u0259tic\u0259niz haz\u0131rd\u0131r: {title}",
        "graded_message": '"{title}" lab\u0131 \u00fc\u00e7\u00fcn m\u00fc\u0259llim r\u0259y v\u0259 ya bal \u0259lav\u0259 etdi.',
        "notification_type": NotificationType.ASSIGNMENT,
    },
    "exam": {
        "label": "imtahan",
        "assigned_title": "Yeni imtahan t\u0259yin olundu: {title}",
        "assigned_message": '"{title}" imtahan\u0131 sizin \u00fc\u00e7\u00fcn aktivdir.',
        "submission_title": "Yeni imtahan c\u0259hdi: {student}",
        "submission_message": '"{title}" imtahan\u0131 \u00fc\u00e7\u00fcn {student} cavab\u0131n\u0131 g\u00f6nd\u0259rdi.',
        "graded_title": "\u0130mtahan n\u0259tic\u0259niz yenil\u0259ndi: {title}",
        "graded_message": '"{title}" imtahan\u0131 \u00fc\u00e7\u00fcn m\u00fc\u0259llim r\u0259y v\u0259 ya bal \u0259lav\u0259 etdi.',
        "notification_type": NotificationType.EXAM,
    },
}


def notify_task_assignment(*, task, user_ids, task_kind: str) -> list[InAppNotification]:
    """
    Notify users about a newly assigned task/exam/lab.
    """
    UserModel = get_user_model()
    task_meta = TASK_NOTIFICATION_META.get(task_kind)
    if not task_meta:
        return []

    unique_user_ids = sorted({int(user_id) for user_id in (user_ids or [])})
    if not unique_user_ids:
        return []

    course_title = getattr(getattr(task, "course", None), "title", "")
    title = task_meta["assigned_title"].format(title=getattr(task, "title", ""))
    message = task_meta["assigned_message"].format(
        title=getattr(task, "title", ""),
        course=course_title,
    )
    return create_notification_for_users(
        recipients=UserModel.objects.filter(pk__in=unique_user_ids, is_active=True),
        title=title,
        message=message,
        link=_task_detail_link(task, task_kind),
        notification_type=task_meta["notification_type"],
        metadata={
            "task_kind": task_kind,
            "task_id": task.id,
            "course_id": getattr(task, "course_id", None),
            "organization_id": _task_organization_id(task),
        },
    )


def get_exam_assigned_user_ids(exam) -> set[int]:
    assigned_user_ids = set(exam.allowed_users.values_list("id", flat=True))
    group_student_ids = exam.allowed_groups.values_list("students__id", flat=True)
    assigned_user_ids.update(student_id for student_id in group_student_ids if student_id)
    if exam.course_id:
        assigned_user_ids.update(exam.course.memberships.filter(role="student").values_list("user_id", flat=True))
    return assigned_user_ids


def get_lab_assigned_user_ids(lab) -> set[int]:
    from apps.courses.models import CourseMembership

    assigned_user_ids = set(lab.allowed_students.values_list("id", flat=True))
    group_names = lab.get_allowed_groups_list()
    if group_names:
        assigned_user_ids.update(
            CourseMembership.objects.filter(
                course=lab.course,
                role="student",
                group_name__in=group_names,
            ).values_list("user_id", flat=True)
        )
    elif not assigned_user_ids:
        assigned_user_ids.update(
            CourseMembership.objects.filter(course=lab.course, role="student").values_list("user_id", flat=True)
        )
    return assigned_user_ids


def notify_teacher_about_submission(*, task, student, task_kind: str) -> InAppNotification | None:
    task_meta = TASK_NOTIFICATION_META.get(task_kind)
    if not task_meta:
        return None

    teacher = _task_teacher(task, task_kind)
    if teacher is None or teacher.pk == getattr(student, "pk", None):
        return None

    return create_notification(
        recipient=teacher,
        title=task_meta["submission_title"].format(student=_display_name(student)),
        message=task_meta["submission_message"].format(
            student=_display_name(student),
            title=getattr(task, "title", ""),
        ),
        link=_task_review_link(task, task_kind),
        notification_type=task_meta["notification_type"],
        metadata={
            "task_kind": task_kind,
            "task_id": task.id,
            "student_id": getattr(student, "id", None),
            "organization_id": _task_organization_id(task),
        },
    )


def notify_student_about_feedback(*, task, student, task_kind: str, extra_metadata=None) -> InAppNotification | None:
    task_meta = TASK_NOTIFICATION_META.get(task_kind)
    if not task_meta or student is None:
        return None

    metadata = {
        "task_kind": task_kind,
        "task_id": task.id,
        "student_id": getattr(student, "id", None),
        "organization_id": _task_organization_id(task),
    }
    if extra_metadata:
        metadata.update(extra_metadata)

    return create_notification(
        recipient=student,
        title=task_meta["graded_title"].format(title=getattr(task, "title", "")),
        message=task_meta["graded_message"].format(title=getattr(task, "title", "")),
        link=_task_result_link(task, task_kind, metadata),
        notification_type=NotificationType.GRADE,
        metadata=metadata,
    )


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _task_organization_id(task):
    org_id = getattr(task, "organization_id", None)
    if org_id:
        return org_id

    course = getattr(task, "course", None)
    if course is not None:
        return getattr(course, "organization_id", None)

    return None


def _task_detail_link(task, task_kind: str) -> str:
    if task_kind == "assignment":
        return reverse("assignments:assignment_detail", args=[task.id])
    if task_kind == "project":
        return reverse("projects:project_detail", args=[task.id])
    if task_kind == "lab":
        return reverse("labs:lab_detail", args=[task.id])
    if task_kind == "exam":
        return reverse("exams:assigned_exam_list")
    return ""


def _task_review_link(task, task_kind: str) -> str:
    if task_kind == "assignment":
        return reverse("assignments:review_assignment_submissions", args=[task.id])
    if task_kind == "project":
        return reverse("projects:review_project_submissions", args=[task.id])
    if task_kind == "lab":
        return reverse("labs:lab_submissions", args=[task.id])
    if task_kind == "exam":
        return reverse("exams:teacher_exam_results", args=[task.slug])
    return ""


def _task_result_link(task, task_kind: str, metadata: dict) -> str:
    if task_kind == "assignment":
        return reverse("assignments:my_submissions", args=[task.id])
    if task_kind == "project":
        return reverse("projects:my_submissions", args=[task.id])
    if task_kind == "lab":
        return reverse("labs:my_lab_answers", args=[task.id])
    if task_kind == "exam":
        attempt_id = metadata.get("attempt_id")
        if attempt_id:
            return reverse("exams:exam_result", args=[task.slug, attempt_id])
        return reverse("exams:assigned_exam_list")
    return ""


def _task_teacher(task, task_kind: str):
    if task_kind == "assignment":
        return getattr(getattr(task, "course", None), "owner", None)
    if task_kind == "project":
        return getattr(getattr(task, "course", None), "owner", None)
    if task_kind == "lab":
        return getattr(task, "created_by", None) or getattr(getattr(task, "course", None), "owner", None)
    if task_kind == "exam":
        return getattr(task, "author", None)
    return None
