from datetime import datetime

from pydantic import BaseModel, Field

from app.core.enums import PlayerRole
from app.schemas import PlayerRead, TournamentRead


class CatalogCompetition(BaseModel):
    id: int
    title: str
    abbreviation: str | None = None
    category: str | None = None  # international | domestic
    status: str | None = None
    season: str | None = None
    date_start: str | None = None
    date_end: str | None = None
    total_matches: int | None = None
    game_format: str | None = None


class CatalogPlayer(BaseModel):
    external_id: int
    name: str
    short_name: str | None = None
    role: PlayerRole
    nationality: str | None = None
    fantasy_rating: float | None = None
    suggested_base_price: int
    team_name: str | None = None
    team_abbr: str | None = None


class CatalogCompetitionDetail(CatalogCompetition):
    squad_count: int
    player_count: int
    players: list[CatalogPlayer]
    has_fixtures: bool = False


class CatalogFixture(BaseModel):
    id: int
    match_number: int
    stage: str
    starts_at: str
    venue: str
    home_team: str | None = None
    away_team: str | None = None
    home_abbr: str | None = None
    away_abbr: str | None = None
    label: str


class CatalogFixtureTeam(BaseModel):
    name: str
    abbr: str


class CatalogFixturesResponse(BaseModel):
    competition_id: int
    title: str
    source: str | None = None
    teams: list[CatalogFixtureTeam]
    fixtures: list[CatalogFixture]



class ImportCompetitionRequest(BaseModel):
    competition_id: int = Field(gt=0)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    default_budget: int | None = Field(default=None, gt=0)
    default_base_price: int | None = Field(default=None, gt=0)
    bid_increment: int | None = Field(default=None, gt=0)
    hold_seconds: int | None = Field(default=None, ge=5, le=300)
    max_squad_size: int | None = Field(default=None, ge=1, le=50)
    use_suggested_base_prices: bool = False


class ImportCompetitionResult(BaseModel):
    tournament: TournamentRead
    players: list[PlayerRead]
    source_competition_id: int
    source_title: str
    imported_at: datetime
