"""
Notification aggregation service.

This app is intentionally started as a service layer first so future
notification channels (in-app, email, push, websocket) can be added
without coupling UI logic to accounts views.
"""

from .crud import (
    bulk_delete_notifications,
    create_notification,
    create_notification_for_users,
    delete_notification,
    mark_all_notifications_read,
    mark_notification_read,
    mark_notification_unread,
)
from .membership import (
    notify_course_membership_assigned,
    notify_group_assignment,
    notify_member_removed_from_organization,
    notify_membership_request_resolution,
    notify_org_admins_of_new_request,
)
from .queries import (
    build_profile_notification_state,
    get_unread_count,
    get_user_notifications,
)
from .tasks import (
    get_exam_assigned_user_ids,
    get_lab_assigned_user_ids,
    notify_student_about_feedback,
    notify_task_assignment,
    notify_teacher_about_submission,
)
from ._helpers import get_membership_request_role_label

__all__ = [
    # crud
    "create_notification",
    "create_notification_for_users",
    "mark_notification_read",
    "mark_notification_unread",
    "mark_all_notifications_read",
    "delete_notification",
    "bulk_delete_notifications",
    # queries
    "get_user_notifications",
    "get_unread_count",
    "build_profile_notification_state",
    # membership
    "notify_org_admins_of_new_request",
    "notify_membership_request_resolution",
    "notify_member_removed_from_organization",
    "notify_course_membership_assigned",
    "notify_group_assignment",
    # tasks
    "notify_task_assignment",
    "get_exam_assigned_user_ids",
    "get_lab_assigned_user_ids",
    "notify_teacher_about_submission",
    "notify_student_about_feedback",
    # helpers (public)
    "get_membership_request_role_label",
]
