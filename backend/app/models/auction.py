from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import AuctionStatus, LotStatus
from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.player import Player
    from app.models.team import Team
    from app.models.tournament import Tournament


class Auction(Base, TimestampMixin):
    __tablename__ = "auctions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(
        ForeignKey("tournaments.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(16), default=AuctionStatus.PENDING, nullable=False, index=True
    )
    current_lot_id: Mapped[int | None] = mapped_column(
        ForeignKey("auction_lots.id", ondelete="SET NULL", use_alter=True, name="fk_auctions_current_lot"),
        nullable=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paused_by_team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), nullable=True
    )
    pause_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lot_seconds_remaining: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reveal_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    tournament: Mapped[Tournament] = relationship(back_populates="auction")
    lots: Mapped[list[AuctionLot]] = relationship(
        back_populates="auction",
        cascade="all, delete-orphan",
        foreign_keys="AuctionLot.auction_id",
        order_by="AuctionLot.sequence",
    )
    current_lot: Mapped[AuctionLot | None] = relationship(
        foreign_keys=[current_lot_id],
        post_update=True,
    )


class AuctionLot(Base, TimestampMixin):
    __tablename__ = "auction_lots"
    __table_args__ = (
        UniqueConstraint("auction_id", "player_id", name="uq_lots_auction_player"),
        UniqueConstraint("auction_id", "sequence", name="uq_lots_auction_sequence"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    auction_id: Mapped[int] = mapped_column(
        ForeignKey("auctions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(16), default=LotStatus.QUEUED, nullable=False, index=True
    )
    opening_price: Mapped[int] = mapped_column(Integer, nullable=False)
    current_price: Mapped[int] = mapped_column(Integer, nullable=False)
    leading_team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), nullable=True
    )
    sold_to_team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), nullable=True
    )
    sold_price: Mapped[int | None] = mapped_column(Integer, nullable=True)
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    auction: Mapped[Auction] = relationship(
        back_populates="lots", foreign_keys=[auction_id]
    )
    player: Mapped[Player] = relationship(back_populates="lot")
    leading_team: Mapped[Team | None] = relationship(foreign_keys=[leading_team_id])
    sold_to_team: Mapped[Team | None] = relationship(foreign_keys=[sold_to_team_id])
    bids: Mapped[list[Bid]] = relationship(
        back_populates="lot", cascade="all, delete-orphan", order_by="Bid.created_at"
    )


class Bid(Base, TimestampMixin):
    __tablename__ = "bids"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lot_id: Mapped[int] = mapped_column(
        ForeignKey("auction_lots.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False)

    lot: Mapped[AuctionLot] = relationship(back_populates="bids")
    team: Mapped[Team] = relationship(back_populates="bids")
