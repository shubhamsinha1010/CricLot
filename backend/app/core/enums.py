from enum import StrEnum


class PlayerRole(StrEnum):
    BAT = "bat"
    BOWL = "bowl"
    AR = "ar"
    WK = "wk"


class PlayerOrderMode(StrEnum):
    RANDOM = "random"
    BY_ROLE = "by_role"


class AuctionStatus(StrEnum):
    PENDING = "pending"
    LIVE = "live"
    PAUSED = "paused"
    COMPLETED = "completed"


class AuctionRole(StrEnum):
    """Who the caller is on an auction. Display is read-only and needs no identity."""

    HOST = "host"
    TEAM = "team"
    DISPLAY = "display"


class LotStatus(StrEnum):
    QUEUED = "queued"
    OPEN = "open"
    SOLD = "sold"
    UNSOLD = "unsold"


DEFAULT_ROLE_ORDER: tuple[PlayerRole, ...] = (
    PlayerRole.BAT,
    PlayerRole.AR,
    PlayerRole.WK,
    PlayerRole.BOWL,
)
