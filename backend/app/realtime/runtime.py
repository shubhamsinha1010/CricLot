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
        """Forget an auction and wait for its timers to actually stop.

        Awaiting the cancellation matters on shutdown: a timer caught mid-query
        would otherwise still be unwinding while the event loop closes.
        """
        async with self._guard:
            runtime = self._runtimes.pop(auction_id, None)
        if runtime is None:
            return
        pending = [
            task
            for task in (runtime.timer_task, runtime.pause_task, runtime.reveal_task)
            if task is not None and not task.done()
        ]
        for task in pending:
            task.cancel()
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    async def clear(self) -> None:
        async with self._guard:
            ids = list(self._runtimes.keys())
        lot_passes.clear()
        auto_unsold_done.clear()
        for auction_id in ids:
            await self.drop(auction_id)


runtime_registry = RuntimeRegistry()

# lot_id -> team ids that passed.
# ponytail: in memory, a restart forgets passes (the lot timer still settles it).
lot_passes: dict[int, set[int]] = {}

# Auctions that already had their automatic unsold round (only one, or an
# unwanted player would loop forever).
# ponytail: in memory, a restart can grant one more round.
auto_unsold_done: set[int] = set()
