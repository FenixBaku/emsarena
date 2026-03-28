"""
Question and option payload serializers.
"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime
from typing import Any

from django.utils.translation import pgettext

from apps.live_exam.domain.session import (
    detect_multi,
    get_option_label,
    get_option_text,
    get_question_text,
    question_points,
    question_time_limit,
    safe_int,
)
from apps.live_exam.models import LiveSession
from apps.live_exam.session_settings import get_session_settings


def options_seed(pin: str, question_id: int, started_at: datetime) -> int:
    seed_str = f"{pin}:{int(question_id)}:{started_at.isoformat()}"
    return int(hashlib.sha256(seed_str.encode("utf-8")).hexdigest()[:8], 16)


def build_options(exam_question, *, seed: int | None = None, randomize: bool = True) -> list[dict[str, Any]]:
    letters = ["A", "B", "C", "D", "E", "F"]
    options = sorted(list(exam_question.options.all()), key=lambda o: o.id)
    if randomize:
        rnd = random.Random(seed) if seed is not None else random  # nosec B311
        rnd.shuffle(options)

    payload: list[dict[str, Any]] = []
    for index, option in enumerate(options):
        label = get_option_label(option) or (letters[index] if index < len(letters) else str(index + 1))
        text = get_option_text(option) or pgettext("live_exam.view.option", "option_fallback_text").format(label=label)
        payload.append({"id": option.id, "label": label, "text": text})

    return payload


def serialize_question(
    session: LiveSession,
    exam_question,
    *,
    idx: int,
    total: int,
    started_at,
    ready_ends_at,
    answer_starts_at,
    ends_at,
) -> dict[str, Any]:
    is_multi, max_select, _ = detect_multi(exam_question)
    settings = get_session_settings(session)
    randomize_answers = bool(settings.get("randomize_answers", True))
    seed = options_seed(session.pin, exam_question.id, started_at) if started_at and randomize_answers else None

    return {
        "id": exam_question.id,
        "text": get_question_text(exam_question),
        "time_limit": question_time_limit(session, exam_question),
        "points": question_points(session, exam_question),
        "multi": is_multi,
        "max_select": max_select,
        "options": build_options(exam_question, seed=seed, randomize=randomize_answers),
        "started_at": started_at.isoformat() if started_at else None,
        "ready_ends_at": ready_ends_at.isoformat() if ready_ends_at else None,
        "answer_starts_at": answer_starts_at.isoformat() if answer_starts_at else None,
        "ends_at": ends_at.isoformat() if ends_at else None,
        "get_ready_duration_ms": (
            int(max(0, (ready_ends_at - started_at).total_seconds() * 1000)) if ready_ends_at and started_at else 0
        ),
        "intro_duration_ms": (
            int(max(0, (answer_starts_at - ready_ends_at).total_seconds() * 1000))
            if answer_starts_at and ready_ends_at
            else 0
        ),
        "index": safe_int(idx, 0) + 1,
        "total": safe_int(total, 0),
    }
