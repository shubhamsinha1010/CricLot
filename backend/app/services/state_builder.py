from __future__ import annotations

from datetime import datetime, timezone

from app.core.enums import AuctionStatus, LotStatus
from app.models import Auction, AuctionLot, Team
from app.schemas import (
    AuctionState,
    BidRead,
    LotPlayerRead,
    LotRead,
    SoldLotResult,
    SquadPlayerRead,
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


def team_can_bid(team: Team, *, max_squad_size: int, min_price: int) -> bool:
    if squad_count(team) >= max_squad_size:
        return False
    return team.budget_remaining >= min_price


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
    bids = sorted(lot.bids, key=lambda b: b.created_at, reverse=True)[:recent_limit]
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
        current = next((lot for lot in lots if lot.id == auction.current_lot_id), None)
        if current is None and auction.current_lot is not None:
            current = auction.current_lot

    min_for_open = (
        current.opening_price
        if current and current.leading_team_id is None
        else (current.current_price + tournament.bid_increment if current else 0)
    )

    teams: list[TeamPublicRead] = []
    for team in sorted(tournament.teams, key=lambda t: t.id):
        count = squad_count(team)
        teams.append(
            TeamPublicRead(
                id=team.id,
                name=team.name,
                short_code=team.short_code,
                budget_total=team.budget_total,
                budget_remaining=team.budget_remaining,
                squad_count=count,
                slots_remaining=max(tournament.max_squad_size - count, 0),
                can_bid=team_can_bid(
                    team,
                    max_squad_size=tournament.max_squad_size,
                    min_price=min_for_open if current and current.status == LotStatus.OPEN else 0,
                ),
                pause_uses_remaining=getattr(team, "pause_uses_remaining", None) or 5,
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

    status = AuctionStatus(auction.status)
    return AuctionState(
        auction_id=auction.id,
        tournament_id=tournament.id,
        tournament_name=tournament.name,
        status=status,
        hold_seconds=tournament.hold_seconds,
        bid_increment=tournament.bid_increment,
        max_squad_size=tournament.max_squad_size,
        server_time=utc_now(),
        current_lot=to_lot_read(current) if current else None,
        teams=teams,
        queued_remaining=queued,
        sold_count=sold,
        unsold_count=unsold,
        sold_lots=sold_lots,
        unsold_lots=unsold_lots,
        can_reauction_unsold=status == AuctionStatus.COMPLETED and unsold > 0,
        paused_by_team_id=auction.paused_by_team_id,
        pause_ends_at=ensure_utc(auction.pause_ends_at),
        lot_seconds_remaining=auction.lot_seconds_remaining,
        reveal_ends_at=ensure_utc(getattr(auction, "reveal_ends_at", None)),
    )
