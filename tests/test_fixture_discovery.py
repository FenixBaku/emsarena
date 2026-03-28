import pytest


@pytest.mark.django_db
def test_user_and_organization_fixtures_are_discoverable(
    create_user,
    teacher_user,
    student_user,
    organization,
    role,
    membership,
    multi_org_user,
):
    user = create_user(username="fixture-user", email="fixture-user@example.com")

    assert user.pk is not None
    assert teacher_user.profile.organization is not None
    assert student_user.profile.organization is not None
    assert role.organization_id == organization.id
    assert membership.organization_id == organization.id
    assert multi_org_user["org_a"].id != multi_org_user["org_b"].id


@pytest.mark.django_db
def test_live_exam_fixtures_are_discoverable(live_exam_exam_factory, live_session_factory, live_player_factory):
    exam = live_exam_exam_factory()
    session = live_session_factory(exam=exam)
    player = live_player_factory(session=session)

    assert session.exam_id == exam.id
    assert session.host_user_id == exam.author_id
    assert player.session_id == session.id
