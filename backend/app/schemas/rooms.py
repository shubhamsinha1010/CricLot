from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.enums import (
    DEFAULT_ROLE_ORDER,
    AuctionStatus,
    PlayerOrderMode,
    PlayerRole,
)
from app.schemas import PlayerCreate, PlayerRead, TeamRead, TournamentRead


class CreateRoomRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    catalog_competition_id: int = Field(gt=0)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    player_order_mode: PlayerOrderMode = PlayerOrderMode.RANDOM
    role_order: list[PlayerRole] | None = None
    # Auction rules. Omitted fields fall back to server defaults.
    # Purse stays <= 1000 so it is never mistaken for a legacy 20000-unit room.
    default_budget: int | None = Field(default=None, ge=10, le=1000)
    default_base_price: int | None = Field(default=None, ge=1, le=100)
    bid_increment: int | None = Field(default=None, ge=1, le=50)
    hold_seconds: int | None = Field(default=None, ge=5, le=300)
    max_squad_size: int | None = Field(default=None, ge=1, le=30)

    @model_validator(mode="after")
    def normalize_role_order(self) -> "CreateRoomRequest":
        if self.player_order_mode == PlayerOrderMode.RANDOM:
            self.role_order = list(DEFAULT_ROLE_ORDER)
            return self
        chosen = list(self.role_order or DEFAULT_ROLE_ORDER)
        seen: set[PlayerRole] = set()
        ordered: list[PlayerRole] = []
        for role in chosen:
            if role not in seen:
                ordered.append(role)
                seen.add(role)
        for role in DEFAULT_ROLE_ORDER:
            if role not in seen:
                ordered.append(role)
                seen.add(role)
        self.role_order = ordered
        return self


class CreateCustomRoomRequest(BaseModel):
    """Create a room from a custom player list (not a catalog league)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=2, max_length=120)
    players: list[PlayerCreate] = Field(min_length=1)
    player_order_mode: PlayerOrderMode = PlayerOrderMode.RANDOM
    role_order: list[PlayerRole] | None = None

    @model_validator(mode="after")
    def normalize_role_order(self) -> "CreateCustomRoomRequest":
        if self.player_order_mode == PlayerOrderMode.RANDOM:
            self.role_order = list(DEFAULT_ROLE_ORDER)
            return self
        chosen = list(self.role_order or DEFAULT_ROLE_ORDER)
        seen: set[PlayerRole] = set()
        ordered: list[PlayerRole] = []
        for role in chosen:
            if role not in seen:
                ordered.append(role)
                seen.add(role)
        for role in DEFAULT_ROLE_ORDER:
            if role not in seen:
                ordered.append(role)
                seen.add(role)
        self.role_order = ordered
        return self


class JoinRoomRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    room_code: str = Field(min_length=4, max_length=8)
    team_name: str = Field(min_length=2, max_length=80)

    @field_validator("room_code")
    @classmethod
    def upper_code(cls, value: str) -> str:
        return value.strip().upper()


class RoomTeamRead(BaseModel):
    id: int
    name: str
    short_code: str
    owner_username: str | None = None
    budget_remaining: int
    squad_count: int = 0


class RoomRead(BaseModel):
    room_code: str
    tournament: TournamentRead
    auction_id: int
    auction_status: AuctionStatus
    is_host: bool = False
    my_team: TeamRead | None = None
    teams: list[RoomTeamRead]
    player_count: int
    players: list[PlayerRead] = Field(default_factory=list)


class RoomSummary(BaseModel):
    room_code: str
    name: str
    auction_id: int
    auction_status: AuctionStatus
    is_host: bool
    team_name: str | None = None
    team_count: int
    player_count: int
