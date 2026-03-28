"""Helpers for translating membership roles into effective application roles."""

from apps.accounts.models import ProfileRole
from core.constants import ROLE_LEVELS


def _membership_role_aliases(user, membership, organization=None):
    role = getattr(membership, "role", None)
    organization = organization or getattr(membership, "organization", None)
    is_org_owner = bool(organization and getattr(organization, "owner_id", None) == getattr(user, "id", None))
    return ProfileRole.aliases_for_membership_role(
        getattr(role, "name", ""),
        level=getattr(role, "level", 0),
        is_org_owner=is_org_owner,
    )


def _membership_effective_level(user, membership, organization=None):
    role = getattr(membership, "role", None)
    role_name = ProfileRole.normalize_membership_role_name(getattr(role, "name", ""))
    aliases = _membership_role_aliases(user, membership, organization=organization)

    candidate_levels = [getattr(role, "level", 0), ROLE_LEVELS.get(role_name, 0)]
    candidate_levels.extend(ROLE_LEVELS.get(alias, 0) for alias in aliases)
    candidate_levels.extend(ProfileRole.LEVELS.get(alias, 0) for alias in aliases)
    return max(candidate_levels, default=0)


def _candidate_membership_role_names(role_names):
    normalized = {
        ProfileRole.normalize_membership_role_name(role_name) for role_name in (role_names or []) if role_name
    }
    if not normalized:
        return set()

    known_role_names = {
        ProfileRole.MEMBER,
        ProfileRole.STUDENT,
        ProfileRole.LEAD_STUDENT,
        ProfileRole.HR,
        ProfileRole.TEACHER,
        ProfileRole.ASSISTANT_TEACHER,
        ProfileRole.ORG_ADMIN,
        ProfileRole.ORG_OWNER,
        *ProfileRole.MEMBERSHIP_ROLE_ALIASES.keys(),
        *ProfileRole.ADMIN_EQUIVALENT_ROLE_NAMES,
    }

    candidates = set()
    for role_name in known_role_names:
        normalized_role_name = ProfileRole.normalize_membership_role_name(role_name)
        aliases = ProfileRole.aliases_for_membership_role(normalized_role_name)
        if normalized.intersection(aliases):
            candidates.add(normalized_role_name)
    return candidates
