"""
Pure score calculation helpers for live exams.
"""

from __future__ import annotations

from typing import Any

from .normalization import clamp_fraction, normalize_id_set, normalize_points
from .penalties import calculate_time_bonus


def score_multi_fraction(chosen_ids: list[int], correct_ids: list[int], *, mode: str = "strict") -> float:
    chosen = normalize_id_set(chosen_ids)
    correct = normalize_id_set(correct_ids)
    if not correct:
        return 0.0

    picked_correct = len(chosen & correct)
    picked_wrong = len(chosen - correct)
    correct_total = len(correct)

    if mode == "strict":
        if picked_wrong > 0:
            return 0.0
        return 1.0 if picked_correct == correct_total else 0.0

    return max(0.0, (picked_correct - picked_wrong) / float(correct_total))


def calculate_answer_score(
    *,
    option_ids: list[int],
    correct_ids: list[int],
    base_points: int,
    answer_ms: int,
    total_ms: int,
) -> dict[str, Any]:
    selected_set = normalize_id_set(option_ids)
    correct_set = normalize_id_set(correct_ids)

    picked_correct = len(selected_set & correct_set)
    picked_wrong = len(selected_set - correct_set)
    correct_total = len(correct_set)
    fraction = clamp_fraction(score_multi_fraction(option_ids, correct_ids, mode="partial"))
    is_perfect = selected_set == correct_set

    bonus, bounded_answer_ms = calculate_time_bonus(answer_ms=answer_ms, total_ms=total_ms)
    normalized_base_points = normalize_points(base_points)
    awarded_points = int((normalized_base_points + bonus) * fraction)

    return {
        "is_correct": is_perfect,
        "fraction": round(float(fraction), 4),
        "picked_correct": picked_correct,
        "picked_wrong": picked_wrong,
        "correct_total": correct_total,
        "awarded_points": awarded_points,
        "base": normalized_base_points,
        "bonus": bonus,
        "answer_ms": bounded_answer_ms,
    }
