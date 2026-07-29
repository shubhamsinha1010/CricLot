from typing import Annotated

from fastapi import APIRouter, Depends, Header, status

from app.api.deps import TournamentSvc
from app.schemas import (
    PlayerBulkCreate,
    PlayerCreate,
    PlayerRead,
    TeamCreate,
    TeamRead,
    TournamentCreate,
    TournamentDetail,
    TournamentRead,
)

router = APIRouter(prefix="/tournaments", tags=["tournaments"])


@router.post("", response_model=TournamentRead, status_code=status.HTTP_201_CREATED)
async def create_tournament(
    payload: TournamentCreate,
    service: TournamentSvc,
) -> TournamentRead:
    return await service.create_tournament(payload)


@router.get("/{tournament_id}", response_model=TournamentDetail)
async def get_tournament(tournament_id: int, service: TournamentSvc) -> TournamentDetail:
    return await service.get_detail(tournament_id)


@router.post(
    "/{tournament_id}/teams",
    response_model=TeamRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_team(
    tournament_id: int,
    payload: TeamCreate,
    service: TournamentSvc,
    x_host_key: Annotated[str, Header(alias="X-Host-Key")],
) -> TeamRead:
    await service.assert_host(tournament_id, x_host_key)
    return await service.add_team(tournament_id, payload)


@router.post(
    "/{tournament_id}/players",
    response_model=list[PlayerRead],
    status_code=status.HTTP_201_CREATED,
)
async def add_players(
    tournament_id: int,
    payload: PlayerBulkCreate | PlayerCreate,
    service: TournamentSvc,
    x_host_key: Annotated[str, Header(alias="X-Host-Key")],
) -> list[PlayerRead]:
    await service.assert_host(tournament_id, x_host_key)
    return await service.add_players(tournament_id, payload)
