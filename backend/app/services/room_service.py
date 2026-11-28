"""Auction rooms: create from catalog, join with code + team name."""

from __future__ import annotations

import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.enums import AuctionStatus
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.models import Team, Tournament, User
from app.models.tournament import generate_room_code
from app.repositories import TeamRepository, TournamentRepository
from app.schemas import PlayerBulkCreate, PlayerRead, TeamRead, TournamentRead
from app.schemas.catalog import ImportCompetitionRequest
from app.services.player_import import parse_player_upload
from app.services.tournament_service import TournamentService
from app.schemas.rooms import (
    CreateCustomRoomRequest,
    CreateRoomRequest,
    JoinRoomRequest,
    RoomRead,
    RoomSummary,
    RoomTeamRead,
)
from app.services.auction_engine import AuctionEngine
from app.services.catalog_service import CatalogService
from app.services.state_builder import squad_count


class RoomService:
    def __init__(self, session: AsyncSession, settings: Settings | None = None) -> None:
        self._session = session
        self._settings = settings or get_settings()
        self._tournaments = TournamentRepository(session)
        self._teams = TeamRepository(session)
        self._catalog = CatalogService(session, settings=self._settings)
        self._auctions = AuctionEngine(session)

    async def list_my_rooms(self, user: User) -> list[RoomSummary]:
        tournaments = await self._tournaments.list_rooms_for_user(user.id)
        summaries: list[RoomSummary] = []
        for tournament in tournaments:
            if tournament.room_code is None or tournament.auction is None:
                continue
            my_team = next((t for t in tournament.teams if t.owner_user_id == user.id), None)
            summaries.append(
                RoomSummary(
                    room_code=tournament.room_code,
                    name=tournament.name,
                    auction_id=tournament.auction.id,
                    auction_status=AuctionStatus(tournament.auction.status),
                    is_host=tournament.owner_user_id == user.id,
                    team_name=my_team.name if my_team else None,
                    team_count=len(tournament.teams),
                    player_count=len(tournament.players),
                )
            )
        return summaries

    async def create_room(self, user: User, payload: CreateRoomRequest) -> RoomRead:
        settings = self._settings
        budget = payload.default_budget or settings.default_team_budget
        base_price = payload.default_base_price or settings.default_base_price
        squad_size = payload.max_squad_size or settings.default_max_squad_size
        if budget < base_price * squad_size:
            raise ValidationAppError(
                f"Purse {budget} cannot fill a squad of {squad_size} at base "
                f"{base_price} each (needs at least {base_price * squad_size})"
            )
        imported = await self._catalog.import_competition(
            ImportCompetitionRequest(
                competition_id=payload.catalog_competition_id,
                name=payload.name,
                use_suggested_base_prices=False,
                default_budget=budget,
                default_base_price=base_price,
                bid_increment=payload.bid_increment or settings.default_bid_increment,
                max_squad_size=squad_size,
                hold_seconds=payload.hold_seconds or settings.default_hold_seconds,
            )
        )
        tournament = await self._tournaments.get(imported.tournament.id)
        if tournament is None:
            raise NotFoundError("Tournament missing after import")

        tournament.owner_user_id = user.id
        tournament.room_code = await self._unique_room_code()
        tournament.player_order_mode = payload.player_order_mode.value
        tournament.role_order = ",".join(
            role.value for role in (payload.role_order or [])
        )
        await self._session.flush()
        room_code = tournament.room_code

        await self._auctions.create_for_tournament(tournament.id)
        self._session.expire_all()
        return await self.get_room(room_code, user)

    async def create_custom_room(
        self, user: User, payload: CreateCustomRoomRequest
    ) -> RoomRead:
        settings = self._settings
        tournament = Tournament(
            name=payload.name.strip(),
            owner_user_id=user.id,
            room_code=await self._unique_room_code(),
            default_budget=settings.default_team_budget,
            bid_increment=settings.default_bid_increment,
            default_base_price=settings.default_base_price,
            hold_seconds=settings.default_hold_seconds,
            max_squad_size=settings.default_max_squad_size,
            notes="Custom player list import",
            player_order_mode=payload.player_order_mode.value,
            role_order=",".join(role.value for role in (payload.role_order or [])),
        )
        tournament = await self._tournaments.create(tournament)
        tournament_id = tournament.id
        room_code = tournament.room_code
        assert room_code is not None

        await TournamentService(self._session, settings=settings).add_players(
            tournament_id, PlayerBulkCreate(players=payload.players)
        )
        self._session.expire_all()
        await self._auctions.create_for_tournament(tournament_id)
        self._session.expire_all()
        return await self.get_room(room_code, user)

    async def create_custom_room_from_file(
        self,
        user: User,
        *,
        name: str,
        filename: str,
        data: bytes,
        player_order_mode: str = "random",
        role_order: list[str] | None = None,
    ) -> RoomRead:
        from app.core.enums import PlayerOrderMode, PlayerRole

        players, skipped = parse_player_upload(filename=filename, data=data)
        if not players:
            raise ValidationAppError(
                "No valid players found in the file"
                + (f" ({'; '.join(skipped[:3])})" if skipped else "")
            )
        mode = PlayerOrderMode(player_order_mode)
        roles: list[PlayerRole] | None = None
        if role_order:
            roles = [PlayerRole(role) for role in role_order]
        return await self.create_custom_room(
            user,
            CreateCustomRoomRequest(
                name=name,
                players=players,
                player_order_mode=mode,
                role_order=roles,
            ),
        )

    async def join_room(self, user: User, payload: JoinRoomRequest) -> RoomRead:
        tournament = await self._tournaments.get_by_room_code(payload.room_code)
        if tournament is None:
            raise NotFoundError("Auction room not found")
        if tournament.auction is None:
            raise ConflictError("Room has no auction yet")
        if tournament.auction.status == AuctionStatus.COMPLETED:
            raise ConflictError("This auction has already finished")

        existing = await self._teams.get_user_team_in_tournament(
            tournament_id=tournament.id, user_id=user.id
        )
        if existing is not None:
            return await self.get_room(tournament.room_code or payload.room_code, user)

        if tournament.auction.status != AuctionStatus.PENDING:
            raise ConflictError("Auction already started — joining is closed")

        if len(tournament.teams) >= self._settings.max_teams_per_room:
            raise ConflictError("This room is full")

        for team in tournament.teams:
            if team.name.lower() == payload.team_name.lower():
                raise ConflictError("Team name already taken in this room")

        short = self._short_code(payload.team_name, existing_codes={t.short_code for t in tournament.teams})
        team = Team(
            tournament_id=tournament.id,
            owner_user_id=user.id,
            name=payload.team_name,
            short_code=short,
            budget_total=tournament.default_budget,
            budget_remaining=tournament.default_budget,
            pause_uses_remaining=self._settings.max_pauses_per_team,
        )
        room_code = tournament.room_code or payload.room_code
        await self._teams.create(team)
        self._session.expire_all()
        room = await self.get_room(room_code, user)
        await self._publish_lobby(room.auction_id)
        return room

    async def remove_team(
        self, room_code: str, team_id: int, user: User
    ) -> RoomRead:
        tournament = await self._tournaments.get_by_room_code(room_code)
        if tournament is None or tournament.room_code is None:
            raise NotFoundError("Auction room not found")
        if tournament.owner_user_id != user.id:
            raise ForbiddenError("Only the host can remove a team")
        if tournament.auction is None:
            raise ConflictError("Room has no auction yet")
        if tournament.auction.status != AuctionStatus.PENDING:
            raise ConflictError("Cannot remove teams after the auction has started")

        team = next((t for t in tournament.teams if t.id == team_id), None)
        if team is None:
            raise NotFoundError("Team not found in this room")

        code = tournament.room_code
        auction_id = tournament.auction.id
        await self._teams.delete(team)
        self._session.expire_all()
        room = await self.get_room(code, user)
        await self._publish_lobby(auction_id)
        return room

    async def get_room(self, room_code: str, user: User | None = None) -> RoomRead:
        tournament = await self._tournaments.get_by_room_code(room_code)
        if tournament is None or tournament.room_code is None:
            raise NotFoundError("Auction room not found")
        if tournament.auction is None:
            raise ConflictError("Room has no auction yet")

        my_team = None
        is_host = False
        if user is not None:
            is_host = tournament.owner_user_id == user.id
            owned = next((t for t in tournament.teams if t.owner_user_id == user.id), None)
            if owned is not None:
                my_team = TeamRead(
                    id=owned.id,
                    tournament_id=owned.tournament_id,
                    name=owned.name,
                    short_code=owned.short_code,
                    access_key=owned.access_key,
                    budget_total=owned.budget_total,
                    budget_remaining=owned.budget_remaining,
                    squad_count=squad_count(owned),
                )

        tournament_read = TournamentRead.model_validate(tournament)
        if not is_host:
            tournament_read = tournament_read.model_copy(update={"host_key": None})

        return RoomRead(
            room_code=tournament.room_code,
            tournament=tournament_read,
            auction_id=tournament.auction.id,
            auction_status=AuctionStatus(tournament.auction.status),
            is_host=is_host,
            my_team=my_team,
            teams=[
                RoomTeamRead(
                    id=team.id,
                    name=team.name,
                    short_code=team.short_code,
                    owner_username=team.owner.username if team.owner else None,
                    budget_remaining=team.budget_remaining,
                    squad_count=squad_count(team),
                )
                for team in tournament.teams
            ],
            player_count=len(tournament.players),
            players=[
                PlayerRead.model_validate(player)
                for player in sorted(
                    tournament.players,
                    key=lambda p: (p.sort_order, p.id),
                )
            ],
        )

    async def _publish_lobby(self, auction_id: int) -> None:
        """Push auction snapshot so lobby clients see joins/removes over WS."""
        try:
            state = await self._auctions.get_state(auction_id)
        except NotFoundError:
            return
        await AuctionEngine._publish(auction_id, state, event="lobby_updated")

    async def _unique_room_code(self) -> str:
        for _ in range(20):
            code = generate_room_code()
            if not await self._tournaments.room_code_exists(code):
                return code
        raise ValidationAppError("Could not allocate a room code")

    @staticmethod
    def _short_code(team_name: str, *, existing_codes: set[str]) -> str:
        letters = re.sub(r"[^A-Za-z0-9]", "", team_name).upper()
        base = (letters[:3] or "TEM").ljust(3, "X")[:3]
        if base not in existing_codes:
            return base
        for index in range(2, 100):
            candidate = f"{base[:2]}{index}"[:8]
            if candidate not in existing_codes:
                return candidate
        return generate_room_code()[:4]
