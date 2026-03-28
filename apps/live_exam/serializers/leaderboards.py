"""
Leaderboard and top-player serializers.
"""

from __future__ import annotations

from typing import Any

from django.db.models import F, IntegerField, OuterRef, Subquery, Sum, Value
from django.db.models.expressions import ExpressionWrapper
from django.db.models.functions import Coalesce

from apps.live_exam.domain.session import safe_int
from apps.live_exam.models import LiveAnswer, LiveSession
from apps.live_exam.scoring.ranking import TOP_PLAYER_BEFORE_QUESTION_ORDERING, TOP_PLAYER_ORDERING


def serialize_top(session: LiveSession, limit: int = 10) -> list[dict[str, Any]]:
    players = session.players.order_by(*TOP_PLAYER_ORDERING).values(
        "id",
        "nickname",
        "avatar_key",
        "accessory_key",
        "score",
    )[:limit]
    return [
        {
            "player_id": row["id"],
            "nickname": row["nickname"],
            "avatar_key": row["avatar_key"],
            "accessory_key": row["accessory_key"],
            "score": safe_int(row["score"], 0),
        }
        for row in players
    ]


def serialize_top_before_question(session: LiveSession, question_id: int, limit: int = 10) -> list[dict[str, Any]]:
    awarded_subquery = (
        LiveAnswer.objects.filter(
            session=session,
            question_id=question_id,
            player_id=OuterRef("id"),
        )
        .values("player_id")
        .annotate(total=Sum("awarded_points"))
        .values("total")[:1]
    )

    players = (
        session.players.annotate(
            awarded_for_question=Coalesce(
                Subquery(awarded_subquery, output_field=IntegerField()),
                Value(0),
            ),
            score_before=ExpressionWrapper(
                F("score") - F("awarded_for_question"),
                output_field=IntegerField(),
            ),
        )
        .order_by(*TOP_PLAYER_BEFORE_QUESTION_ORDERING)
        .values("id", "nickname", "avatar_key", "accessory_key", "score_before")[:limit]
    )

    return [
        {
            "player_id": row["id"],
            "nickname": row["nickname"],
            "avatar_key": row["avatar_key"],
            "accessory_key": row["accessory_key"],
            "score": max(0, safe_int(row["score_before"], 0)),
        }
        for row in players
    ]
