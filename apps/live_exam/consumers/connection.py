from __future__ import annotations

import logging
from typing import Any

from django.conf import settings

from asgiref.sync import sync_to_async
from channels.db import database_sync_to_async

from apps.live_exam.auth import PLAYER_COOKIE_NAME, authorize_socket_connection
from core.rate_limit import record_rate_limit_hit

logger = logging.getLogger("live_exam.ws.rate_limit")

# Rate limit scope identifiers
_WS_CONNECT_SCOPE = "live_exam.ws.connect"
_WS_MSG_SCOPE = "live_exam.ws.message"
_WS_ANSWER_SCOPE = "live_exam.ws.answer"

# Async wrapper for the synchronous rate limit helper
_record_rate_limit_hit = sync_to_async(record_rate_limit_hit, thread_sensitive=False)


def _get_scope_ip(scope) -> str:
    """Extract client IP from the ASGI WebSocket scope."""
    client = scope.get("client")
    if client and isinstance(client, (list, tuple)) and len(client) >= 1:
        return str(client[0])
    return "unknown"


class LiveSessionSocketAuthMixin:
    @database_sync_to_async
    def _authorize_connection(
        self,
        pin: str,
        user_id: int | None,
        token: str | None,
        *,
        allow_anonymous: bool = False,
    ) -> dict[str, Any] | None:
        return authorize_socket_connection(pin=pin, user_id=user_id, token=token, allow_anonymous=allow_anonymous)

    async def _authorize_scope(self, pin: str, *, allow_anonymous: bool = False) -> dict[str, Any] | None:
        user = self.scope.get("user")
        user_id = user.id if getattr(user, "is_authenticated", False) else None
        token = (self.scope.get("cookies") or {}).get(PLAYER_COOKIE_NAME)
        return await self._authorize_connection(pin, user_id, token, allow_anonymous=allow_anonymous)


class LiveLobbyConnectionMixin:
    async def connect(self):
        self.pin = self.scope["url_route"]["kwargs"]["pin"]
        self.group_name = f"live_{self.pin}_lobby"
        client_ip = _get_scope_ip(self.scope)

        # Rate-limit reconnect flooding per IP+PIN
        is_limited, retry_after = await _record_rate_limit_hit(
            _WS_CONNECT_SCOPE,
            settings.LIVE_WS_CONNECT_RATE_LIMIT,
            client_ip,
            self.pin,
        )
        if is_limited:
            logger.warning(
                "WebSocket connect flood blocked on lobby",
                extra={"pin": self.pin, "ip": client_ip, "retry_after": retry_after},
            )
            await self.close(code=4429)
            return

        self.auth_context = await self._authorize_scope(self.pin, allow_anonymous=True)
        if self.auth_context is None:
            await self.close(code=4401)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        # Send current lobby state immediately after connection.
        state = await self._get_lobby_state(self.pin)
        await self.send_json(state)

    async def disconnect(self, close_code):
        await self.channel_layer.group_discard(self.group_name, self.channel_name)


class LivePlayConnectionMixin:
    async def connect(self):
        self.pin = self.scope["url_route"]["kwargs"]["pin"]
        client_ip = _get_scope_ip(self.scope)

        # Rate-limit reconnect flooding per IP+PIN
        is_limited, retry_after = await _record_rate_limit_hit(
            _WS_CONNECT_SCOPE,
            settings.LIVE_WS_CONNECT_RATE_LIMIT,
            client_ip,
            self.pin,
        )
        if is_limited:
            logger.warning(
                "WebSocket connect flood blocked on play",
                extra={"pin": self.pin, "ip": client_ip, "retry_after": retry_after},
            )
            await self.close(code=4429)
            return

        self.auth_context = await self._authorize_scope(self.pin)
        self.player_auth = self.auth_context if self.auth_context and self.auth_context["role"] == "player" else None
        if self.auth_context is None:
            await self.close(code=4401)
            return

        # Host and players join separate channel-layer groups so that
        # host-only events never reach players.
        if self.auth_context.get("role") == "host":
            self.play_group = self._host_group_name()
        else:
            self.play_group = self._players_group_name()

        await self.channel_layer.group_add(self.play_group, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        play_group = getattr(self, "play_group", None)
        if play_group:
            await self.channel_layer.group_discard(play_group, self.channel_name)
