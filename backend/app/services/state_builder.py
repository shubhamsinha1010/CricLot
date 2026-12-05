from __future__ import annotations

from datetime import datetime, timezone

from app.core.enums import AuctionStatus, LotStatus
from app.core.themes import resolve_league_theme
from app.models import Auction, AuctionLot, Team
from app.realtime.runtime import lot_passes
from app.schemas import (
    AuctionState,
    BidPlacedPatch,
    BidRead,
    LotPlayerRead,
    LotRead,
    QueuedLotRead,
    SoldLotResult,
    SquadPlayerRead,
    TeamBidCaps,
    TeamPublicRead,
    UnsoldLotResult,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def same_instant(left: datetime | None, right: datetime | None) -> bool:
    if left is None or right is None:
        return left is right
    a = ensure_utc(left)
    b = ensure_utc(right)
    assert a is not None and b is not None
    return abs(a.timestamp() - b.timestamp()) < 0.05


def squad_count(team: Team) -> int:
    return len(team.players)


def slots_after_purchase(team: Team, *, max_squad_size: int) -> int:
    """Empty slots that must still be fillable after buying the current player."""
    return max(0, max_squad_size - squad_count(team) - 1)


def max_affordable_bid(
    team: Team,
    *,
    max_squad_size: int,
    reserve_per_slot: int,
) -> int:
    """Highest legal bid: purse minus base-price reserve for remaining slots."""
    if squad_count(team) >= max_squad_size:
        return 0
    reserved = slots_after_purchase(team, max_squad_size=max_squad_size) * max(
        0, reserve_per_slot
    )
    return team.budget_remaining - reserved


def team_can_bid(
    team: Team,
    *,
    max_squad_size: int,
    min_price: int,
    reserve_per_slot: int,
) -> bool:
    if squad_count(team) >= max_squad_size:
        return False
    if min_price <= 0:
        return False
    return min_price <= max_affordable_bid(
        team,
        max_squad_size=max_squad_size,
        reserve_per_slot=reserve_per_slot,
    )


def to_bid_read(bid) -> BidRead:
    return BidRead(
        id=bid.id,
        lot_id=bid.lot_id,
        team_id=bid.team_id,
        team_name=bid.team.name if bid.team else None,
        amount=bid.amount,
        created_at=bid.created_at,
    )


def _lot_player(lot: AuctionLot) -> LotPlayerRead:
    return LotPlayerRead(
        id=lot.player.id,
        name=lot.player.name,
        role=lot.player.role,
        base_price=lot.player.base_price,
        squad_name=getattr(lot.player, "squad_name", None),
        nationality=getattr(lot.player, "nationality", None),
    )


def to_lot_read(lot: AuctionLot, *, recent_limit: int = 8) -> LotRead:
    # Bids are eager-loaded only for the open current lot; others stay empty.
    raw_bids = list(lot.__dict__.get("bids") or [])
    if "bids" not in lot.__dict__:
        raw_bids = []
    bids = sorted(raw_bids, key=lambda b: b.created_at, reverse=True)[:recent_limit]
    return LotRead(
        id=lot.id,
        sequence=lot.sequence,
        status=LotStatus(lot.status),
        opening_price=lot.opening_price,
        current_price=lot.current_price,
        leading_team_id=lot.leading_team_id,
        sold_to_team_id=lot.sold_to_team_id,
        sold_price=lot.sold_price,
        ends_at=ensure_utc(lot.ends_at),
        player=_lot_player(lot),
        recent_bids=[to_bid_read(b) for b in bids],
    )


def build_auction_state(auction: Auction) -> AuctionState:
    tournament = auction.tournament
    lots = auction.lots
    queued = sum(1 for lot in lots if lot.status == LotStatus.QUEUED)
    sold = sum(1 for lot in lots if lot.status == LotStatus.SOLD)
    unsold = sum(1 for lot in lots if lot.status == LotStatus.UNSOLD)

    current = None
    if auction.current_lot_id:
        # Prefer the dedicated current_lot load (includes recent bids).
        if (
            auction.current_lot is not None
            and auction.current_lot.id == auction.current_lot_id
        ):
            current = auction.current_lot
        else:
            current = next(
                (lot for lot in lots if lot.id == auction.current_lot_id), None
            )

    min_for_open = (
        current.opening_price
        if current and current.leading_team_id is None
        else (current.current_price + tournament.bid_increment if current else 0)
    )

    teams: list[TeamPublicRead] = []
    reserve = tournament.default_base_price
    lot_open = bool(current and current.status == LotStatus.OPEN)
    for team in sorted(tournament.teams, key=lambda t: t.id):
        count = squad_count(team)
        max_bid = max_affordable_bid(
            team,
            max_squad_size=tournament.max_squad_size,
            reserve_per_slot=reserve,
        )
        teams.append(
            TeamPublicRead(
                id=team.id,
                name=team.name,
                short_code=team.short_code,
                budget_total=team.budget_total,
                budget_remaining=team.budget_remaining,
                squad_count=count,
                slots_remaining=max(tournament.max_squad_size - count, 0),
                max_bid=max_bid if lot_open else None,
                can_bid=team_can_bid(
                    team,
                    max_squad_size=tournament.max_squad_size,
                    min_price=min_for_open if lot_open else 0,
                    reserve_per_slot=reserve,
                ),
                pause_uses_remaining=getattr(team, "pause_uses_remaining", None) or 5,
                captain_player_id=getattr(team, "captain_player_id", None),
                vice_captain_player_id=getattr(team, "vice_captain_player_id", None),
                players=[
                    SquadPlayerRead(
                        id=player.id,
                        name=player.name,
                        role=player.role,
                        sold_price=player.sold_price or 0,
                        squad_name=getattr(player, "squad_name", None),
                        nationality=getattr(player, "nationality", None),
                    )
                    for player in sorted(
                        team.players,
                        key=lambda p: ((p.sold_price or 0), p.name.lower()),
                        reverse=True,
                    )
                ],
            )
        )

    team_by_id = {team.id: team for team in tournament.teams}
    sold_lots: list[SoldLotResult] = []
    unsold_lots: list[UnsoldLotResult] = []
    queued_lots: list[QueuedLotRead] = []
    for lot in sorted(lots, key=lambda item: item.sequence):
        if lot.status == LotStatus.SOLD and lot.sold_to_team_id is not None:
            buyer = team_by_id.get(lot.sold_to_team_id)
            sold_lots.append(
                SoldLotResult(
                    lot_id=lot.id,
                    sequence=lot.sequence,
                    player=_lot_player(lot),
                    team_id=lot.sold_to_team_id,
                    team_name=buyer.name if buyer else f"Team {lot.sold_to_team_id}",
                    team_short_code=buyer.short_code if buyer else "—",
                    sold_price=lot.sold_price or lot.current_price,
                )
            )
        elif lot.status == LotStatus.UNSOLD:
            unsold_lots.append(
                UnsoldLotResult(
                    lot_id=lot.id,
                    sequence=lot.sequence,
                    player=_lot_player(lot),
                    opening_price=lot.opening_price,
                )
            )
        elif lot.status == LotStatus.QUEUED:
            queued_lots.append(
                QueuedLotRead(
                    lot_id=lot.id,
                    sequence=lot.sequence,
                    player=_lot_player(lot),
                    opening_price=lot.opening_price,
                )
            )

    status = AuctionStatus(auction.status)
    any_slot_open = any(team.slots_remaining > 0 for team in teams)
    return AuctionState(
        auction_id=auction.id,
        tournament_id=tournament.id,
        tournament_name=tournament.name,
        room_code=tournament.room_code,
        theme=resolve_league_theme(name=tournament.name, notes=tournament.notes),
        status=status,
        hold_seconds=tournament.hold_seconds,
        bid_increment=tournament.bid_increment,
        max_squad_size=tournament.max_squad_size,
        reserve_per_slot=tournament.default_base_price,
        server_time=utc_now(),
        current_lot=(
            to_lot_read(current).model_copy(
                update={"passed_team_ids": sorted(lot_passes.get(current.id, ()))}
            )
            if current
            else None
        ),
        teams=teams,
        queued_remaining=queued,
        sold_count=sold,
        unsold_count=unsold,
        sold_lots=sold_lots,
        unsold_lots=unsold_lots,
        queued_lots=queued_lots,
        can_reauction_unsold=(
            status == AuctionStatus.COMPLETED and unsold > 0 and any_slot_open
        ),
        paused_by_team_id=auction.paused_by_team_id,
        pause_ends_at=ensure_utc(auction.pause_ends_at),
        lot_seconds_remaining=auction.lot_seconds_remaining,
        reveal_ends_at=ensure_utc(getattr(auction, "reveal_ends_at", None)),
    )


def build_bid_placed_patch(state: AuctionState) -> BidPlacedPatch:
    """Compact bid event — lot + bid caps only (no squad/queue lists)."""
    if state.current_lot is None:
        raise ValueError("bid_placed patch requires an open current_lot")
    return BidPlacedPatch(
        server_time=state.server_time,
        current_lot=state.current_lot,
        teams=[
            TeamBidCaps(id=team.id, max_bid=team.max_bid, can_bid=team.can_bid)
            for team in state.teams
        ],
    )
