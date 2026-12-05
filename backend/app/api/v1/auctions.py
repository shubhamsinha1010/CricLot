from typing import Annotated

from fastapi import APIRouter, Header, status

from app.api.deps import (
    AuctionEngineSvc,
    DbSession,
    OptionalUser,
    TournamentSvc,
    resolve_team_for_tournament,
)
from app.core.enums import AuctionRole
from app.core.exceptions import NotFoundError
from app.core.rate_limit import LimitBids, LimitGlobalApi
from app.repositories import AuctionRepository, TournamentRepository
from app.schemas import (
    AuctionCreated,
    AuctionSeat,
    AuctionState,
    BidCreate,
    NominateLotRequest,
    ReorderQueueRequest,
    SkipQueuedLotRequest,
    TeamRead,
)
from app.services.state_builder import squad_count

router = APIRouter(tags=["auctions"])


async def _tournament_id_for_auction(db: DbSession, auction_id: int) -> int:
    """Cheap lookup — avoid full get_state before mutations."""
    tournament_id = await AuctionRepository(db).get_tournament_id(auction_id)
    if tournament_id is None:
        raise NotFoundError("Auction not found")
    return tournament_id


@router.post(
    "/tournaments/{tournament_id}/auction",
    response_model=AuctionCreated,
    status_code=status.HTTP_201_CREATED,
)
async def create_auction(
    tournament_id: int,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    user: OptionalUser,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> AuctionCreated:
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    return await engine.create_for_tournament(tournament_id)


@router.get("/auctions/{auction_id}", response_model=AuctionState)
async def get_auction_state(auction_id: int, engine: AuctionEngineSvc) -> AuctionState:
    return await engine.get_state(auction_id)


@router.get("/auctions/{auction_id}/seat", response_model=AuctionSeat)
async def get_auction_seat(
    auction_id: int,
    db: DbSession,
    user: OptionalUser,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
    x_team_key: Annotated[str | None, Header(alias="X-Team-Key")] = None,
) -> AuctionSeat:
    """Roles: host (owner or host key), team (owner or team key), display otherwise."""
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    tournament = await TournamentRepository(db).get_with_relations(tournament_id)
    if tournament is None:
        raise NotFoundError("Tournament not found")

    is_host = bool(x_host_key) and tournament.host_key == x_host_key
    if user is not None and tournament.owner_user_id == user.id:
        is_host = True

    owned = None
    if x_team_key:
        owned = next(
            (t for t in tournament.teams if t.access_key == x_team_key), None
        )
    if owned is None and user is not None:
        owned = next(
            (t for t in tournament.teams if t.owner_user_id == user.id), None
        )

    team_read = None
    if owned is not None:
        team_read = TeamRead(
            id=owned.id,
            tournament_id=owned.tournament_id,
            name=owned.name,
            short_code=owned.short_code,
            access_key=owned.access_key,
            budget_total=owned.budget_total,
            budget_remaining=owned.budget_remaining,
            squad_count=squad_count(owned),
        )
    if is_host:
        role = AuctionRole.HOST
    elif team_read is not None:
        role = AuctionRole.TEAM
    else:
        role = AuctionRole.DISPLAY
    return AuctionSeat(
        auction_id=auction_id,
        tournament_id=tournament_id,
        role=role,
        is_host=is_host,
        team=team_read,
    )


@router.post("/auctions/{auction_id}/start", response_model=AuctionState)
async def start_auction(
    auction_id: int,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    db: DbSession,
    user: OptionalUser,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    return await engine.start(auction_id)


@router.post("/auctions/{auction_id}/pause", response_model=AuctionState)
async def pause_auction(
    auction_id: int,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    db: DbSession,
    user: OptionalUser,
    as_host: bool = False,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
    x_team_key: Annotated[str | None, Header(alias="X-Team-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    if x_host_key or as_host:
        await service.assert_host_access(
            tournament_id, host_key=x_host_key, user=user
        )
        return await engine.pause(auction_id)
    team = await resolve_team_for_tournament(
        db, tournament_id, team_key=x_team_key, user=user
    )
    return await engine.pause_by_team(auction_id, team_id=team.id)


@router.post("/auctions/{auction_id}/resume", response_model=AuctionState)
async def resume_auction(
    auction_id: int,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    db: DbSession,
    user: OptionalUser,
    as_host: bool = False,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
    x_team_key: Annotated[str | None, Header(alias="X-Team-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    if x_host_key or as_host:
        await service.assert_host_access(
            tournament_id, host_key=x_host_key, user=user
        )
        return await engine.resume(auction_id, as_host=True)
    await resolve_team_for_tournament(
        db, tournament_id, team_key=x_team_key, user=user
    )
    return await engine.resume(auction_id, as_host=False)


@router.post("/auctions/{auction_id}/pass", response_model=AuctionState)
async def pass_lot(
    auction_id: int,
    engine: AuctionEngineSvc,
    db: DbSession,
    user: OptionalUser,
    x_team_key: Annotated[str | None, Header(alias="X-Team-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    team = await resolve_team_for_tournament(
        db, tournament_id, team_key=x_team_key, user=user
    )
    return await engine.pass_lot(auction_id, team_id=team.id)


@router.post("/auctions/{auction_id}/settle", response_model=AuctionState)
async def settle_lot(
    auction_id: int,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    db: DbSession,
    user: OptionalUser,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    return await engine.force_settle_current(auction_id)


@router.post("/auctions/{auction_id}/reauction-unsold", response_model=AuctionState)
async def reauction_unsold(
    auction_id: int,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    db: DbSession,
    user: OptionalUser,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    return await engine.reauction_unsold(auction_id)


@router.post("/auctions/{auction_id}/nominate", response_model=AuctionState)
async def nominate_lot(
    auction_id: int,
    payload: NominateLotRequest,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    db: DbSession,
    user: OptionalUser,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    return await engine.nominate_lot(auction_id, payload.lot_id)


@router.post("/auctions/{auction_id}/skip-queued", response_model=AuctionState)
async def skip_queued_lot(
    auction_id: int,
    payload: SkipQueuedLotRequest,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    db: DbSession,
    user: OptionalUser,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    return await engine.skip_queued_lot(auction_id, payload.lot_id)


@router.post("/auctions/{auction_id}/skip-all-queued", response_model=AuctionState)
async def skip_all_queued(
    auction_id: int,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    db: DbSession,
    user: OptionalUser,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    return await engine.skip_all_queued(auction_id)


@router.post("/auctions/{auction_id}/reorder-queue", response_model=AuctionState)
async def reorder_queue(
    auction_id: int,
    payload: ReorderQueueRequest,
    engine: AuctionEngineSvc,
    service: TournamentSvc,
    db: DbSession,
    user: OptionalUser,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    return await engine.reorder_queue(auction_id, payload.lot_ids)


@router.post("/auctions/{auction_id}/bids", response_model=AuctionState)
async def place_bid(
    auction_id: int,
    payload: BidCreate,
    engine: AuctionEngineSvc,
    db: DbSession,
    user: OptionalUser,
    _: LimitBids,
    __: LimitGlobalApi,
    x_team_key: Annotated[str | None, Header(alias="X-Team-Key")] = None,
) -> AuctionState:
    tournament_id = await _tournament_id_for_auction(db, auction_id)
    team = await resolve_team_for_tournament(
        db, tournament_id, team_key=x_team_key, user=user
    )
    return await engine.place_bid(auction_id, team_id=team.id, payload=payload)
