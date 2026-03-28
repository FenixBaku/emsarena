"""
Answer distribution and result serializers.
"""

from __future__ import annotations

from typing import Any

from apps.live_exam.domain.session import safe_int
from apps.live_exam.models import LiveAnswer, LiveSession
from apps.live_exam.scoring.ranking import (
    ANSWER_SPEED_ORDERING,
    build_speed_rank_lookup,
    find_answer_rank,
    sort_question_results,
)


def serialize_answer_distribution(session: LiveSession, question_id: int) -> dict[str, Any]:
    counts: dict[int, int] = {}
    total_answers = 0

    answers = LiveAnswer.objects.filter(session=session, question_id=question_id).values("choice_id", "choice_ids")
    for answer in answers:
        option_ids = list(answer.get("choice_ids") or [])
        if not option_ids and answer.get("choice_id") is not None:
            option_ids = [answer.get("choice_id")]

        seen: set[int] = set()
        for raw_option_id in option_ids:
            option_id = safe_int(raw_option_id, 0)
            if option_id <= 0 or option_id in seen:
                continue
            counts[option_id] = counts.get(option_id, 0) + 1
            seen.add(option_id)

        total_answers += 1

    return {
        "total_answers": total_answers,
        "counts": [
            {
                "option_id": option_id,
                "count": safe_int(count, 0),
            }
            for option_id, count in sorted(counts.items())
        ],
    }


def serialize_question_results(session: LiveSession, question_id: int, limit: int = 50) -> list[dict[str, Any]]:
    all_answers = list(
        LiveAnswer.objects.filter(session=session, question_id=question_id)
        .select_related("player")
        .order_by(*ANSWER_SPEED_ORDERING)
    )
    speed_rank_lookup = build_speed_rank_lookup(all_answers)

    sorted_answers = sort_question_results(all_answers, limit=limit)

    results: list[dict[str, Any]] = []
    for answer in sorted_answers:
        results.append(
            {
                "player_id": answer.player_id,
                "nickname": answer.player.nickname,
                "avatar_key": answer.player.avatar_key,
                "accessory_key": answer.player.accessory_key,
                "is_correct": bool(answer.is_correct),
                "awarded_points": safe_int(answer.awarded_points, 0),
                "total_score": safe_int(answer.player.score, 0),
                "answer_ms": safe_int(answer.answer_ms, 0),
                "answer_rank": safe_int(speed_rank_lookup.get(answer.id), 0),
            }
        )
    return results


def serialize_player_question_result(
    session: LiveSession, question_id: int, player_id: int | None
) -> dict[str, Any] | None:
    if not player_id:
        return None

    answers = list(
        LiveAnswer.objects.filter(session=session, question_id=question_id)
        .select_related("player")
        .order_by(*ANSWER_SPEED_ORDERING)
    )
    if not answers:
        return None

    answer = next((item for item in answers if int(item.player_id) == int(player_id)), None)
    if answer is None:
        return None

    answer_rank = find_answer_rank(answers, answer) or 1

    choice_ids = list(answer.choice_ids or [])
    if not choice_ids and answer.choice_id is not None:
        choice_ids = [answer.choice_id]

    return {
        "player_id": answer.player_id,
        "choice_ids": choice_ids,
        "is_correct": bool(answer.is_correct),
        "awarded_points": safe_int(answer.awarded_points, 0),
        "total_score": safe_int(answer.player.score, 0),
        "answer_ms": safe_int(answer.answer_ms, 0),
        "answer_rank": answer_rank,
    }
