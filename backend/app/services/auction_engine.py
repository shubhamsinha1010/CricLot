"""Auction lifecycle engine.

Patterns in play (only where they earn their keep):
- State machine: auction + lot status transitions are explicit and rejected otherwise
- Repository: persistence isolated from rules
- In-process lock + timer: concurrency-safe bids without Redis (MVP)

Optimization notes (self-reviewed):
- One selectinload graph per mutation/snapshot — no N+1 on teams/lots/bids
- Timer is asyncio sleep to absolute ends_at, cancelled on bid (no polling)
- Broadcast sends one JSON snapshot; payload size is fine for <50 teams
- Bid path holds auction lock only for DB mutation, then broadcasts outside lock waiters
"""

from __future__ import annotations

import asyncio
import logging
import random
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import get_settings
from app.core.enums import AuctionStatus, LotStatus, PlayerOrderMode
from app.core.exceptions import (
    AuctionRuleError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationAppError,
)
from app.db.session import SessionLocal
from app.models import Auction, AuctionLot, Bid, Team
from app.models.player import Player
from app.realtime.hub import auction_hub
from app.realtime.runtime import auto_unsold_done, lot_passes, runtime_registry
from app.repositories import AuctionRepository, TeamRepository
from app.schemas import AuctionCreated, AuctionState, BidCreate
from app.services.state_builder import (
    build_auction_state,
    build_bid_placed_patch,
    ensure_utc,
    max_affordable_bid,
    same_instant,
    slots_after_purchase,
    squad_count,
    utc_now,
)

logger = logging.getLogger(__name__)


def order_players_for_auction(
    players: list[Player],
    *,
    mode: str,
    role_order: str,
) -> list[Player]:
    """Build lot sequence: fully random, or by role preference (shuffled within role)."""
    pool = list(players)
    if mode != PlayerOrderMode.BY_ROLE:
        random.shuffle(pool)
        return pool

    buckets: dict[str, list[Player]] = {}
    for player in pool:
        buckets.setdefault(player.role, []).append(player)
    for group in buckets.values():
        random.shuffle(group)

    ordered: list[Player] = []
    seen_roles: set[str] = set()
    for raw in role_order.split(","):
        role = raw.strip().lower()
        if not role or role in seen_roles:
            continue
        seen_roles.add(role)
        ordered.extend(buckets.pop(role, []))
    for leftover in buckets.values():
        ordered.extend(leftover)
    return ordered


class AuctionEngine:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._auctions = AuctionRepository(session)
        self._teams = TeamRepository(session)

    # ----- setup -----

    async def create_for_tournament(self, tournament_id: int) -> AuctionCreated:
        existing = await self._auctions.get_for_tournament(tournament_id)
        if existing is not None:
            raise ConflictError("Auction already exists for this tournament")

        from app.repositories import TournamentRepository

        tournament = await TournamentRepository(self._session).get_with_relations(tournament_id)
        if tournament is None:
            raise NotFoundError("Tournament not found")
        if not tournament.players:
            raise ValidationAppError("Need at least 1 registered player")

        auction = Auction(tournament_id=tournament.id, status=AuctionStatus.PENDING)
        auction = await self._auctions.create(auction)

        ordered = order_players_for_auction(
            list(tournament.players),
            mode=tournament.player_order_mode,
            role_order=tournament.role_order,
        )
        lots = [
            AuctionLot(
                auction_id=auction.id,
                player_id=player.id,
                sequence=index,
                status=LotStatus.QUEUED,
                opening_price=player.base_price,
                current_price=player.base_price,
            )
            for index, player in enumerate(ordered, start=1)
        ]
        await self._auctions.add_lots(lots)
        return AuctionCreated(
            id=auction.id,
            tournament_id=auction.tournament_id,
            status=AuctionStatus.PENDING,
            lot_count=len(lots),
        )

    async def rebuild_pending_lots(self, tournament_id: int) -> AuctionCreated:
        """Replace queued lots after the player pool changes (pending auctions only)."""
        from sqlalchemy import delete

        from app.repositories import TournamentRepository

        tournament = await TournamentRepository(self._session).get_with_relations(
            tournament_id
        )
        if tournament is None:
            raise NotFoundError("Tournament not found")
        if not tournament.players:
            raise ValidationAppError("Need at least 1 registered player")
        auction = tournament.auction
        if auction is None:
            return await self.create_for_tournament(tournament_id)
        if auction.status != AuctionStatus.PENDING:
            raise ConflictError("Cannot rebuild lots after the auction has started")

        auction.current_lot_id = None
        await self._session.flush()
        await self._session.execute(
            delete(AuctionLot).where(AuctionLot.auction_id == auction.id)
        )
        await self._session.flush()

        ordered = order_players_for_auction(
            list(tournament.players),
            mode=tournament.player_order_mode,
            role_order=tournament.role_order,
        )
        lots = [
            AuctionLot(
                auction_id=auction.id,
                player_id=player.id,
                sequence=index,
                status=LotStatus.QUEUED,
                opening_price=player.base_price,
                current_price=player.base_price,
            )
            for index, player in enumerate(ordered, start=1)
        ]
        await self._auctions.add_lots(lots)
        return AuctionCreated(
            id=auction.id,
            tournament_id=auction.tournament_id,
            status=AuctionStatus.PENDING,
            lot_count=len(lots),
        )

    # ----- control -----

    async def start(self, auction_id: int) -> AuctionState:
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            auction = await self._load(auction_id)
            if auction.status == AuctionStatus.LIVE:
                return build_auction_state(auction)
            if auction.status == AuctionStatus.COMPLETED:
                raise ConflictError("Auction already completed")
            if auction.status == AuctionStatus.PAUSED:
                raise ConflictError("Use resume for a paused auction")
            if len(auction.tournament.teams) < 2:
                raise ValidationAppError("Need at least 2 teams before starting")

            auction.status = AuctionStatus.LIVE
            auction.started_at = utc_now()
            await self._open_next_lot(auction)
            await self._session.flush()
            auction = await self._load(auction_id)
            state = build_auction_state(auction)
            await self._arm_timer_locked(auction_id, auction)
        await self._publish(auction_id, state, event="auction_started")
        return state

    async def reauction_unsold(self, auction_id: int) -> AuctionState:
        """Queue unsold lots for another round and open the first one (host only)."""
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            await self._cancel_timer(runtime)
            await self._cancel_pause_timer(runtime)
            await self._cancel_reveal_timer(runtime)
            auction = await self._load(auction_id)
            if auction.status != AuctionStatus.COMPLETED:
                raise ConflictError("Unsold re-auction is only available after the auction finishes")

            unsold = [lot for lot in auction.lots if lot.status == LotStatus.UNSOLD]
            if not unsold:
                raise ConflictError("There are no unsold players left to re-auction")
            if self._all_squads_full(auction):
                raise ConflictError("All squads are full — no room for another unsold round")

            await self._requeue_unsold(auction, unsold)

            auction.status = AuctionStatus.LIVE
            auction.completed_at = None
            auction.current_lot_id = None
            auction.paused_by_team_id = None
            auction.pause_ends_at = None
            auction.lot_seconds_remaining = None
            auction.reveal_ends_at = None
            if auction.started_at is None:
                auction.started_at = utc_now()

            await self._open_next_lot(auction)
            await self._session.flush()
            auction = await self._load(auction_id)
            state = build_auction_state(auction)
            await self._arm_timer_locked(auction_id, auction)
        await self._publish(auction_id, state, event="unsold_round_started")
        return state

    async def _requeue_unsold(self, auction: Auction, unsold: list[AuctionLot]) -> None:
        """Put unsold lots back in the queue, shuffled, after the sold ones."""
        # Bids are not eager-loaded on every lot (hot path); hydrate before clear.
        await self._session.execute(
            select(AuctionLot)
            .where(AuctionLot.id.in_([lot.id for lot in unsold]))
            .options(selectinload(AuctionLot.bids))
        )
        for lot in unsold:
            lot.bids.clear()
            lot.status = LotStatus.QUEUED
            lot.leading_team_id = None
            lot.sold_to_team_id = None
            lot.sold_price = None
            lot.opened_at = None
            lot.ends_at = None
            lot.closed_at = None
            lot.current_price = lot.opening_price

        # Resequence after sold lots without clashing unique (auction_id, sequence).
        ceiling = max(lot.sequence for lot in auction.lots) + len(unsold) + 10
        for index, lot in enumerate(unsold):
            lot.sequence = ceiling + index
        await self._session.flush()

        random.shuffle(unsold)
        sold_max = max(
            (lot.sequence for lot in auction.lots if lot.status == LotStatus.SOLD),
            default=0,
        )
        for index, lot in enumerate(unsold, start=1):
            lot.sequence = sold_max + index

    async def pause(self, auction_id: int) -> AuctionState:
        return await self._pause(auction_id, team_id=None)

    async def pause_by_team(self, auction_id: int, *, team_id: int) -> AuctionState:
        return await self._pause(auction_id, team_id=team_id)

    async def _pause(self, auction_id: int, *, team_id: int | None) -> AuctionState:
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            await self._cancel_timer(runtime)
            await self._cancel_pause_timer(runtime)
            await self._cancel_reveal_timer(runtime)
            auction = await self._load(auction_id)
            if auction.status != AuctionStatus.LIVE:
                raise AuctionRuleError("Only a live auction can be paused")
            if auction.reveal_ends_at is not None:
                raise AuctionRuleError("Wait for the sold/unsold reveal to finish")
            lot = auction.current_lot
            if lot is None or lot.status != LotStatus.OPEN:
                raise AuctionRuleError("No open lot to pause")

            if team_id is not None:
                team = next((t for t in auction.tournament.teams if t.id == team_id), None)
                if team is None:
                    raise ForbiddenError("Team does not belong to this auction")
                if team.pause_uses_remaining <= 0:
                    raise AuctionRuleError("No pauses remaining for your team")
                team.pause_uses_remaining -= 1
                auction.paused_by_team_id = team.id
            else:
                auction.paused_by_team_id = None

            lot = auction.current_lot
            remaining = auction.tournament.hold_seconds
            if lot and lot.status == LotStatus.OPEN and lot.ends_at is not None:
                ends = ensure_utc(lot.ends_at)
                if ends is not None:
                    remaining = max(1, int((ends - utc_now()).total_seconds()))
                lot.ends_at = None

            auction.status = AuctionStatus.PAUSED
            auction.lot_seconds_remaining = remaining
            if team_id is not None:
                # Team pause auto-resumes after the configured hold.
                pause_seconds = get_settings().pause_duration_seconds
                auction.pause_ends_at = utc_now() + timedelta(seconds=pause_seconds)
            else:
                # Host pause stays until the host resumes.
                auction.pause_ends_at = None
            await self._session.flush()
            auction = await self._load(auction_id)
            state = build_auction_state(auction)
            if team_id is not None:
                await self._arm_pause_timer_locked(auction_id, auction)
        await self._publish(auction_id, state, event="auction_paused")
        return state

    async def resume(self, auction_id: int, *, as_host: bool = False) -> AuctionState:
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            await self._cancel_pause_timer(runtime)
            auction = await self._load(auction_id)
            if auction.status != AuctionStatus.PAUSED:
                raise ConflictError("Only a paused auction can be resumed")
            host_pause = auction.pause_ends_at is None and auction.paused_by_team_id is None
            if host_pause and not as_host:
                raise ForbiddenError("Only the host can resume this pause")
            state = await self._resume_locked(auction_id, auction)
        await self._publish(auction_id, state, event="auction_resumed")
        return state

    async def _resume_locked(self, auction_id: int, auction: Auction) -> AuctionState:
        remaining = auction.lot_seconds_remaining or auction.tournament.hold_seconds
        auction.status = AuctionStatus.LIVE
        auction.pause_ends_at = None
        auction.paused_by_team_id = None
        auction.lot_seconds_remaining = None
        lot = auction.current_lot
        if lot and lot.status == LotStatus.OPEN:
            lot.ends_at = utc_now() + timedelta(seconds=remaining)
        await self._session.flush()
        auction = await self._load(auction_id)
        state = build_auction_state(auction)
        await self._arm_timer_locked(auction_id, auction)
        return state

    async def place_bid(
        self, auction_id: int, *, team_id: int, payload: BidCreate
    ) -> AuctionState:
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            auction = await self._load(auction_id)
            await self._catch_up_expired_locked(auction)
            auction = await self._load(auction_id)
            if auction.status != AuctionStatus.LIVE:
                raise AuctionRuleError("Auction is not live")

            lot = auction.current_lot
            if lot is None or lot.status != LotStatus.OPEN:
                raise AuctionRuleError("No open lot to bid on")

            team = next((t for t in auction.tournament.teams if t.id == team_id), None)
            if team is None:
                raise ForbiddenError("Team does not belong to this auction")

            self._validate_bid(auction, lot, team, payload.amount)
            amount = payload.amount or self._minimum_bid(auction, lot)

            bid = Bid(lot_id=lot.id, team_id=team.id, amount=amount)
            await self._auctions.add_bid(bid)

            lot.current_price = amount
            lot.leading_team_id = team.id
            lot.ends_at = utc_now() + timedelta(seconds=auction.tournament.hold_seconds)
            await self._session.flush()

            # Refresh graph for accurate recent_bids in snapshot
            auction = await self._load(auction_id)
            state = build_auction_state(auction)
            await self._arm_timer_locked(auction_id, auction)
        await self._publish_bid_placed(auction_id, state)
        return state

    async def pass_lot(self, auction_id: int, *, team_id: int) -> AuctionState:
        """Record a team's pass; once every team able to bid has passed, go unsold."""
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            auction = await self._load(auction_id)
            await self._catch_up_expired_locked(auction)
            auction = await self._load(auction_id)
            if auction.status != AuctionStatus.LIVE:
                raise AuctionRuleError("Auction is not live")
            lot = auction.current_lot
            if lot is None or lot.status != LotStatus.OPEN:
                raise AuctionRuleError("No open lot to pass on")
            if lot.leading_team_id is not None:
                raise AuctionRuleError("Bidding has started on this player")
            if all(team.id != team_id for team in auction.tournament.teams):
                raise ForbiddenError("Team does not belong to this auction")

            passed = lot_passes.setdefault(lot.id, set())
            passed.add(team_id)
            state = build_auction_state(auction)
            event = "lot_passed"
            if all(team.id in passed for team in state.teams if team.can_bid):
                await self._cancel_timer(runtime)
                state = await self._settle_current_lot(auction)
                auction = await self._load(auction_id)
                if auction.reveal_ends_at is not None:
                    await self._arm_reveal_timer_locked(auction_id, auction)
                elif auction.status == AuctionStatus.LIVE:
                    await self._arm_timer_locked(auction_id, auction)
                event = "lot_settled"
        await self._publish(auction_id, state, event=event)
        return state

    async def force_settle_current(self, auction_id: int) -> AuctionState:
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            await self._cancel_timer(runtime)
            await self._cancel_pause_timer(runtime)
            await self._cancel_reveal_timer(runtime)
            auction = await self._load(auction_id)
            if auction.status not in {AuctionStatus.LIVE, AuctionStatus.PAUSED}:
                raise ConflictError("Auction is not active")
            # Force-settle clears an active pause.
            auction.status = AuctionStatus.LIVE
            auction.pause_ends_at = None
            auction.paused_by_team_id = None
            auction.lot_seconds_remaining = None
            state = await self._settle_current_lot(auction)
            auction = await self._load(auction_id)
            if auction.reveal_ends_at is not None:
                await self._arm_reveal_timer_locked(auction_id, auction)
            elif auction.status == AuctionStatus.LIVE:
                await self._arm_timer_locked(auction_id, auction)
        await self._publish(auction_id, state, event="lot_settled")
        return state

    async def nominate_lot(self, auction_id: int, lot_id: int) -> AuctionState:
        """Move a queued lot to the front so it opens next."""
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            auction = await self._load(auction_id)
            self._require_queue_editable(auction)
            lot = self._queued_lot_or_raise(auction, lot_id)
            queued = [item for item in auction.lots if item.status == LotStatus.QUEUED]
            ordered = [lot] + [item for item in queued if item.id != lot.id]
            await self._resequence_queued(auction, ordered)
            await self._session.flush()
            auction = await self._load(auction_id)
            state = build_auction_state(auction)
        await self._publish(auction_id, state, event="queue_updated")
        return state

    async def skip_queued_lot(self, auction_id: int, lot_id: int) -> AuctionState:
        """Mark a queued player unsold without putting them on the block."""
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            auction = await self._load(auction_id)
            self._require_queue_editable(auction)
            lot = self._queued_lot_or_raise(auction, lot_id)
            now = utc_now()
            lot.status = LotStatus.UNSOLD
            lot.closed_at = now
            lot.ends_at = None
            lot.leading_team_id = None
            await self._session.flush()
            self._maybe_finish_after_queue_change(auction)
            await self._session.flush()
            auction = await self._load(auction_id)
            state = build_auction_state(auction)
        await self._publish(auction_id, state, event="queue_updated")
        return state

    async def skip_all_queued(self, auction_id: int) -> AuctionState:
        """Mark every queued player unsold (does not touch the open lot)."""
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            auction = await self._load(auction_id)
            self._require_queue_editable(auction)
            queued = [item for item in auction.lots if item.status == LotStatus.QUEUED]
            if not queued:
                raise AuctionRuleError("No queued players to skip")
            now = utc_now()
            for lot in queued:
                lot.status = LotStatus.UNSOLD
                lot.closed_at = now
                lot.ends_at = None
                lot.leading_team_id = None
            await self._session.flush()
            self._maybe_finish_after_queue_change(auction)
            await self._session.flush()
            auction = await self._load(auction_id)
            state = build_auction_state(auction)
        await self._publish(auction_id, state, event="queue_updated")
        return state

    async def reorder_queue(self, auction_id: int, lot_ids: list[int]) -> AuctionState:
        """Set the full upcoming queue order (permutation of queued lot ids)."""
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            auction = await self._load(auction_id)
            self._require_queue_editable(auction)
            queued = [item for item in auction.lots if item.status == LotStatus.QUEUED]
            queued_by_id = {item.id: item for item in queued}
            if len(lot_ids) != len(queued) or set(lot_ids) != set(queued_by_id):
                raise ValidationAppError(
                    "lot_ids must list every queued lot exactly once"
                )
            if len(lot_ids) != len(set(lot_ids)):
                raise ValidationAppError("lot_ids must not contain duplicates")
            ordered = [queued_by_id[item_id] for item_id in lot_ids]
            await self._resequence_queued(auction, ordered)
            await self._session.flush()
            auction = await self._load(auction_id)
            state = build_auction_state(auction)
        await self._publish(auction_id, state, event="queue_updated")
        return state

    async def get_state(self, auction_id: int) -> AuctionState:
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            auction = await self._load(auction_id)
            event = "state"
            if (
                auction.status == AuctionStatus.PAUSED
                and auction.pause_ends_at is not None
                and ensure_utc(auction.pause_ends_at) is not None
                and ensure_utc(auction.pause_ends_at) <= utc_now()
            ):
                await self._cancel_pause_timer(runtime)
                state = await self._resume_locked(auction_id, auction)
                event = "auction_resumed"
            else:
                changed = await self._catch_up_expired_locked(auction)
                auction = await self._load(auction_id)
                if auction.status == AuctionStatus.LIVE:
                    if auction.reveal_ends_at is not None:
                        await self._ensure_reveal_timer_armed_locked(auction_id, auction)
                    else:
                        await self._ensure_timer_armed_locked(auction_id, auction)
                elif auction.status == AuctionStatus.PAUSED:
                    await self._ensure_pause_timer_armed_locked(auction_id, auction)
                state = build_auction_state(auction)
                if changed:
                    lot = auction.current_lot
                    if lot and lot.status in {LotStatus.SOLD, LotStatus.UNSOLD}:
                        event = "lot_settled"
                    else:
                        event = "lot_opened"
                else:
                    event = ""
        if event:
            await self._publish(auction_id, state, event=event)
        return state

    async def restore_timers(self) -> int:
        """Re-arm timers after process restart; settle any lots already overdue."""
        live_ids = await self._auctions.list_live_ids()
        restored = 0
        for auction_id in live_ids:
            await self.get_state(auction_id)
            restored += 1
        return restored

    # ----- internals -----

    async def _load(self, auction_id: int) -> Auction:
        auction = await self._auctions.get_with_state(auction_id)
        if auction is None:
            raise NotFoundError("Auction not found")
        return auction

    def _minimum_bid(self, auction: Auction, lot: AuctionLot) -> int:
        if lot.leading_team_id is None:
            return lot.opening_price
        return lot.current_price + auction.tournament.bid_increment

    def _validate_bid(
        self, auction: Auction, lot: AuctionLot, team: Team, amount: int | None
    ) -> None:
        if lot.leading_team_id == team.id:
            raise AuctionRuleError("You are already the leading bidder")

        min_amount = self._minimum_bid(auction, lot)
        resolved = amount if amount is not None else min_amount
        if resolved < min_amount:
            raise AuctionRuleError(f"Minimum bid is {min_amount}")
        if squad_count(team) >= auction.tournament.max_squad_size:
            raise AuctionRuleError("Squad is full")

        reserve = auction.tournament.default_base_price
        max_allowed = max_affordable_bid(
            team,
            max_squad_size=auction.tournament.max_squad_size,
            reserve_per_slot=reserve,
        )
        if resolved > max_allowed:
            keep = slots_after_purchase(
                team, max_squad_size=auction.tournament.max_squad_size
            )
            if keep <= 0:
                raise AuctionRuleError("Insufficient budget")
            raise AuctionRuleError(
                f"Must keep {keep * reserve}L for {keep} remaining squad "
                f"slot{'s' if keep != 1 else ''} at base ({reserve}L each); "
                f"max bid is {max_allowed}L"
            )

    @staticmethod
    def _all_squads_full(auction: Auction) -> bool:
        teams = auction.tournament.teams
        if not teams:
            return False
        max_size = auction.tournament.max_squad_size
        return all(squad_count(team) >= max_size for team in teams)

    @staticmethod
    def _require_queue_editable(auction: Auction) -> None:
        if auction.status == AuctionStatus.COMPLETED:
            raise ConflictError("Cannot change the queue after the auction finishes")
        if auction.status not in {
            AuctionStatus.PENDING,
            AuctionStatus.LIVE,
            AuctionStatus.PAUSED,
        }:
            raise ConflictError("Auction queue cannot be edited in this state")

    def _maybe_finish_after_queue_change(self, auction: Auction) -> None:
        """Complete the auction when queue edits leave nothing left to sell."""
        has_queued = any(item.status == LotStatus.QUEUED for item in auction.lots)
        current = auction.current_lot
        revealing = auction.reveal_ends_at is not None
        open_or_reveal = revealing or (
            current is not None and current.status == LotStatus.OPEN
        )
        if (
            auction.status in {AuctionStatus.LIVE, AuctionStatus.PAUSED}
            and not has_queued
            and not open_or_reveal
        ):
            self._complete_auction(auction, mark_remaining_unsold=False)
        elif (
            auction.status in {AuctionStatus.LIVE, AuctionStatus.PAUSED}
            and self._all_squads_full(auction)
            and not open_or_reveal
        ):
            self._complete_auction(auction, mark_remaining_unsold=True)

    @staticmethod
    def _queued_lot_or_raise(auction: Auction, lot_id: int) -> AuctionLot:
        lot = next((item for item in auction.lots if item.id == lot_id), None)
        if lot is None:
            raise NotFoundError("Lot not found")
        if lot.status != LotStatus.QUEUED:
            raise AuctionRuleError("Only queued players can be nominated or skipped")
        return lot

    async def _resequence_queued(
        self, auction: Auction, ordered_queued: list[AuctionLot]
    ) -> None:
        """Rewrite sequences for queued lots without clashing the unique constraint."""
        if not ordered_queued:
            return
        ceiling = max(lot.sequence for lot in auction.lots) + len(ordered_queued) + 10
        for index, lot in enumerate(ordered_queued):
            lot.sequence = ceiling + index
        await self._session.flush()
        anchor = max(
            (
                lot.sequence
                for lot in auction.lots
                if lot.status != LotStatus.QUEUED
            ),
            default=0,
        )
        for index, lot in enumerate(ordered_queued, start=1):
            lot.sequence = anchor + index

    def _complete_auction(self, auction: Auction, *, mark_remaining_unsold: bool) -> None:
        """Finish the auction; optionally treat leftover queued lots as unsold."""
        now = utc_now()
        if mark_remaining_unsold:
            for lot in auction.lots:
                if lot.status == LotStatus.QUEUED:
                    lot.status = LotStatus.UNSOLD
                    lot.closed_at = now
                    lot.ends_at = None
                    lot.leading_team_id = None
        auction.status = AuctionStatus.COMPLETED
        auction.completed_at = now
        auction.current_lot_id = None
        auction.reveal_ends_at = None
        auction.pause_ends_at = None
        auction.paused_by_team_id = None
        auction.lot_seconds_remaining = None

    async def _open_next_lot(self, auction: Auction) -> AuctionLot | None:
        if self._all_squads_full(auction):
            self._complete_auction(auction, mark_remaining_unsold=True)
            return None

        queued = [lot for lot in auction.lots if lot.status == LotStatus.QUEUED]
        rules = auction.tournament
        someone_can_buy = any(
            squad_count(team) < rules.max_squad_size
            and team.budget_remaining >= rules.default_base_price
            for team in rules.teams
        )
        if not queued and someone_can_buy and auction.id not in auto_unsold_done:
            # A team still needs players: run one unsold round by itself.
            queued = [lot for lot in auction.lots if lot.status == LotStatus.UNSOLD]
            if queued:
                auto_unsold_done.add(auction.id)
                await self._requeue_unsold(auction, queued)

        next_lot = min(queued, key=lambda lot: lot.sequence, default=None)
        if next_lot is None:
            self._complete_auction(auction, mark_remaining_unsold=False)
            return None

        next_lot.status = LotStatus.OPEN
        next_lot.opened_at = utc_now()
        next_lot.ends_at = utc_now() + timedelta(seconds=auction.tournament.hold_seconds)
        auction.current_lot_id = next_lot.id
        return next_lot

    async def _catch_up_expired_locked(self, auction: Auction) -> bool:
        """Settle open lots / advance reveals whose timers already elapsed."""
        changed = False
        for _ in range(50):
            if auction.status != AuctionStatus.LIVE:
                break
            if auction.reveal_ends_at is not None:
                ends = ensure_utc(auction.reveal_ends_at)
                if ends is None or ends > utc_now():
                    break
                await self._advance_after_reveal(auction)
                auction = await self._load(auction.id)
                changed = True
                continue
            lot = auction.current_lot
            if lot is None or lot.status != LotStatus.OPEN or lot.ends_at is None:
                break
            ends = ensure_utc(lot.ends_at)
            if ends is None or ends > utc_now():
                break
            await self._settle_current_lot(auction)
            auction = await self._load(auction.id)
            changed = True
        return changed

    async def _settle_current_lot(self, auction: Auction) -> AuctionState:
        lot_passes.pop(auction.current_lot_id, None)
        lot = auction.current_lot
        if lot is None or lot.status != LotStatus.OPEN:
            raise AuctionRuleError("No open lot to settle")

        now = utc_now()
        lot.closed_at = now
        lot.ends_at = None

        if lot.leading_team_id is None:
            lot.status = LotStatus.UNSOLD
        else:
            team = next(t for t in auction.tournament.teams if t.id == lot.leading_team_id)
            if lot.current_price > team.budget_remaining:
                logger.error(
                    "Leading bid exceeds budget on settle; lot=%s team=%s", lot.id, team.id
                )
                lot.status = LotStatus.UNSOLD
                lot.leading_team_id = None
            else:
                lot.status = LotStatus.SOLD
                lot.sold_to_team_id = team.id
                lot.sold_price = lot.current_price
                team.budget_remaining -= lot.current_price
                player = lot.player
                player.owned_by_team_id = team.id
                player.sold_price = lot.current_price
                if player not in team.players:
                    team.players.append(player)
                # Default C/VC by spend if the owner has not picked yet.
                from app.services.leadership import ensure_team_leadership

                ensure_team_leadership(team)

        # Hold on the settled lot so clients can show the sold/unsold beat.
        reveal_seconds = get_settings().lot_reveal_seconds
        auction.status = AuctionStatus.LIVE
        auction.reveal_ends_at = now + timedelta(seconds=reveal_seconds)
        auction.pause_ends_at = None
        auction.paused_by_team_id = None
        auction.lot_seconds_remaining = None
        await self._session.flush()
        auction_id = auction.id
        self._session.expire_all()
        auction = await self._load(auction_id)
        return build_auction_state(auction)

    async def _advance_after_reveal(self, auction: Auction) -> AuctionState:
        auction.reveal_ends_at = None
        await self._open_next_lot(auction)
        await self._session.flush()
        auction_id = auction.id
        self._session.expire_all()
        auction = await self._load(auction_id)
        return build_auction_state(auction)

    async def _arm_timer_locked(self, auction_id: int, auction: Auction) -> None:
        runtime = await runtime_registry.get(auction_id)
        await self._cancel_timer(runtime)

        lot = auction.current_lot
        if (
            auction.status != AuctionStatus.LIVE
            or lot is None
            or lot.status != LotStatus.OPEN
            or lot.ends_at is None
        ):
            return

        ends_at = ensure_utc(lot.ends_at)
        if ends_at is None:
            return
        lot.ends_at = ends_at
        runtime.ends_at = ends_at

        async def _fire() -> None:
            delay = (ends_at - utc_now()).total_seconds()
            try:
                await asyncio.sleep(max(delay, 0))
            except asyncio.CancelledError:
                return
            await self._timer_settle(auction_id, expected_ends_at=ends_at)

        runtime.timer_task = asyncio.create_task(_fire(), name=f"auction-timer-{auction_id}")

    async def _ensure_timer_armed_locked(self, auction_id: int, auction: Auction) -> None:
        runtime = await runtime_registry.get(auction_id)
        lot = auction.current_lot
        if (
            auction.status != AuctionStatus.LIVE
            or auction.reveal_ends_at is not None
            or lot is None
            or lot.status != LotStatus.OPEN
            or lot.ends_at is None
        ):
            return
        ends = ensure_utc(lot.ends_at)
        if ends is None:
            return
        if runtime.timer_task and not runtime.timer_task.done() and same_instant(
            runtime.ends_at, ends
        ):
            return
        await self._arm_timer_locked(auction_id, auction)

    async def _timer_settle(self, auction_id: int, *, expected_ends_at) -> None:
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            # Stale timer (bid reset) — ignore
            if not same_instant(runtime.ends_at, expected_ends_at):
                return
            async with SessionLocal() as session:
                try:
                    engine = AuctionEngine(session)
                    auction = await engine._load(auction_id)
                    if auction.status != AuctionStatus.LIVE:
                        return
                    lot = auction.current_lot
                    if lot is None or lot.status != LotStatus.OPEN:
                        return
                    if not same_instant(lot.ends_at, expected_ends_at):
                        return
                    state = await engine._settle_current_lot(auction)
                    await session.commit()
                    auction = await engine._load(auction_id)
                    if auction.reveal_ends_at is not None:
                        await engine._arm_reveal_timer_locked(auction_id, auction)
                    elif auction.status == AuctionStatus.LIVE:
                        await engine._arm_timer_locked(auction_id, auction)
                    await self._publish(auction_id, state, event="lot_settled")
                except Exception:
                    await session.rollback()
                    logger.exception("Timer settle failed for auction %s", auction_id)

    async def _arm_reveal_timer_locked(self, auction_id: int, auction: Auction) -> None:
        runtime = await runtime_registry.get(auction_id)
        await self._cancel_reveal_timer(runtime)
        if auction.status != AuctionStatus.LIVE or auction.reveal_ends_at is None:
            return
        reveal_ends = ensure_utc(auction.reveal_ends_at)
        if reveal_ends is None:
            return
        auction.reveal_ends_at = reveal_ends
        runtime.reveal_ends_at = reveal_ends

        async def _fire() -> None:
            delay = (reveal_ends - utc_now()).total_seconds()
            try:
                await asyncio.sleep(max(delay, 0))
            except asyncio.CancelledError:
                return
            await self._timer_reveal(auction_id, expected_reveal_ends_at=reveal_ends)

        runtime.reveal_task = asyncio.create_task(
            _fire(), name=f"auction-reveal-{auction_id}"
        )

    async def _ensure_reveal_timer_armed_locked(
        self, auction_id: int, auction: Auction
    ) -> None:
        runtime = await runtime_registry.get(auction_id)
        if auction.status != AuctionStatus.LIVE or auction.reveal_ends_at is None:
            return
        reveal_ends = ensure_utc(auction.reveal_ends_at)
        if reveal_ends is None:
            return
        if (
            runtime.reveal_task
            and not runtime.reveal_task.done()
            and same_instant(runtime.reveal_ends_at, reveal_ends)
        ):
            return
        await self._arm_reveal_timer_locked(auction_id, auction)

    async def _timer_reveal(self, auction_id: int, *, expected_reveal_ends_at) -> None:
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            if not same_instant(runtime.reveal_ends_at, expected_reveal_ends_at):
                return
            async with SessionLocal() as session:
                try:
                    engine = AuctionEngine(session)
                    auction = await engine._load(auction_id)
                    if auction.status != AuctionStatus.LIVE:
                        return
                    if not same_instant(auction.reveal_ends_at, expected_reveal_ends_at):
                        return
                    state = await engine._advance_after_reveal(auction)
                    await session.commit()
                    auction = await engine._load(auction_id)
                    if auction.status == AuctionStatus.LIVE:
                        await engine._arm_timer_locked(auction_id, auction)
                    await self._publish(auction_id, state, event="lot_opened")
                except Exception:
                    await session.rollback()
                    logger.exception("Reveal advance failed for auction %s", auction_id)

    async def _arm_pause_timer_locked(self, auction_id: int, auction: Auction) -> None:
        runtime = await runtime_registry.get(auction_id)
        await self._cancel_pause_timer(runtime)
        if auction.status != AuctionStatus.PAUSED or auction.pause_ends_at is None:
            return
        pause_ends = ensure_utc(auction.pause_ends_at)
        if pause_ends is None:
            return
        auction.pause_ends_at = pause_ends
        runtime.pause_ends_at = pause_ends

        async def _fire() -> None:
            delay = (pause_ends - utc_now()).total_seconds()
            try:
                await asyncio.sleep(max(delay, 0))
            except asyncio.CancelledError:
                return
            await self._auto_resume(auction_id, expected_pause_ends_at=pause_ends)

        runtime.pause_task = asyncio.create_task(
            _fire(), name=f"auction-pause-{auction_id}"
        )

    async def _ensure_pause_timer_armed_locked(
        self, auction_id: int, auction: Auction
    ) -> None:
        runtime = await runtime_registry.get(auction_id)
        if auction.status != AuctionStatus.PAUSED or auction.pause_ends_at is None:
            return
        pause_ends = ensure_utc(auction.pause_ends_at)
        if pause_ends is None:
            return
        if (
            runtime.pause_task
            and not runtime.pause_task.done()
            and same_instant(runtime.pause_ends_at, pause_ends)
        ):
            return
        await self._arm_pause_timer_locked(auction_id, auction)

    async def _auto_resume(self, auction_id: int, *, expected_pause_ends_at) -> None:
        runtime = await runtime_registry.get(auction_id)
        async with runtime.lock:
            if not same_instant(runtime.pause_ends_at, expected_pause_ends_at):
                return
            async with SessionLocal() as session:
                try:
                    engine = AuctionEngine(session)
                    auction = await engine._load(auction_id)
                    if auction.status != AuctionStatus.PAUSED:
                        return
                    if not same_instant(auction.pause_ends_at, expected_pause_ends_at):
                        return
                    state = await engine._resume_locked(auction_id, auction)
                    await session.commit()
                    await self._publish(auction_id, state, event="auction_resumed")
                except Exception:
                    await session.rollback()
                    logger.exception("Auto-resume failed for auction %s", auction_id)

    @staticmethod
    async def _cancel_timer(runtime) -> None:
        if runtime.timer_task and not runtime.timer_task.done():
            runtime.timer_task.cancel()
            try:
                await runtime.timer_task
            except asyncio.CancelledError:
                pass
        runtime.timer_task = None
        runtime.ends_at = None

    @staticmethod
    async def _cancel_pause_timer(runtime) -> None:
        if runtime.pause_task and not runtime.pause_task.done():
            runtime.pause_task.cancel()
            try:
                await runtime.pause_task
            except asyncio.CancelledError:
                pass
        runtime.pause_task = None
        runtime.pause_ends_at = None

    @staticmethod
    async def _cancel_reveal_timer(runtime) -> None:
        if runtime.reveal_task and not runtime.reveal_task.done():
            runtime.reveal_task.cancel()
            try:
                await runtime.reveal_task
            except asyncio.CancelledError:
                pass
        runtime.reveal_task = None
        runtime.reveal_ends_at = None

    @staticmethod
    async def _publish(auction_id: int, state: AuctionState, *, event: str) -> None:
        await auction_hub.broadcast(
            auction_id,
            {
                "event": event,
                "state": state.model_dump(mode="json"),
            },
        )

    @staticmethod
    async def _publish_bid_placed(auction_id: int, state: AuctionState) -> None:
        patch = build_bid_placed_patch(state)
        await auction_hub.broadcast(
            auction_id,
            {
                "event": "bid_placed",
                "patch": patch.model_dump(mode="json"),
            },
        )
