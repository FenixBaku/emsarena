"""
Notification CRUD operations: create, mark read/unread, delete.
"""

from uuid import UUID

from django.utils import timezone

from apps.notifications.models import InAppNotification, NotificationType


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _assert_owner(notification: InAppNotification, user) -> None:
    if notification.recipient_id != user.pk:
        raise PermissionError("You can only manage your own notifications.")


def _serialize_metadata(value):
    if isinstance(value, dict):
        return {str(key): _serialize_metadata(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_serialize_metadata(item) for item in value]
    if isinstance(value, UUID):
        return str(value)
    if hasattr(value, "isoformat") and callable(value.isoformat):
        try:
            return value.isoformat()
        except TypeError:
            return str(value)
    return value


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------


def create_notification(
    *,
    recipient,
    title: str,
    message: str = "",
    link: str = "",
    notification_type: str = NotificationType.SYSTEM,
    metadata: dict | None = None,
) -> InAppNotification:
    """
    Create a single in-app notification for *recipient*.

    Args:
        recipient: User instance that will receive the notification.
        title: Short notification title (max 255 chars).
        message: Optional full notification body.
        link: Optional URL the notification points to.
        notification_type: One of the ``NotificationType`` choices.
        metadata: Optional free-form dict stored as JSON.

    Returns:
        The newly created :class:`InAppNotification` instance.
    """
    return InAppNotification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        link=link,
        notification_type=notification_type,
        metadata=_serialize_metadata(metadata or {}),
    )


def create_notification_for_users(
    *,
    recipients,
    title: str,
    message: str = "",
    link: str = "",
    notification_type: str = NotificationType.SYSTEM,
    metadata: dict | None = None,
) -> list[InAppNotification]:
    """
    Create the same notification for multiple users in a single bulk insert.

    Args:
        recipients: Iterable of User instances.
        title: Short notification title.
        message: Optional notification body.
        link: Optional target URL.
        notification_type: One of the ``NotificationType`` choices.
        metadata: Optional free-form dict (shared across all recipients).

    Returns:
        List of created :class:`InAppNotification` instances.
    """
    payload = _serialize_metadata(metadata or {})
    notifications = [
        InAppNotification(
            recipient=user,
            title=title,
            message=message,
            link=link,
            notification_type=notification_type,
            metadata=payload,
        )
        for user in recipients
    ]
    return InAppNotification.objects.bulk_create(notifications)


# ---------------------------------------------------------------------------
# Read / Unread helpers
# ---------------------------------------------------------------------------


def mark_notification_read(*, notification: InAppNotification, user) -> bool:
    """
    Mark *notification* as read for *user*.

    Returns True if the state changed, False if it was already read.
    Raises PermissionError if *notification* does not belong to *user*.
    """
    _assert_owner(notification, user)
    if notification.is_read:
        return False
    notification.mark_read()
    return True


def mark_notification_unread(*, notification: InAppNotification, user) -> bool:
    """
    Mark *notification* as unread for *user*.

    Returns True if the state changed, False if it was already unread.
    Raises PermissionError if *notification* does not belong to *user*.
    """
    _assert_owner(notification, user)
    if not notification.is_read:
        return False
    notification.mark_unread()
    return True


def mark_all_notifications_read(*, user) -> int:
    """
    Mark all non-deleted, unread notifications for *user* as read.

    Returns the number of notifications updated.
    """
    now = timezone.now()
    updated = InAppNotification.objects.filter(
        recipient=user,
        deleted_at__isnull=True,
        is_read=False,
    ).update(is_read=True, read_at=now)
    return updated


# ---------------------------------------------------------------------------
# Delete helpers
# ---------------------------------------------------------------------------


def delete_notification(*, notification: InAppNotification, user) -> None:
    """
    Soft-delete *notification* for *user*.

    Raises PermissionError if *notification* does not belong to *user*.
    """
    _assert_owner(notification, user)
    notification.soft_delete()


def bulk_delete_notifications(*, notification_ids: list[int], user) -> int:
    """
    Soft-delete all notifications whose IDs are in *notification_ids* and
    that belong to *user*.  Unknown or other-user IDs are silently ignored.

    Returns the number of notifications deleted.
    """
    now = timezone.now()
    updated = InAppNotification.objects.filter(
        pk__in=notification_ids,
        recipient=user,
        deleted_at__isnull=True,
    ).update(deleted_at=now)
    return updated
