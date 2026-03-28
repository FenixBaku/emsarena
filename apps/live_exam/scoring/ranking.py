"""
Ranking helpers used by live exam scoreboard and reveal serializers.
"""

from __future__ import annotations

from apps.live_exam.domain.session import safe_int

TOP_PLAYER_ORDERING = ("-score", "created_at")
TOP_PLAYER_BEFORE_QUESTION_ORDERING = ("-score_before", "created_at", "id")
ANSWER_SPEED_ORDERING = ("answer_ms", "created_at", "id")


def build_speed_rank_lookup(answers) -> dict[int, int]:
    return {answer.id: index + 1 for index, answer in enumerate(answers)}


def question_results_sort_key(answer):
    return (-safe_int(answer.awarded_points, 0), safe_int(answer.answer_ms, 0), answer.created_at, answer.id)


def sort_question_results(answers, *, limit: int | None = None):
    sorted_answers = sorted(answers, key=question_results_sort_key)
    if limit is None:
        return sorted_answers
    return sorted_answers[:limit]


def find_answer_rank(answers, answer) -> int:
    for index, item in enumerate(answers, start=1):
        if item.id == answer.id:
            return index
    return 0
