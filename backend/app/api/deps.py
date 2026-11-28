from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import Team, User
from app.repositories import TeamRepository, UserRepository
from app.services.auction_engine import AuctionEngine
from app.services.points_service import PointsService
from app.services.tournament_service import TournamentService

DbSession = Annotated[AsyncSession, Depends(get_db)]
bearer_scheme = HTTPBearer(auto_error=False)


def get_tournament_service(db: DbSession) -> TournamentService:
    return TournamentService(db)


def get_auction_engine(db: DbSession) -> AuctionEngine:
    return AuctionEngine(db)


def get_points_service(db: DbSession) -> PointsService:
    return PointsService(db)


TournamentSvc = Annotated[TournamentService, Depends(get_tournament_service)]
AuctionEngineSvc = Annotated[AuctionEngine, Depends(get_auction_engine)]
PointsSvc = Annotated[PointsService, Depends(get_points_service)]


async def get_optional_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User | None:
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except Exception:
        return None
    return await UserRepository(db).get(user_id)


async def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    user = await get_optional_user(db, credentials)
    if user is None:
        raise ForbiddenError("Authentication required")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_user)]


async def resolve_team_from_key(
    db: DbSession,
    x_team_key: Annotated[str, Header(alias="X-Team-Key")],
):
    team = await TeamRepository(db).get_by_access_key(x_team_key)
    if team is None:
        raise NotFoundError("Team not found for access key")
    return team


async def resolve_team_for_tournament(
    db: AsyncSession,
    tournament_id: int,
    *,
    team_key: str | None,
    user: User | None,
) -> Team:
    if team_key:
        team = await TeamRepository(db).get_by_access_key(team_key)
        if team is None:
            raise NotFoundError("Team not found for access key")
        if team.tournament_id != tournament_id:
            raise ForbiddenError("Team does not belong to this auction")
        return team
    if user is not None:
        team = await TeamRepository(db).get_user_team_in_tournament(
            tournament_id=tournament_id, user_id=user.id
        )
        if team is None:
            raise ForbiddenError("You are not a team in this auction")
        return team
    raise ForbiddenError("Sign in or provide a team key")
