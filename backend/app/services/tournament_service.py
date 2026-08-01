from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.enums import AuctionStatus
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.models import Player, Team, Tournament, User
from app.repositories import PlayerRepository, TeamRepository, TournamentRepository
from app.schemas import (
    PlayerBulkCreate,
    PlayerCreate,
    PlayerImportResult,
    PlayerRead,
    TeamCreate,
    TeamRead,
    TournamentCreate,
    TournamentDetail,
    TournamentRead,
)
from app.services.auction_engine import AuctionEngine
from app.services.player_import import parse_player_upload
from app.services.state_builder import squad_count


class TournamentService:
    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._tournaments = TournamentRepository(session)
        self._teams = TeamRepository(session)
        self._players = PlayerRepository(session)
        self._auctions = AuctionEngine(session)

    async def create_tournament(self, payload: TournamentCreate) -> TournamentRead:
        settings = self._settings
        tournament = Tournament(
            name=payload.name.strip(),
            default_budget=payload.default_budget or settings.default_team_budget,
            bid_increment=payload.bid_increment or settings.default_bid_increment,
            default_base_price=payload.default_base_price or settings.default_base_price,
            hold_seconds=payload.hold_seconds or settings.default_hold_seconds,
            max_squad_size=payload.max_squad_size or settings.default_max_squad_size,
            notes=payload.notes,
        )
        created = await self._tournaments.create(tournament)
        return TournamentRead.model_validate(created)

    async def get_detail(
        self,
        tournament_id: int,
        *,
        host_key: str | None = None,
        user: User | None = None,
    ) -> TournamentDetail:
        tournament = await self._tournaments.get_with_relations(tournament_id)
        if tournament is None:
            raise NotFoundError("Tournament not found")

        is_host = False
        if host_key and tournament.host_key == host_key:
            is_host = True
        elif user is not None and tournament.owner_user_id == user.id:
            is_host = True

        teams = [
            TeamRead(
                id=team.id,
                tournament_id=team.tournament_id,
                name=team.name,
                short_code=team.short_code,
                access_key=team.access_key if is_host else None,
                budget_total=team.budget_total,
                budget_remaining=team.budget_remaining,
                squad_count=squad_count(team),
            )
            for team in tournament.teams
        ]
        players = [PlayerRead.model_validate(p) for p in tournament.players]
        auction = tournament.auction
        return TournamentDetail(
            id=tournament.id,
            name=tournament.name,
            host_key=tournament.host_key if is_host else None,
            room_code=tournament.room_code,
            default_budget=tournament.default_budget,
            bid_increment=tournament.bid_increment,
            default_base_price=tournament.default_base_price,
            hold_seconds=tournament.hold_seconds,
            max_squad_size=tournament.max_squad_size,
            notes=tournament.notes,
            teams=teams,
            players=players,
            auction_id=auction.id if auction else None,
            auction_status=AuctionStatus(auction.status) if auction else None,
        )

    async def add_team(self, tournament_id: int, payload: TeamCreate) -> TeamRead:
        tournament = await self._require_mutable_tournament(tournament_id)
        budget = payload.budget_total or tournament.default_budget
        team = Team(
            tournament_id=tournament.id,
            name=payload.name.strip(),
            short_code=payload.short_code,
            budget_total=budget,
            budget_remaining=budget,
            pause_uses_remaining=self._settings.max_pauses_per_team,
        )
        created = await self._teams.create(team)
        return TeamRead(
            id=created.id,
            tournament_id=created.tournament_id,
            name=created.name,
            short_code=created.short_code,
            access_key=created.access_key,
            budget_total=created.budget_total,
            budget_remaining=created.budget_remaining,
            squad_count=0,
        )

    async def add_players(
        self, tournament_id: int, payload: PlayerBulkCreate | PlayerCreate
    ) -> list[PlayerRead]:
        tournament = await self._require_mutable_tournament(tournament_id)
        items = payload.players if isinstance(payload, PlayerBulkCreate) else [payload]
        created = await self._persist_players(tournament, items)
        await self._session.flush()
        self._session.expire_all()
        tournament = await self._require_mutable_tournament(tournament_id)
        if tournament.auction is not None:
            await self._auctions.rebuild_pending_lots(tournament.id)
        return created

    async def import_players_file(
        self,
        tournament_id: int,
        *,
        filename: str,
        data: bytes,
    ) -> PlayerImportResult:
        tournament = await self._require_mutable_tournament(tournament_id)
        items, skipped = parse_player_upload(filename=filename, data=data)
        if not items:
            raise ValidationAppError(
                "No valid players found in the file"
                + (f" ({'; '.join(skipped[:3])})" if skipped else "")
            )
        created = await self._persist_players(tournament, items)
        await self._session.flush()
        self._session.expire_all()
        tournament = await self._require_mutable_tournament(tournament_id)
        if tournament.auction is not None:
            await self._auctions.rebuild_pending_lots(tournament.id)
        return PlayerImportResult(
            imported=len(created),
            players=created,
            skipped=skipped,
        )

    async def _persist_players(
        self, tournament: Tournament, items: list[PlayerCreate]
    ) -> list[PlayerRead]:
        players = [
            Player(
                tournament_id=tournament.id,
                name=item.name.strip(),
                role=item.role.value,
                base_price=item.base_price or tournament.default_base_price,
                sort_order=item.sort_order,
                squad_name=(item.squad_name.strip() if item.squad_name else None),
                nationality=(item.nationality.strip() if item.nationality else None),
            )
            for item in items
        ]
        created = await self._players.create_many(players)
        return [PlayerRead.model_validate(p) for p in created]

    async def assert_host(self, tournament_id: int, host_key: str) -> Tournament:
        return await self.assert_host_access(tournament_id, host_key=host_key)

    async def assert_host_access(
        self,
        tournament_id: int,
        *,
        host_key: str | None = None,
        user: User | None = None,
    ) -> Tournament:
        tournament = await self._tournaments.get(tournament_id)
        if tournament is None:
            raise NotFoundError("Tournament not found")
        if host_key and tournament.host_key == host_key:
            return tournament
        if user is not None and tournament.owner_user_id == user.id:
            return tournament
        raise ForbiddenError("Host access required")

    async def _require_mutable_tournament(self, tournament_id: int) -> Tournament:
        tournament = await self._tournaments.get_with_relations(tournament_id)
        if tournament is None:
            raise NotFoundError("Tournament not found")
        if tournament.auction and tournament.auction.status != AuctionStatus.PENDING:
            raise ConflictError("Cannot modify tournament after auction has started")
        return tournament
