from typing import Annotated

from fastapi import APIRouter, File, Header, UploadFile, status

from app.api.deps import OptionalUser, TournamentSvc
from app.core.rate_limit import LimitCreate, LimitGlobalApi, LimitUpload
from app.core.uploads import read_upload_capped
from app.schemas import (
    PlayerBulkCreate,
    PlayerCreate,
    PlayerImportResult,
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
    _: LimitCreate,
    __: LimitGlobalApi,
) -> TournamentRead:
    return await service.create_tournament(payload)


@router.get("/{tournament_id}", response_model=TournamentDetail)
async def get_tournament(
    tournament_id: int,
    service: TournamentSvc,
    user: OptionalUser,
    _: LimitGlobalApi,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> TournamentDetail:
    return await service.get_detail(
        tournament_id, host_key=x_host_key, user=user
    )


@router.post(
    "/{tournament_id}/teams",
    response_model=TeamRead,
    status_code=status.HTTP_201_CREATED,
)
async def add_team(
    tournament_id: int,
    payload: TeamCreate,
    service: TournamentSvc,
    _: LimitCreate,
    __: LimitGlobalApi,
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
    user: OptionalUser,
    _: LimitCreate,
    __: LimitGlobalApi,
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> list[PlayerRead]:
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    return await service.add_players(tournament_id, payload)


@router.post(
    "/{tournament_id}/players/import",
    response_model=PlayerImportResult,
    status_code=status.HTTP_201_CREATED,
)
async def import_players(
    tournament_id: int,
    service: TournamentSvc,
    user: OptionalUser,
    _: LimitUpload,
    __: LimitGlobalApi,
    file: UploadFile = File(...),
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> PlayerImportResult:
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    data = await read_upload_capped(file)
    return await service.import_players_file(
        tournament_id,
        filename=file.filename or "players.csv",
        data=data,
    )
