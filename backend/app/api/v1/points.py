from typing import Annotated

from fastapi import APIRouter, File, Header, UploadFile

from app.api.deps import DbSession, OptionalUser, PointsSvc, TournamentSvc
from app.core.exceptions import NotFoundError, ValidationAppError
from app.core.rate_limit import LimitGlobalApi, LimitUpload
from app.repositories import AuctionRepository
from app.schemas import MatchImportResult, PointsStandings

router = APIRouter(tags=["points"])


@router.get("/auctions/{auction_id}/points", response_model=PointsStandings)
async def get_points_standings(
    auction_id: int,
    points: PointsSvc,
    _: LimitGlobalApi,
) -> PointsStandings:
    data = await points.get_standings(auction_id)
    return PointsStandings.model_validate(data)


@router.post(
    "/auctions/{auction_id}/points/import",
    response_model=MatchImportResult,
)
async def import_match_points(
    auction_id: int,
    db: DbSession,
    points: PointsSvc,
    service: TournamentSvc,
    user: OptionalUser,
    __: LimitUpload,
    file: UploadFile = File(..., description="Cricsheet match JSON"),
    x_host_key: Annotated[str | None, Header(alias="X-Host-Key")] = None,
) -> MatchImportResult:
    """Host uploads a finished Cricsheet JSON match; scores sold players."""
    tournament_id = await AuctionRepository(db).get_tournament_id(auction_id)
    if tournament_id is None:
        raise NotFoundError("Auction not found")
    await service.assert_host_access(
        tournament_id, host_key=x_host_key, user=user
    )
    raw = await file.read()
    if not raw:
        raise ValidationAppError("Empty file")
    if len(raw) > 5_000_000:
        raise ValidationAppError("File too large (max 5 MB)")
    result = await points.import_cricsheet(auction_id, raw)
    return MatchImportResult.model_validate(result)
