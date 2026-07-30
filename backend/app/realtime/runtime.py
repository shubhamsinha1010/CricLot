"""Per-auction in-memory runtime: mutual exclusion + server-side timer.

Correctness for concurrent bids does not rely on SQLite row locks.
Each auction serializes mutations through an asyncio.Lock (MVP: one process).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class AuctionRuntime:
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    timer_task: asyncio.Task[None] | None = None
    pause_task: asyncio.Task[None] | None = None
    reveal_task: asyncio.Task[None] | None = None
    ends_at: datetime | None = None
    pause_ends_at: datetime | None = None
    reveal_ends_at: datetime | None = None


class RuntimeRegistry:
    def __init__(self) -> None:
        self._runtimes: dict[int, AuctionRuntime] = {}
        self._guard = asyncio.Lock()

    async def get(self, auction_id: int) -> AuctionRuntime:
        async with self._guard:
            runtime = self._runtimes.get(auction_id)
            if runtime is None:
                runtime = AuctionRuntime()
                self._runtimes[auction_id] = runtime
            return runtime

    async def drop(self, auction_id: int) -> None:
        async with self._guard:
            runtime = self._runtimes.pop(auction_id, None)
        if runtime and runtime.timer_task and not runtime.timer_task.done():
            runtime.timer_task.cancel()
        if runtime and runtime.pause_task and not runtime.pause_task.done():
            runtime.pause_task.cancel()
        if runtime and runtime.reveal_task and not runtime.reveal_task.done():
            runtime.reveal_task.cancel()

    async def clear(self) -> None:
        async with self._guard:
            ids = list(self._runtimes.keys())
        for auction_id in ids:
            await self.drop(auction_id)


runtime_registry = RuntimeRegistry()
