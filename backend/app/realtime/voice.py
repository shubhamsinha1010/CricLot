"""Ephemeral voice signaling for WebRTC mesh (no media through our server)."""

from __future__ import annotations

import json
from typing import Any

MAX_PEER_ID_LEN = 64
MAX_SIGNAL_CHARS = 24_000
MAX_NAME_LEN = 40


def parse_voice_message(raw: str) -> dict[str, Any] | None:
    """Validate inbound voice control / signal message from a client."""
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict) or payload.get("event") != "voice":
        return None

    kind = payload.get("type")
    peer_id = payload.get("peer_id")
    if not isinstance(kind, str) or not isinstance(peer_id, str):
        return None
    peer_id = peer_id.strip()
    if not peer_id or len(peer_id) > MAX_PEER_ID_LEN:
        return None

    if kind == "join":
        name = payload.get("name")
        if name is not None and not isinstance(name, str):
            return None
        if isinstance(name, str):
            name = name.strip()[:MAX_NAME_LEN] or None
        return {"event": "voice", "type": "join", "peer_id": peer_id, "name": name}

    if kind == "leave":
        return {"event": "voice", "type": "leave", "peer_id": peer_id}

    if kind == "signal":
        target = payload.get("to")
        data = payload.get("data")
        if not isinstance(target, str) or not target.strip():
            return None
        if not isinstance(data, dict):
            return None
        # Rough size guard — SDP/ICE blobs
        try:
            encoded = json.dumps(data)
        except (TypeError, ValueError):
            return None
        if len(encoded) > MAX_SIGNAL_CHARS:
            return None
        return {
            "event": "voice",
            "type": "signal",
            "peer_id": peer_id,
            "to": target.strip()[:MAX_PEER_ID_LEN],
            "data": data,
        }

    return None
