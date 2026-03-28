from __future__ import annotations

from apps.live_exam.transport import build_answer_progress_payload


class LivePlayHostActionMixin:
    def _host_group_name(self) -> str:
        return f"live_{self.pin}_play_host"

    def _players_group_name(self) -> str:
        return f"live_{self.pin}_play_players"

    async def _broadcast_answer_progress(self, question_id: int):
        prog = await self._get_answer_progress(self.pin, question_id)
        await self.channel_layer.group_send(
            self._host_group_name(),
            {
                "type": "play_event",
                "data": build_answer_progress_payload(
                    question_id=prog["question_id"],
                    answered_count=prog["answered_count"],
                    total_players=prog["total_players"],
                ),
            },
        )

    async def _broadcast_reveal(self, question_id: int):
        # Send host-specific reveal (includes per-player results) to host group.
        host_reveal = await self._get_reveal_payload(self.pin, question_id)
        await self.channel_layer.group_send(
            self._host_group_name(),
            {"type": "play_event", "data": host_reveal},
        )

        # Send player-appropriate reveal without host-only details.
        player_reveal = await self._get_player_reveal_payload(self.pin, question_id)
        await self.channel_layer.group_send(
            self._players_group_name(),
            {"type": "play_event", "data": player_reveal},
        )
