"""In-process pub/sub for auction WebSocket rooms.

Single-process MVP: O(subscribers) fan-out with JSON snapshots.
Redis pub/sub can replace this later without changing service APIs.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any

from fastapi import WebSocket
from starlette.websockets import WebSocketState

logger = logging.getLogger(__name__)


class AuctionHub:
    def __init__(self) -> None:
        self._rooms: dict[int, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, auction_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._rooms[auction_id].add(websocket)

    async def disconnect(self, auction_id: int, websocket: WebSocket) -> None:
        async with self._lock:
            subscribers = self._rooms.get(auction_id)
            if not subscribers:
                return
            subscribers.discard(websocket)
            if not subscribers:
                self._rooms.pop(auction_id, None)

    async def broadcast(self, auction_id: int, payload: dict[str, Any]) -> None:
        async with self._lock:
            subscribers = list(self._rooms.get(auction_id, set()))

        stale: list[WebSocket] = []
        for ws in subscribers:
            if ws.client_state != WebSocketState.CONNECTED:
                stale.append(ws)
                continue
            try:
                await ws.send_json(payload)
            except Exception:
                logger.debug("Dropping stale websocket for auction %s", auction_id, exc_info=True)
                stale.append(ws)

        if stale:
            async with self._lock:
                room = self._rooms.get(auction_id)
                if room:
                    for ws in stale:
                        room.discard(ws)
                    if not room:
                        self._rooms.pop(auction_id, None)


auction_hub = AuctionHub()
