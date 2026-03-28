"""
Live-exam pytest fixtures and factories.
"""

from uuid import uuid4

import pytest


def _ensure_teacher_org(*, user):
    from apps.accounts.models import ProfileRole
    from apps.organizations.models import Membership, Organization
    from core.constants import OrganizationType

    organization = getattr(getattr(user, "profile", None), "organization", None)
    if organization is not None:
        return organization

    unique = uuid4().hex[:8]
    organization = Organization.objects.create(
        name=f"Live Exam Org {unique}",
        slug=f"live-exam-org-{unique}",
        org_type=OrganizationType.UNIVERSITY,
        owner=user,
        status="active",
        is_active=True,
    )
    profile = user.profile
    profile.organization = organization
    profile.organization_type = organization.org_type
    profile.role = ProfileRole.TEACHER
    profile.save(update_fields=["organization", "organization_type", "role", "updated_at"])
    Membership.objects.get_or_create(
        user=user,
        organization=organization,
        defaults={
            "role": organization.roles.get(name="teacher"),
            "is_primary": True,
            "is_active": True,
        },
    )
    return organization


@pytest.fixture
def live_exam_exam_factory(teacher_user, db):
    """
    Factory fixture for a minimal exam that can host live sessions.
    """
    from apps.exams.models import Exam

    def _create(*, author=None, organization=None, title=None, **kwargs):
        author = author or teacher_user
        organization = organization or _ensure_teacher_org(user=author)
        title = title or f"Live Exam Fixture {uuid4().hex[:8]}"
        defaults = {
            "author": author,
            "organization": organization,
            "title": title,
            "is_active": True,
        }
        defaults.update(kwargs)
        return Exam.objects.create(**defaults)

    return _create


@pytest.fixture
def live_session_factory(live_exam_exam_factory, teacher_user, db):
    """
    Factory fixture for live sessions.
    """
    from apps.live_exam.models import LiveSession

    def _create(*, exam=None, host_user=None, **kwargs):
        if exam is None:
            exam = live_exam_exam_factory(author=host_user or teacher_user)
        host_user = host_user or exam.author
        defaults = {
            "exam": exam,
            "host_user": host_user,
        }
        defaults.update(kwargs)
        return LiveSession.objects.create(**defaults)

    return _create


@pytest.fixture
def live_player_factory(live_session_factory, db):
    """
    Factory fixture for live session players.
    """
    from apps.live_exam.models import LivePlayer

    def _create(*, session=None, nickname="Fixture Player", client_id=None, **kwargs):
        session = session or live_session_factory()
        client_id = client_id or f"fixture-client-{uuid4().hex[:8]}"
        defaults = {
            "session": session,
            "nickname": nickname,
            "client_id": client_id,
        }
        defaults.update(kwargs)
        return LivePlayer.objects.create(**defaults)

    return _create


__all__ = [
    "live_exam_exam_factory",
    "live_player_factory",
    "live_session_factory",
]
