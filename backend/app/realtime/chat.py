"""Ephemeral auction-room group chat (in-memory ring buffer, no DB)."""

from __future__ import annotations

import json
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any

MAX_CHAT_CHARS = 280
MAX_NAME_CHARS = 40
CHAT_HISTORY_LIMIT = 80
CHAT_COOLDOWN_SECONDS = 1.0


@dataclass
class ChatRateLimiter:
    _last_at: dict[int, float] = field(default_factory=dict)

    def allow(self, connection_id: int) -> bool:
        now = time.monotonic()
        last = self._last_at.get(connection_id, 0.0)
        if now - last < CHAT_COOLDOWN_SECONDS:
            return False
        self._last_at[connection_id] = now
        return True

    def forget(self, connection_id: int) -> None:
        self._last_at.pop(connection_id, None)


@dataclass
class ChatRoomStore:
    _rooms: dict[int, deque[dict[str, Any]]] = field(
        default_factory=lambda: defaultdict(
            lambda: deque(maxlen=CHAT_HISTORY_LIMIT)
        )
    )

    def append(self, auction_id: int, message: dict[str, Any]) -> None:
        self._rooms[auction_id].append(message)

    def history(self, auction_id: int) -> list[dict[str, Any]]:
        return list(self._rooms.get(auction_id, ()))


chat_rate_limiter = ChatRateLimiter()
chat_store = ChatRoomStore()


def parse_chat_message(raw: str) -> dict[str, str] | None:
    """Return cleaned text + name if valid chat inbound, else None."""
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict) or payload.get("event") != "chat":
        return None
    text = payload.get("text")
    if not isinstance(text, str):
        return None
    text = " ".join(text.split()).strip()
    if not text or len(text) > MAX_CHAT_CHARS:
        return None
    name = payload.get("name")
    if name is None:
        display = "Guest"
    elif isinstance(name, str):
        display = " ".join(name.split()).strip()[:MAX_NAME_CHARS] or "Guest"
    else:
        return None
    return {"text": text, "name": display}


def build_chat_event(*, text: str, name: str) -> dict[str, Any]:
    return {
        "event": "chat",
        "id": str(uuid.uuid4()),
        "text": text,
        "name": name,
        "at": time.time(),
    }


def build_chat_history_event(auction_id: int) -> dict[str, Any]:
    return {
        "event": "chat_history",
        "messages": chat_store.history(auction_id),
    }


def accept_chat(auction_id: int, *, text: str, name: str) -> dict[str, Any]:
    event = build_chat_event(text=text, name=name)
    chat_store.append(auction_id, event)
    return event
