from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .connection import LiveLobbyConnectionMixin, LivePlayConnectionMixin, LiveSessionSocketAuthMixin
from .host_actions import LivePlayHostActionMixin
from .message_router import LivePlayMessageRouterMixin, LiveSocketEventMixin
from .player_actions import LivePlayPlayerActionMixin
from .state_sync import LiveLobbyStateSyncMixin, LivePlayStateSyncMixin


class LiveLobbyConsumer(
    LiveSessionSocketAuthMixin,
    LiveSocketEventMixin,
    LiveLobbyStateSyncMixin,
    LiveLobbyConnectionMixin,
    AsyncJsonWebsocketConsumer,
):
    """
    Wait room / lobby websocket.
    """


class LivePlayConsumer(
    LiveSessionSocketAuthMixin,
    LivePlayStateSyncMixin,
    LivePlayHostActionMixin,
    LivePlayPlayerActionMixin,
    LivePlayMessageRouterMixin,
    LivePlayConnectionMixin,
    AsyncJsonWebsocketConsumer,
):
    """
    Live exam play websocket for players and the host.
    """


__all__ = [
    "LiveLobbyConsumer",
    "LivePlayConsumer",
]
