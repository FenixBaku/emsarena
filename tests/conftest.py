"""
Pytest fixture loader for the shared test suite.

The root ``conftest.py`` remains the single discovery entrypoint for pytest,
while the actual fixtures live in smaller feature modules under
``tests/conftest/``.
"""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


def _load_fixture_module(module_name: str):
    fixtures_dir = Path(__file__).with_name("conftest")
    module_path = fixtures_dir / f"{module_name}.py"
    spec = spec_from_file_location(f"tests_fixture_{module_name}", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load fixture module '{module_name}' from {module_path}")

    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_users = _load_fixture_module("users")
_organizations = _load_fixture_module("organizations")
_live_exam = _load_fixture_module("live_exam")

create_user = _users.create_user
student_user = _users.student_user
teacher_user = _users.teacher_user

_rls_bypass_for_tests = _organizations._rls_bypass_for_tests
membership = _organizations.membership
multi_org_user = _organizations.multi_org_user
organization = _organizations.organization
role = _organizations.role

live_exam_exam_factory = _live_exam.live_exam_exam_factory
live_player_factory = _live_exam.live_player_factory
live_session_factory = _live_exam.live_session_factory

__all__ = [
    "_rls_bypass_for_tests",
    "create_user",
    "live_exam_exam_factory",
    "live_player_factory",
    "live_session_factory",
    "membership",
    "multi_org_user",
    "organization",
    "role",
    "student_user",
    "teacher_user",
]
