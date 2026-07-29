from fastapi import APIRouter, status

from app.api.deps import CurrentUser, DbSession
from app.schemas.rooms import CreateRoomRequest, JoinRoomRequest, RoomRead, RoomSummary
from app.services.room_service import RoomService

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.get("", response_model=list[RoomSummary])
async def list_my_rooms(user: CurrentUser, db: DbSession) -> list[RoomSummary]:
    return await RoomService(db).list_my_rooms(user)


@router.post("", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
async def create_room(
    payload: CreateRoomRequest,
    user: CurrentUser,
    db: DbSession,
) -> RoomRead:
    return await RoomService(db).create_room(user, payload)


@router.post("/join", response_model=RoomRead)
async def join_room(
    payload: JoinRoomRequest,
    user: CurrentUser,
    db: DbSession,
) -> RoomRead:
    return await RoomService(db).join_room(user, payload)


@router.get("/{room_code}", response_model=RoomRead)
async def get_room(
    room_code: str,
    user: CurrentUser,
    db: DbSession,
) -> RoomRead:
    return await RoomService(db).get_room(room_code, user)


@router.delete("/{room_code}/teams/{team_id}", response_model=RoomRead)
async def remove_team(
    room_code: str,
    team_id: int,
    user: CurrentUser,
    db: DbSession,
) -> RoomRead:
    return await RoomService(db).remove_team(room_code, team_id, user)
