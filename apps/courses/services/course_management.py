"""Course lifecycle and state-management services."""


def update_course_status(course, new_status):
    """
    Update a course status while preserving the existing course save flow.

    Args:
        course: Course instance
        new_status: New status value

    Returns:
        Course: Updated course
    """
    course.status = new_status
    course.save(update_fields=["status", "updated_at"])
    return course


def publish_course(course):
    """
    Publish a course.

    Args:
        course: Course instance

    Returns:
        Course: Updated course
    """
    return update_course_status(course, "published")


def archive_course(course):
    """
    Archive a course.

    Args:
        course: Course instance

    Returns:
        Course: Updated course
    """
    return update_course_status(course, "archived")
