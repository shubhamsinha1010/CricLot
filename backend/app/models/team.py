from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.tournament import generate_access_key

if TYPE_CHECKING:
    from app.models.auction import Bid
    from app.models.player import Player
    from app.models.tournament import Tournament
    from app.models.user import User


class Team(Base, TimestampMixin):
    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("tournament_id", "name", name="uq_teams_tournament_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(
        ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    short_code: Mapped[str] = mapped_column(String(8), nullable=False)
    access_key: Mapped[str] = mapped_column(
        String(64), unique=True, default=generate_access_key, nullable=False
    )
    budget_total: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_remaining: Mapped[int] = mapped_column(Integer, nullable=False)
    pause_uses_remaining: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    # Fantasy leadership — multipliers apply on match points (C ×3, VC ×2).
    # use_alter: players also FK back to teams (owned_by_team_id).
    captain_player_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "players.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_teams_captain_player",
        ),
        nullable=True,
    )
    vice_captain_player_id: Mapped[int | None] = mapped_column(
        ForeignKey(
            "players.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_teams_vice_captain_player",
        ),
        nullable=True,
    )

    tournament: Mapped[Tournament] = relationship(back_populates="teams")
    owner: Mapped[User | None] = relationship(back_populates="teams")
    players: Mapped[list[Player]] = relationship(
        back_populates="owned_by_team",
        foreign_keys="Player.owned_by_team_id",
    )
    bids: Mapped[list[Bid]] = relationship(back_populates="team")
