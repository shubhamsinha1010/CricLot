"""Ephemeral live-room reactions (no persistence)."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field

ALLOWED_REACTION_EMOJIS: frozenset[str] = frozenset(
    {"🔥", "👏", "😱", "😂", "🏏", "⚡", "❤️", "🎉"}
)

# Minimum gap between accepted reactions per websocket connection
REACTION_COOLDOWN_SECONDS = 0.75


@dataclass
class ReactionRateLimiter:
    _last_at: dict[int, float] = field(default_factory=dict)

    def allow(self, connection_id: int) -> bool:
        now = time.monotonic()
        last = self._last_at.get(connection_id, 0.0)
        if now - last < REACTION_COOLDOWN_SECONDS:
            return False
        self._last_at[connection_id] = now
        return True

    def forget(self, connection_id: int) -> None:
        self._last_at.pop(connection_id, None)


reaction_rate_limiter = ReactionRateLimiter()


def parse_reaction_message(raw: str) -> str | None:
    """Return emoji if the client message is a valid reaction, else None."""
    import json

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    if payload.get("event") != "reaction":
        return None
    emoji = payload.get("emoji")
    if not isinstance(emoji, str) or emoji not in ALLOWED_REACTION_EMOJIS:
        return None
    return emoji


def build_reaction_event(emoji: str) -> dict:
    return {
        "event": "reaction",
        "emoji": emoji,
        "id": str(uuid.uuid4()),
        "at": time.time(),
    }
