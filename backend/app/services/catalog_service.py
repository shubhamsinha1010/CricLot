"""Auction-ready player pools from the local curated catalog."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.enums import PlayerRole
from app.data.local_catalog import LocalCatalogStore
from app.models import Player, Tournament
from app.repositories import PlayerRepository, TournamentRepository
from app.schemas import PlayerRead, TournamentRead
from app.schemas.catalog import (
    CatalogCompetition,
    CatalogCompetitionDetail,
    CatalogFixture,
    CatalogFixturesResponse,
    CatalogFixtureTeam,
    CatalogPlayer,
    ImportCompetitionRequest,
    ImportCompetitionResult,
)

_ROLE_MAP = {
    "bat": PlayerRole.BAT,
    "batsman": PlayerRole.BAT,
    "batter": PlayerRole.BAT,
    "bowl": PlayerRole.BOWL,
    "bowler": PlayerRole.BOWL,
    "all": PlayerRole.AR,
    "ar": PlayerRole.AR,
    "allrounder": PlayerRole.AR,
    "all-rounder": PlayerRole.AR,
    "wk": PlayerRole.WK,
    "wicketkeeper": PlayerRole.WK,
    "wicket-keeper": PlayerRole.WK,
}


class CatalogService:
    def __init__(
        self,
        session: AsyncSession | None = None,
        *,
        store: LocalCatalogStore | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._store = store or LocalCatalogStore()

    async def list_competitions(self) -> list[CatalogCompetition]:
        return [self._to_competition(item) for item in self._store.list_tournaments()]

    async def get_competition_players(self, competition_id: int) -> CatalogCompetitionDetail:
        raw = self._store.get_tournament(competition_id)
        players = self._map_players(raw.get("players") or [])
        competition = self._to_competition(raw)
        team_names = {p.team_name for p in players if p.team_name}
        return CatalogCompetitionDetail(
            **competition.model_dump(),
            squad_count=len(team_names),
            player_count=len(players),
            players=players,
            has_fixtures=competition_id in self._store.list_fixture_competition_ids(),
        )

    async def get_fixtures(self, competition_id: int) -> CatalogFixturesResponse:
        # Ensure competition exists in catalog
        self._store.get_tournament(competition_id)
        raw = self._store.get_fixtures(competition_id)
        return CatalogFixturesResponse(
            competition_id=int(raw["competition_id"]),
            title=str(raw.get("title") or ""),
            source=raw.get("source"),
            teams=[CatalogFixtureTeam.model_validate(t) for t in raw.get("teams") or []],
            fixtures=[CatalogFixture.model_validate(f) for f in raw.get("fixtures") or []],
        )

    async def import_competition(
        self, payload: ImportCompetitionRequest
    ) -> ImportCompetitionResult:
        if self._session is None:
            raise RuntimeError("CatalogService requires a DB session for import")

        detail = await self.get_competition_players(payload.competition_id)
        settings = self._settings
        base_price = payload.default_base_price or settings.default_base_price
        tournament = Tournament(
            name=(payload.name or detail.title).strip(),
            default_budget=payload.default_budget or settings.default_team_budget,
            bid_increment=payload.bid_increment or settings.default_bid_increment,
            default_base_price=base_price,
            hold_seconds=payload.hold_seconds or settings.default_hold_seconds,
            max_squad_size=payload.max_squad_size or settings.default_max_squad_size,
            notes=(
                f"Imported from local catalog #{detail.id}"
                f" ({detail.category or 'n/a'}, {detail.season or 'n/a'})"
            ),
        )
        created = await TournamentRepository(self._session).create(tournament)

        player_models = [
            Player(
                tournament_id=created.id,
                name=player.name,
                role=player.role.value,
                squad_name=player.team_name,
                nationality=player.nationality,
                base_price=base_price,
                sort_order=index,
            )
            for index, player in enumerate(detail.players, start=1)
        ]
        saved = await PlayerRepository(self._session).create_many(player_models)

        return ImportCompetitionResult(
            tournament=TournamentRead.model_validate(created),
            players=[PlayerRead.model_validate(p) for p in saved],
            source_competition_id=detail.id,
            source_title=detail.title,
            imported_at=datetime.now(timezone.utc),
        )

    def _map_players(self, raw_players: list[dict[str, Any]]) -> list[CatalogPlayer]:
        mapped: list[CatalogPlayer] = []
        for index, raw in enumerate(raw_players, start=1):
            name = (raw.get("name") or "").strip()
            if not name:
                continue
            mapped.append(
                CatalogPlayer(
                    external_id=int(raw.get("external_id") or index),
                    name=name,
                    short_name=raw.get("short_name"),
                    role=self._map_role(raw.get("role")),
                    nationality=raw.get("nationality"),
                    fantasy_rating=None,
                    suggested_base_price=int(
                        raw.get("base_price") or self._settings.default_base_price
                    ),
                    team_name=raw.get("team_name"),
                    team_abbr=raw.get("team_abbr"),
                )
            )
        return sorted(mapped, key=lambda p: (p.role.value, p.name.lower()))

    @staticmethod
    def _map_role(raw: str | None) -> PlayerRole:
        if not raw:
            return PlayerRole.BAT
        return _ROLE_MAP.get(str(raw).strip().lower(), PlayerRole.BAT)

    @staticmethod
    def _to_competition(item: dict[str, Any]) -> CatalogCompetition:
        return CatalogCompetition(
            id=int(item["id"]),
            title=item.get("title") or f"Tournament {item.get('id')}",
            abbreviation=item.get("abbreviation"),
            category=item.get("category"),
            status=item.get("status"),
            season=str(item["season"]) if item.get("season") is not None else None,
            date_start=item.get("date_start"),
            date_end=item.get("date_end"),
            total_matches=item.get("total_matches"),
            game_format=item.get("game_format"),
        )
