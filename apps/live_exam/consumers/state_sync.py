from __future__ import annotations

from django.utils import timezone

from channels.db import database_sync_to_async

from apps.live_exam.models import LiveSession
from apps.live_exam.scoring import get_answer_progress, save_answer_and_score
from apps.live_exam.transport import build_lobby_state_payload, build_player_reveal_payload, build_reveal_payload


class LiveLobbyStateSyncMixin:
    @database_sync_to_async
    def _get_lobby_state(self, pin: str) -> dict:
        session = LiveSession.objects.get(pin=pin)
        return build_lobby_state_payload(session)


class LivePlayStateSyncMixin:
    @database_sync_to_async
    def _get_answer_progress(self, pin: str, question_id: int) -> dict:
        return get_answer_progress(pin=pin, question_id=question_id)

    @database_sync_to_async
    def _get_reveal_payload(self, pin: str, question_id: int) -> dict:
        session = LiveSession.objects.get(pin=pin)
        return build_reveal_payload(session, question_id, revealed_at=timezone.now())

    @database_sync_to_async
    def _get_player_reveal_payload(self, pin: str, question_id: int) -> dict:
        session = LiveSession.objects.get(pin=pin)
        return build_player_reveal_payload(session, question_id, revealed_at=timezone.now())

    @database_sync_to_async
    def _save_answer_and_score(self, pin, player_id, client_id, question_id, option_ids, answer_ms):
        return save_answer_and_score(
            pin=pin,
            player_id=player_id,
            client_id=client_id,
            question_id=question_id,
            option_ids=option_ids,
            answer_ms=answer_ms,
        )
