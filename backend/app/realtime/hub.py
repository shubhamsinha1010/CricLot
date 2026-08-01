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
        # Voice mesh: auction_id -> peer_id -> websocket
        self._voice_peers: dict[int, dict[str, WebSocket]] = defaultdict(dict)
        self._lock = asyncio.Lock()

    async def connect(self, auction_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._rooms[auction_id].add(websocket)

    async def disconnect(self, auction_id: int, websocket: WebSocket) -> None:
        async with self._lock:
            subscribers = self._rooms.get(auction_id)
            if subscribers:
                subscribers.discard(websocket)
                if not subscribers:
                    self._rooms.pop(auction_id, None)
            peers = self._voice_peers.get(auction_id)
            if peers:
                stale = [pid for pid, ws in peers.items() if ws is websocket]
                for pid in stale:
                    peers.pop(pid, None)
                if not peers:
                    self._voice_peers.pop(auction_id, None)

    async def register_voice_peer(
        self, auction_id: int, peer_id: str, websocket: WebSocket
    ) -> None:
        async with self._lock:
            self._voice_peers[auction_id][peer_id] = websocket

    async def unregister_voice_peer(self, auction_id: int, peer_id: str) -> None:
        async with self._lock:
            peers = self._voice_peers.get(auction_id)
            if not peers:
                return
            peers.pop(peer_id, None)
            if not peers:
                self._voice_peers.pop(auction_id, None)

    async def send_to_voice_peer(
        self, auction_id: int, peer_id: str, payload: dict[str, Any]
    ) -> None:
        async with self._lock:
            ws = self._voice_peers.get(auction_id, {}).get(peer_id)
        if ws is None or ws.client_state != WebSocketState.CONNECTED:
            return
        try:
            await ws.send_json(payload)
        except Exception:
            logger.debug(
                "Dropping stale voice peer %s for auction %s",
                peer_id,
                auction_id,
                exc_info=True,
            )
            await self.unregister_voice_peer(auction_id, peer_id)

    async def broadcast(self, auction_id: int, payload: dict[str, Any]) -> None:
        async with self._lock:
            subscribers = list(self._rooms.get(auction_id, set()))

        async def _send(ws: WebSocket) -> WebSocket | None:
            if ws.client_state != WebSocketState.CONNECTED:
                return ws
            try:
                await ws.send_json(payload)
                return None
            except Exception:
                logger.debug(
                    "Dropping stale websocket for auction %s", auction_id, exc_info=True
                )
                return ws

        results = await asyncio.gather(*(_send(ws) for ws in subscribers))
        stale = [ws for ws in results if ws is not None]

        if stale:
            async with self._lock:
                room = self._rooms.get(auction_id)
                if room:
                    for ws in stale:
                        room.discard(ws)
                    if not room:
                        self._rooms.pop(auction_id, None)


auction_hub = AuctionHub()
