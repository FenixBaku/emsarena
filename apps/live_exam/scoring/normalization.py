"""
Normalization helpers shared by the live exam scoring engine.
"""

from __future__ import annotations


def normalize_id_list(values) -> list[int]:
    return [int(value) for value in (values or [])]


def normalize_id_set(values) -> set[int]:
    return set(normalize_id_list(values))


def clamp_fraction(value: float) -> float:
    return min(1.0, max(0.0, float(value)))


def normalize_points(value, *, default: int = 0) -> int:
    if value is None:
        return int(default)
    return int(value)


def bound_answer_ms(answer_ms: int, total_ms: int) -> int:
    bounded_answer_ms = int(answer_ms or 0)
    total_ms = int(total_ms or 0)
    if total_ms > 0:
        bounded_answer_ms = max(0, min(bounded_answer_ms, total_ms))
    return bounded_answer_ms
