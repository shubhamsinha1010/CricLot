from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "CricLot"
    debug: bool = False
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:3001",
            "http://localhost:3002",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:3001",
            "http://127.0.0.1:3002",
            "http://localhost:8080",
            "http://127.0.0.1:8080",
        ]
    )
    # Allows Cloudflare quick tunnels without editing CORS every game night
    cors_origin_regex: str | None = r"https://.*\.trycloudflare\.com"
    database_url: str = "sqlite+aiosqlite:///./cric_auction.db"

    default_team_budget: int = 200
    default_bid_increment: int = 1
    default_base_price: int = 1
    default_hold_seconds: int = 30
    default_max_squad_size: int = 13

    # Entity Sport — set ENTITYSPORT_TOKEN in .env (never commit real tokens)
    entitysport_base_url: str = "https://restapi.entitysport.com/v2"
    entitysport_token: str = ""
    entitysport_timeout_seconds: float = 30.0

    jwt_secret: str = "dev-change-me-cric-auction-secret"
    # MVP: return one-time reset codes in the API (no email). Set False for public deploy.
    expose_password_reset_token: bool = True
    max_teams_per_room: int = 10
    max_pauses_per_team: int = 5
    pause_duration_seconds: int = 30
    lot_reveal_seconds: int = 3

    @property
    def is_default_jwt_secret(self) -> bool:
        return self.jwt_secret == "dev-change-me-cric-auction-secret"


@lru_cache
def get_settings() -> Settings:
    return Settings()
