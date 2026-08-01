from collections.abc import Sequence

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Auction, AuctionLot, Bid, Player, Team, Tournament, User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, user: User) -> User:
        self._session.add(user)
        await self._session.flush()
        await self._session.refresh(user)
        return user

    async def get(self, user_id: int) -> User | None:
        return await self._session.get(User, user_id)

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_reset_token_hash(self, token_hash: str) -> User | None:
        stmt = select(User).where(User.password_reset_token_hash == token_hash)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()


class TournamentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, tournament: Tournament) -> Tournament:
        self._session.add(tournament)
        await self._session.flush()
        await self._session.refresh(tournament)
        return tournament

    async def get(self, tournament_id: int) -> Tournament | None:
        return await self._session.get(Tournament, tournament_id)

    async def get_with_relations(self, tournament_id: int) -> Tournament | None:
        stmt = (
            select(Tournament)
            .where(Tournament.id == tournament_id)
            .options(
                selectinload(Tournament.teams).selectinload(Team.players),
                selectinload(Tournament.teams).selectinload(Team.owner),
                selectinload(Tournament.players),
                selectinload(Tournament.auction),
                selectinload(Tournament.owner),
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_host_key(self, host_key: str) -> Tournament | None:
        stmt = select(Tournament).where(Tournament.host_key == host_key)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_room_code(self, room_code: str) -> Tournament | None:
        stmt = (
            select(Tournament)
            .where(Tournament.room_code == room_code.upper())
            .options(
                selectinload(Tournament.teams).selectinload(Team.players),
                selectinload(Tournament.teams).selectinload(Team.owner),
                selectinload(Tournament.players),
                selectinload(Tournament.auction),
                selectinload(Tournament.owner),
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def room_code_exists(self, room_code: str) -> bool:
        stmt = select(Tournament.id).where(Tournament.room_code == room_code.upper())
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none() is not None

    async def list_rooms_for_user(self, user_id: int) -> Sequence[Tournament]:
        stmt = (
            select(Tournament)
            .outerjoin(Team, Team.tournament_id == Tournament.id)
            .where(
                Tournament.room_code.is_not(None),
                or_(
                    Tournament.owner_user_id == user_id,
                    Team.owner_user_id == user_id,
                ),
            )
            .options(
                selectinload(Tournament.teams).selectinload(Team.owner),
                selectinload(Tournament.players),
                selectinload(Tournament.auction),
            )
            .order_by(Tournament.id.desc())
            .distinct()
        )
        result = await self._session.execute(stmt)
        return result.scalars().unique().all()


class TeamRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, team: Team) -> Team:
        self._session.add(team)
        await self._session.flush()
        await self._session.refresh(team)
        return team

    async def get(self, team_id: int) -> Team | None:
        return await self._session.get(Team, team_id)

    async def get_by_access_key(self, access_key: str) -> Team | None:
        stmt = (
            select(Team)
            .where(Team.access_key == access_key)
            .options(selectinload(Team.tournament), selectinload(Team.players))
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_user_team_in_tournament(
        self, *, tournament_id: int, user_id: int
    ) -> Team | None:
        stmt = (
            select(Team)
            .where(Team.tournament_id == tournament_id, Team.owner_user_id == user_id)
            .options(selectinload(Team.players), selectinload(Team.owner))
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_for_tournament(self, tournament_id: int) -> Sequence[Team]:
        stmt = (
            select(Team)
            .where(Team.tournament_id == tournament_id)
            .options(selectinload(Team.players), selectinload(Team.owner))
            .order_by(Team.id)
        )
        result = await self._session.execute(stmt)
        return result.scalars().all()

    async def delete(self, team: Team) -> None:
        await self._session.delete(team)
        await self._session.flush()


class PlayerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_many(self, players: list[Player]) -> list[Player]:
        self._session.add_all(players)
        await self._session.flush()
        # IDs are populated by flush; skip N refresh round-trips on import.
        return players

    async def list_for_tournament(self, tournament_id: int) -> Sequence[Player]:
        stmt = (
            select(Player)
            .where(Player.tournament_id == tournament_id)
            .order_by(Player.sort_order, Player.id)
        )
        result = await self._session.execute(stmt)
        return result.scalars().all()


class AuctionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(self, auction: Auction) -> Auction:
        self._session.add(auction)
        await self._session.flush()
        await self._session.refresh(auction)
        return auction

    async def get(self, auction_id: int) -> Auction | None:
        return await self._session.get(Auction, auction_id)

    async def get_tournament_id(self, auction_id: int) -> int | None:
        stmt = select(Auction.tournament_id).where(Auction.id == auction_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_for_tournament(self, tournament_id: int) -> Auction | None:
        stmt = select(Auction).where(Auction.tournament_id == tournament_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_live_ids(self) -> Sequence[int]:
        from app.core.enums import AuctionStatus

        stmt = select(Auction.id).where(Auction.status == AuctionStatus.LIVE)
        result = await self._session.execute(stmt)
        return result.scalars().all()

    async def get_with_state(self, auction_id: int) -> Auction | None:
        # Load player for every lot; bids only for the open current lot
        # (recent_bids is only shown for the live lot).
        stmt = (
            select(Auction)
            .where(Auction.id == auction_id)
            .options(
                selectinload(Auction.tournament)
                .selectinload(Tournament.teams)
                .selectinload(Team.players),
                selectinload(Auction.lots).selectinload(AuctionLot.player),
                selectinload(Auction.current_lot).selectinload(AuctionLot.player),
                selectinload(Auction.current_lot)
                .selectinload(AuctionLot.bids)
                .selectinload(Bid.team),
            )
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def add_lots(self, lots: list[AuctionLot]) -> list[AuctionLot]:
        self._session.add_all(lots)
        await self._session.flush()
        return lots

    async def add_bid(self, bid: Bid) -> Bid:
        self._session.add(bid)
        await self._session.flush()
        await self._session.refresh(bid)
        return bid
