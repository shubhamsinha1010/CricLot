import json
from typing import Annotated

from fastapi import APIRouter, File, Form, UploadFile, status

from app.api.deps import CurrentUser, DbSession
from app.core.enums import PlayerOrderMode
from app.core.rate_limit import LimitCreate, LimitGlobalApi, LimitJoin, LimitUpload
from app.core.uploads import read_upload_capped
from app.schemas.rooms import (
    CreateCustomRoomRequest,
    CreateRoomRequest,
    JoinRoomRequest,
    RoomRead,
    RoomSummary,
)
from app.services.room_service import RoomService

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.get("", response_model=list[RoomSummary])
async def list_my_rooms(
    user: CurrentUser, db: DbSession, _: LimitGlobalApi
) -> list[RoomSummary]:
    return await RoomService(db).list_my_rooms(user)


@router.post("", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
async def create_room(
    payload: CreateRoomRequest,
    user: CurrentUser,
    db: DbSession,
    _: LimitCreate,
    __: LimitGlobalApi,
) -> RoomRead:
    return await RoomService(db).create_room(user, payload)


@router.post("/custom", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
async def create_custom_room(
    payload: CreateCustomRoomRequest,
    user: CurrentUser,
    db: DbSession,
    _: LimitCreate,
    __: LimitGlobalApi,
) -> RoomRead:
    return await RoomService(db).create_custom_room(user, payload)


@router.post(
    "/custom/import",
    response_model=RoomRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_custom_room_from_file(
    user: CurrentUser,
    db: DbSession,
    _: LimitUpload,
    __: LimitGlobalApi,
    file: UploadFile = File(...),
    name: Annotated[str, Form()] = "Custom auction",
    player_order_mode: Annotated[str, Form()] = PlayerOrderMode.RANDOM.value,
    role_order: Annotated[str | None, Form()] = None,
) -> RoomRead:
    roles: list[str] | None = None
    if role_order:
        try:
            parsed = json.loads(role_order)
            if isinstance(parsed, list):
                roles = [str(item) for item in parsed]
        except json.JSONDecodeError:
            roles = [part.strip() for part in role_order.split(",") if part.strip()]
    data = await read_upload_capped(file)
    return await RoomService(db).create_custom_room_from_file(
        user,
        name=name.strip() or "Custom auction",
        filename=file.filename or "players.csv",
        data=data,
        player_order_mode=player_order_mode,
        role_order=roles,
    )


@router.post("/join", response_model=RoomRead)
async def join_room(
    payload: JoinRoomRequest,
    user: CurrentUser,
    db: DbSession,
    _: LimitJoin,
    __: LimitGlobalApi,
) -> RoomRead:
    return await RoomService(db).join_room(user, payload)


@router.get("/{room_code}", response_model=RoomRead)
async def get_room(
    room_code: str,
    user: CurrentUser,
    db: DbSession,
    _: LimitGlobalApi,
) -> RoomRead:
    return await RoomService(db).get_room(room_code, user)


@router.delete("/{room_code}/teams/{team_id}", response_model=RoomRead)
async def remove_team(
    room_code: str,
    team_id: int,
    user: CurrentUser,
    db: DbSession,
    _: LimitGlobalApi,
) -> RoomRead:
    return await RoomService(db).remove_team(room_code, team_id, user)
