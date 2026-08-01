from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DbSession
from app.core.rate_limit import LimitCreate, LimitGlobalApi
from app.schemas.catalog import (
    CatalogCompetition,
    CatalogCompetitionDetail,
    CatalogFixturesResponse,
    ImportCompetitionRequest,
    ImportCompetitionResult,
)
from app.services.catalog_service import CatalogService

router = APIRouter(prefix="/catalog", tags=["catalog"])


def get_catalog_service(db: DbSession) -> CatalogService:
    return CatalogService(db)


CatalogSvc = Annotated[CatalogService, Depends(get_catalog_service)]


@router.get("/competitions", response_model=list[CatalogCompetition])
async def list_competitions(
    service: CatalogSvc, _: LimitGlobalApi
) -> list[CatalogCompetition]:
    return await service.list_competitions()


@router.get("/competitions/{competition_id}", response_model=CatalogCompetitionDetail)
async def get_competition(
    competition_id: int,
    service: CatalogSvc,
    _: LimitGlobalApi,
) -> CatalogCompetitionDetail:
    return await service.get_competition_players(competition_id)


@router.get(
    "/competitions/{competition_id}/fixtures",
    response_model=CatalogFixturesResponse,
)
async def get_competition_fixtures(
    competition_id: int,
    service: CatalogSvc,
    _: LimitGlobalApi,
) -> CatalogFixturesResponse:
    return await service.get_fixtures(competition_id)


@router.post(
    "/import",
    response_model=ImportCompetitionResult,
    status_code=status.HTTP_201_CREATED,
)
async def import_competition(
    payload: ImportCompetitionRequest,
    service: CatalogSvc,
    _: LimitCreate,
    __: LimitGlobalApi,
) -> ImportCompetitionResult:
    return await service.import_competition(payload)
