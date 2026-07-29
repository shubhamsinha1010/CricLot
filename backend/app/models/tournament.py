from __future__ import annotations

import secrets
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.auction import Auction
    from app.models.player import Player
    from app.models.team import Team
    from app.models.user import User


def generate_access_key() -> str:
    return secrets.token_urlsafe(24)


def generate_room_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(6))


class Tournament(Base, TimestampMixin):
    __tablename__ = "tournaments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    host_key: Mapped[str] = mapped_column(
        String(64), unique=True, default=generate_access_key, nullable=False
    )
    room_code: Mapped[str | None] = mapped_column(
        String(8), unique=True, index=True, nullable=True
    )
    owner_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    default_budget: Mapped[int] = mapped_column(Integer, nullable=False)
    bid_increment: Mapped[int] = mapped_column(Integer, nullable=False)
    default_base_price: Mapped[int] = mapped_column(Integer, nullable=False)
    hold_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    max_squad_size: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    player_order_mode: Mapped[str] = mapped_column(
        String(16), default="random", nullable=False
    )
    role_order: Mapped[str] = mapped_column(
        String(64), default="bat,ar,wk,bowl", nullable=False
    )

    owner: Mapped[User | None] = relationship(back_populates="owned_tournaments")
    teams: Mapped[list[Team]] = relationship(
        back_populates="tournament", cascade="all, delete-orphan"
    )
    players: Mapped[list[Player]] = relationship(
        back_populates="tournament", cascade="all, delete-orphan"
    )
    auction: Mapped[Auction | None] = relationship(
        back_populates="tournament", uselist=False, cascade="all, delete-orphan"
    )
