from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.player import Player
    from app.models.team import Team
    from app.models.tournament import Tournament


class MatchImport(Base, TimestampMixin):
    """One finished match imported (e.g. from Cricsheet) for a tournament."""

    __tablename__ = "match_imports"
    __table_args__ = (
        UniqueConstraint(
            "tournament_id", "external_key", name="uq_match_imports_tournament_key"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tournament_id: Mapped[int] = mapped_column(
        ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    external_key: Mapped[str] = mapped_column(String(160), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    played_on: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="cricsheet", nullable=False)

    tournament: Mapped[Tournament] = relationship()
    player_points: Mapped[list[PlayerMatchPoints]] = relationship(
        back_populates="match_import", cascade="all, delete-orphan"
    )


class PlayerMatchPoints(Base, TimestampMixin):
    """Per-player stats and fantasy points for one imported match."""

    __tablename__ = "player_match_points"
    __table_args__ = (
        UniqueConstraint(
            "match_import_id", "player_id", name="uq_player_match_points_match_player"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    match_import_id: Mapped[int] = mapped_column(
        ForeignKey("match_imports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    player_id: Mapped[int] = mapped_column(
        ForeignKey("players.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_name: Mapped[str] = mapped_column(String(120), nullable=False)

    runs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    balls: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    fours: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sixes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wickets: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    catches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    stumpings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    run_outs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    points: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    match_import: Mapped[MatchImport] = relationship(back_populates="player_points")
    player: Mapped[Player] = relationship()
    team: Mapped[Team] = relationship()
