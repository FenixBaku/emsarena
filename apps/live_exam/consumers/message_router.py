from __future__ import annotations

from django.conf import settings
from django.utils.translation import pgettext

from .connection import _WS_MSG_SCOPE, _record_rate_limit_hit, logger


class LiveSocketEventMixin:
    async def lobby_event(self, event):
        # view -> group_send(..., {"type":"lobby_event","data":{...}})
        await self.send_json(event.get("data") or {})

    async def play_event(self, event):
        # view -> group_send(... {"type":"play_event","data":{...}})
        await self.send_json(event.get("data") or {})


class LivePlayMessageRouterMixin(LiveSocketEventMixin):
    async def receive_json(self, data, **kwargs):
        # Per-connection general message rate limit (flood protection)
        player_key = self._rate_limit_key()
        is_msg_limited, msg_retry_after = await _record_rate_limit_hit(
            _WS_MSG_SCOPE,
            settings.LIVE_WS_MSG_RATE_LIMIT,
            self.pin,
            player_key,
        )
        if is_msg_limited:
            logger.warning(
                "WebSocket message flood blocked",
                extra={"pin": self.pin, "player_key": player_key, "retry_after": msg_retry_after},
            )
            await self.send_json({"type": "error", "message": pgettext("live_exam.consumer.error", "rate_limited")})
            return

        if (data or {}).get("type") != "answer":
            return

        await self._handle_answer_message(data)
