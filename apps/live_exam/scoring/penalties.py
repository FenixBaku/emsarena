"""
Penalty and bonus helpers for live exam scoring.
"""

from __future__ import annotations

from .normalization import bound_answer_ms

DEFAULT_TIME_BONUS = 500


def calculate_time_bonus(*, answer_ms: int, total_ms: int, max_bonus: int = DEFAULT_TIME_BONUS) -> tuple[int, int]:
    total_ms = int(total_ms or 0)
    bounded_answer_ms = bound_answer_ms(answer_ms, total_ms)
    if total_ms <= 0:
        return 0, bounded_answer_ms

    remaining = total_ms - bounded_answer_ms
    return int((remaining / total_ms) * int(max_bonus)), bounded_answer_ms
