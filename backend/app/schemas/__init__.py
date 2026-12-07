from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import (
    AuctionRole,
    AuctionStatus,
    LotStatus,
    PlayerOrderMode,
    PlayerRole,
)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Tournament setup ---


class TournamentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=120)
    default_budget: int | None = Field(default=None, gt=0)
    bid_increment: int | None = Field(default=None, gt=0)
    default_base_price: int | None = Field(default=None, gt=0)
    hold_seconds: int | None = Field(default=None, ge=5, le=300)
    max_squad_size: int | None = Field(default=None, ge=1, le=50)
    notes: str | None = None


class TournamentRead(ORMModel):
    id: int
    name: str
    # Only set for the creator / verified host — never on public GETs
    host_key: str | None = None
    room_code: str | None = None
    default_budget: int
    bid_increment: int
    default_base_price: int
    hold_seconds: int
    max_squad_size: int
    notes: str | None
    player_order_mode: PlayerOrderMode = PlayerOrderMode.RANDOM
    role_order: str = "bat,ar,wk,bowl"


class TeamCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=80)
    short_code: str = Field(min_length=1, max_length=8)
    budget_total: int | None = Field(default=None, gt=0)

    @field_validator("short_code")
    @classmethod
    def upper_code(cls, value: str) -> str:
        return value.strip().upper()


class TeamRead(ORMModel):
    id: int
    tournament_id: int
    name: str
    short_code: str
    # Only for team owner or verified host
    access_key: str | None = None
    budget_total: int
    budget_remaining: int
    squad_count: int = 0


class PlayerCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=120)
    role: PlayerRole = PlayerRole.BAT
    base_price: int | None = Field(default=None, gt=0)
    sort_order: int = Field(default=0, ge=0)
    squad_name: str | None = Field(default=None, max_length=80)
    nationality: str | None = Field(default=None, max_length=80)


class PlayerBulkCreate(BaseModel):
    players: list[PlayerCreate] = Field(min_length=1)


class PlayerRead(ORMModel):
    id: int
    tournament_id: int
    name: str
    role: str
    squad_name: str | None = None
    nationality: str | None = None
    base_price: int
    sort_order: int
    owned_by_team_id: int | None
    sold_price: int | None


class PlayerCareerStats(BaseModel):
    """One-format career line for the auction card (T20 when the player has any)."""

    format: str
    matches: int
    runs: int
    batting_average: float | None = None
    strike_rate: float | None = None
    wickets: int
    economy: float | None = None


class PlayerImportResult(BaseModel):
    imported: int
    players: list[PlayerRead]
    skipped: list[str] = Field(default_factory=list)


class TournamentDetail(TournamentRead):
    teams: list[TeamRead]
    players: list[PlayerRead]
    auction_id: int | None = None
    auction_status: AuctionStatus | None = None


# --- Auction live state ---


class BidCreate(BaseModel):
    """Amount is optional: omit to bid current + increment (or base if first)."""

    amount: int | None = Field(default=None, gt=0)


class BidRead(ORMModel):
    id: int
    lot_id: int
    team_id: int
    team_name: str | None = None
    amount: int
    created_at: datetime


class LotPlayerRead(ORMModel):
    id: int
    name: str
    role: str
    base_price: int
    squad_name: str | None = None
    nationality: str | None = None


class LotRead(ORMModel):
    passed_team_ids: list[int] = Field(default_factory=list)
    id: int
    sequence: int
    status: LotStatus
    opening_price: int
    current_price: int
    leading_team_id: int | None
    sold_to_team_id: int | None
    sold_price: int | None
    ends_at: datetime | None
    player: LotPlayerRead
    recent_bids: list[BidRead] = Field(default_factory=list)


class SquadPlayerRead(BaseModel):
    id: int
    name: str
    role: str
    sold_price: int
    squad_name: str | None = None
    nationality: str | None = None


class TeamPublicRead(ORMModel):
    id: int
    name: str
    short_code: str
    budget_total: int
    budget_remaining: int
    squad_count: int
    slots_remaining: int
    max_bid: int | None = None
    can_bid: bool = True
    pause_uses_remaining: int = 5
    captain_player_id: int | None = None
    vice_captain_player_id: int | None = None
    players: list[SquadPlayerRead] = Field(default_factory=list)


class SoldLotResult(BaseModel):
    lot_id: int
    sequence: int
    player: LotPlayerRead
    team_id: int
    team_name: str
    team_short_code: str
    sold_price: int


class UnsoldLotResult(BaseModel):
    lot_id: int
    sequence: int
    player: LotPlayerRead
    opening_price: int


class QueuedLotRead(BaseModel):
    lot_id: int
    sequence: int
    player: LotPlayerRead
    opening_price: int


class NominateLotRequest(BaseModel):
    lot_id: int


class SkipQueuedLotRequest(BaseModel):
    lot_id: int


class ReorderQueueRequest(BaseModel):
    lot_ids: list[int] = Field(min_length=1)


class AuctionState(BaseModel):
    """Canonical realtime snapshot — server is source of truth."""

    auction_id: int
    tournament_id: int
    tournament_name: str
    room_code: str | None = None
    # Frontend skin key, e.g. "bbl" for Big Bash League night theme.
    theme: str | None = None
    status: AuctionStatus
    hold_seconds: int
    bid_increment: int
    max_squad_size: int
    reserve_per_slot: int = 1
    server_time: datetime
    current_lot: LotRead | None
    teams: list[TeamPublicRead]
    queued_remaining: int
    sold_count: int
    unsold_count: int
    sold_lots: list[SoldLotResult] = Field(default_factory=list)
    unsold_lots: list[UnsoldLotResult] = Field(default_factory=list)
    queued_lots: list[QueuedLotRead] = Field(default_factory=list)
    can_reauction_unsold: bool = False
    paused_by_team_id: int | None = None
    pause_ends_at: datetime | None = None
    lot_seconds_remaining: int | None = None
    reveal_ends_at: datetime | None = None


class TeamBidCaps(BaseModel):
    """Purse rules that change on each bid without shipping full squads."""

    id: int
    max_bid: int | None = None
    can_bid: bool = True


class BidPlacedPatch(BaseModel):
    """Slim WS payload for bid_placed — clients merge into local AuctionState."""

    server_time: datetime
    current_lot: LotRead
    teams: list[TeamBidCaps]


class AuctionCreated(ORMModel):
    id: int
    tournament_id: int
    status: AuctionStatus
    lot_count: int


class AuctionSeat(BaseModel):
    """Caller's seat for an auction (no secrets required in the URL)."""

    auction_id: int
    tournament_id: int
    role: AuctionRole
    is_host: bool
    team: TeamRead | None = None


# --- Fantasy points (post-auction) ---


class MatchImportResult(BaseModel):
    match_id: int
    title: str
    played_on: str | None
    matched: int
    unmatched: list[str]
    points_awarded: int


class MatchSummary(BaseModel):
    id: int
    title: str
    played_on: str | None
    source: str
    player_count: int
    points: int


class PlayerPointsRow(BaseModel):
    player_id: int
    name: str
    role: str
    base_points: int = 0
    points: int
    leadership: str | None = None  # "C" | "VC"


class TeamPointsRow(BaseModel):
    team_id: int
    name: str
    short_code: str
    points: int
    captain_player_id: int | None = None
    vice_captain_player_id: int | None = None
    players: list[PlayerPointsRow]


class PointsStandings(BaseModel):
    tournament_id: int
    tournament_name: str
    rules: dict[str, int]
    matches: list[MatchSummary]
    teams: list[TeamPointsRow]


class TeamLeadershipUpdate(BaseModel):
    captain_player_id: int | None = None
    vice_captain_player_id: int | None = None


class TeamLeadershipRead(BaseModel):
    team_id: int
    captain_player_id: int | None
    vice_captain_player_id: int | None
