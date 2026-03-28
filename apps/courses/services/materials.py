"""Course materials services."""

from django.db import transaction


@transaction.atomic
def create_course_resource(resource, course):
    """
    Persist a course resource against a course.

    Args:
        resource: Unsaved CourseResource instance
        course: Course instance

    Returns:
        CourseResource: Saved resource
    """
    resource.course = course
    resource.save()
    return resource


@transaction.atomic
def delete_course_resource(resource):
    """
    Delete a course resource and return its title for UI messaging.

    Args:
        resource: CourseResource instance

    Returns:
        str: Deleted resource title
    """
    resource_title = resource.title
    resource.delete()
    return resource_title
