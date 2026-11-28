from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.enums import PlayerRole
from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.auction import AuctionLot
    from app.models.team import Team
    from app.models.tournament import Tournament


class Player(Base, TimestampMixin):
    __tablename__ = "players"
    __table_args__ = (
        UniqueConstraint("tournament_id", "name", name="uq_players_tournament_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(
        ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(16), default=PlayerRole.BAT, nullable=False)
    squad_name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    nationality: Mapped[str | None] = mapped_column(String(80), nullable=True)
    base_price: Mapped[int] = mapped_column(Integer, nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    owned_by_team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.id", ondelete="SET NULL"), nullable=True, index=True
    )
    sold_price: Mapped[int | None] = mapped_column(Integer, nullable=True)

    tournament: Mapped[Tournament] = relationship(back_populates="players")
    owned_by_team: Mapped[Team | None] = relationship(
        back_populates="players", foreign_keys=[owned_by_team_id]
    )
    lot: Mapped[AuctionLot | None] = relationship(back_populates="player", uselist=False)
