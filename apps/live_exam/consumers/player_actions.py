from __future__ import annotations

from django.conf import settings
from django.utils.translation import pgettext

from apps.live_exam.transport import parse_answer_submission

from .connection import _WS_ANSWER_SCOPE, _record_rate_limit_hit, logger


class LivePlayPlayerActionMixin:
    def _rate_limit_key(self) -> str:
        """Stable per-connection key for message rate limiting."""
        if self.player_auth:
            return f"player:{self.player_auth['player_id']}"
        if getattr(self, "auth_context", None):
            role = self.auth_context.get("role", "unknown")
            return f"{role}:{self.channel_name}"
        return self.channel_name

    async def _handle_answer_message(self, data):
        if self.player_auth is None:
            await self.send_json({"type": "error", "message": pgettext("live_exam.consumer.error", "auth_required")})
            return

        # Per-player answer submission rate limit
        is_answer_limited, answer_retry_after = await _record_rate_limit_hit(
            _WS_ANSWER_SCOPE,
            settings.LIVE_ANSWER_RATE_LIMIT,
            self.pin,
            self.player_auth["player_id"],
        )
        if is_answer_limited:
            logger.warning(
                "WebSocket answer flood blocked",
                extra={
                    "pin": self.pin,
                    "player_id": self.player_auth["player_id"],
                    "retry_after": answer_retry_after,
                },
            )
            await self.send_json({"type": "error", "message": pgettext("live_exam.consumer.error", "rate_limited")})
            return

        ok, parsed_or_msg = parse_answer_submission(data)
        if not ok:
            await self.send_json({"type": "error", "message": parsed_or_msg})
            return

        question_id, option_ids, answer_ms = parsed_or_msg

        ok, result = await self._save_answer_and_score(
            pin=self.pin,
            player_id=self.player_auth["player_id"],
            client_id=self.player_auth["client_id"],
            question_id=question_id,
            option_ids=option_ids,
            answer_ms=answer_ms,
        )
        if not ok:
            await self.send_json({"type": "error", "message": result})
            return

        await self.send_json({"type": "answer_saved", **result["answer"]})
        await self._broadcast_answer_progress(result["question_id"])

        if result.get("reveal_question_id"):
            await self._broadcast_reveal(result["reveal_question_id"])
