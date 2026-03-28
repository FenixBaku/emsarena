"""
Player identity and roster serializers.
"""

from __future__ import annotations

from typing import Any

from apps.live_exam.models import LivePlayer, LiveSession


def serialize_player_identity(player: LivePlayer) -> dict[str, Any]:
    return {
        "id": player.id,
        "nickname": player.nickname,
        "avatar_key": player.avatar_key,
        "accessory_key": player.accessory_key,
    }


def serialize_players(session: LiveSession, limit: int = 200) -> list[dict[str, Any]]:
    return list(session.players.order_by("-created_at").values("id", "nickname", "avatar_key", "accessory_key")[:limit])
