"""SQLite-friendly schema bootstrap for local MVP (create + additive columns)."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.db.base import Base


async def prepare_database(conn: AsyncConnection) -> None:
    await conn.run_sync(Base.metadata.create_all)
    await conn.run_sync(_sqlite_add_missing_columns)
    await conn.run_sync(_migrate_to_lakh_rules)
    await conn.run_sync(_backfill_player_catalog_meta)


def _backfill_player_catalog_meta(sync_conn) -> None:
    """Fill squad_name / nationality on existing players from local catalog."""
    import json
    import re
    from pathlib import Path

    dialect = sync_conn.dialect.name
    if dialect != "sqlite":
        return
    cols = {
        row[1]
        for row in sync_conn.execute(text("PRAGMA table_info(players)")).fetchall()
    }
    if "squad_name" not in cols or "nationality" not in cols:
        return

    catalog_path = (
        Path(__file__).resolve().parents[1] / "data" / "catalog" / "tournaments.json"
    )
    if not catalog_path.exists():
        return

    by_competition: dict[int, dict[str, dict]] = {}
    for tournament in json.loads(catalog_path.read_text()).get("tournaments", []):
        mapping: dict[str, dict] = {}
        for player in tournament.get("players") or []:
            name = (player.get("name") or "").strip().lower()
            if name:
                mapping[name] = player
        by_competition[int(tournament["id"])] = mapping

    tournaments = sync_conn.execute(
        text("SELECT id, notes FROM tournaments")
    ).fetchall()
    for tournament_id, notes in tournaments:
        match = re.search(r"local catalog #(\d+)", notes or "")
        if not match:
            continue
        catalog_id = int(match.group(1))
        mapping = by_competition.get(catalog_id)
        if not mapping:
            continue
        rows = sync_conn.execute(
            text("SELECT id, name FROM players WHERE tournament_id = :tid"),
            {"tid": tournament_id},
        ).fetchall()
        for player_id, name in rows:
            meta = mapping.get((name or "").strip().lower())
            if not meta:
                continue
            sync_conn.execute(
                text(
                    "UPDATE players SET squad_name = :squad, nationality = :nat "
                    "WHERE id = :pid"
                ),
                {
                    "pid": player_id,
                    "squad": meta.get("team_name"),
                    "nat": meta.get("nationality"),
                },
            )


def _sqlite_add_missing_columns(sync_conn) -> None:
    dialect = sync_conn.dialect.name
    if dialect != "sqlite":
        return

    def columns(table: str) -> set[str]:
        rows = sync_conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
        return {row[1] for row in rows}

    alters: list[tuple[str, str, str]] = [
        ("tournaments", "room_code", "room_code VARCHAR(8)"),
        ("tournaments", "owner_user_id", "owner_user_id INTEGER"),
        ("teams", "owner_user_id", "owner_user_id INTEGER"),
        ("teams", "pause_uses_remaining", "pause_uses_remaining INTEGER NOT NULL DEFAULT 5"),
        ("teams", "captain_player_id", "captain_player_id INTEGER"),
        ("teams", "vice_captain_player_id", "vice_captain_player_id INTEGER"),
        ("auctions", "paused_by_team_id", "paused_by_team_id INTEGER"),
        ("auctions", "pause_ends_at", "pause_ends_at DATETIME"),
        ("auctions", "lot_seconds_remaining", "lot_seconds_remaining INTEGER"),
        ("auctions", "reveal_ends_at", "reveal_ends_at DATETIME"),
        ("players", "squad_name", "squad_name VARCHAR(80)"),
        ("players", "nationality", "nationality VARCHAR(80)"),
        ("tournaments", "player_order_mode", "player_order_mode VARCHAR(16) NOT NULL DEFAULT 'random'"),
        ("tournaments", "role_order", "role_order VARCHAR(64) NOT NULL DEFAULT 'bat,ar,wk,bowl'"),
        ("users", "password_reset_token_hash", "password_reset_token_hash VARCHAR(64)"),
        ("users", "password_reset_expires_at", "password_reset_expires_at DATETIME"),
    ]
    for table, column, ddl in alters:
        existing = columns(table)
        if column not in existing:
            sync_conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {ddl}"))


def _migrate_to_lakh_rules(sync_conn) -> None:
    """Convert legacy 20000/20-unit rooms to 200L purse / 1L base."""
    dialect = sync_conn.dialect.name
    if dialect != "sqlite":
        return

    # Only legacy rooms (20000-unit purses) qualify. Hosts can now set their own
    # base price and increment, so those must never trigger a reset on boot.
    rows = sync_conn.execute(
        text("SELECT id FROM tournaments WHERE default_budget > 1000")
    ).fetchall()
    for (tournament_id,) in rows:
        sync_conn.execute(
            text(
                "UPDATE tournaments SET "
                "default_budget = 200, default_base_price = 1, bid_increment = 1, "
                "max_squad_size = CASE WHEN max_squad_size > 13 THEN 13 ELSE max_squad_size END "
                "WHERE id = :tid"
            ),
            {"tid": tournament_id},
        )
        # All players use 1L base going forward
        sync_conn.execute(
            text("UPDATE players SET base_price = 1 WHERE tournament_id = :tid"),
            {"tid": tournament_id},
        )
        # Scale already-sold prices from old units (base was 20) into Lakhs
        sync_conn.execute(
            text(
                "UPDATE players SET sold_price = CASE "
                "WHEN sold_price IS NULL THEN NULL "
                "WHEN sold_price < 20 THEN 1 "
                "ELSE CAST(sold_price / 20 AS INTEGER) END "
                "WHERE tournament_id = :tid AND owned_by_team_id IS NOT NULL "
                "AND sold_price IS NOT NULL AND sold_price >= 20"
            ),
            {"tid": tournament_id},
        )
        sync_conn.execute(
            text(
                "UPDATE auction_lots SET opening_price = 1, current_price = 1 "
                "WHERE auction_id IN (SELECT id FROM auctions WHERE tournament_id = :tid) "
                "AND status IN ('queued', 'open') AND leading_team_id IS NULL"
            ),
            {"tid": tournament_id},
        )
        sync_conn.execute(
            text(
                "UPDATE auction_lots SET "
                "opening_price = CASE WHEN opening_price < 20 THEN 1 ELSE CAST(opening_price / 20 AS INTEGER) END, "
                "current_price = CASE WHEN current_price < 20 THEN 1 ELSE CAST(current_price / 20 AS INTEGER) END, "
                "sold_price = CASE WHEN sold_price IS NULL THEN NULL "
                "WHEN sold_price < 20 THEN 1 ELSE CAST(sold_price / 20 AS INTEGER) END "
                "WHERE auction_id IN (SELECT id FROM auctions WHERE tournament_id = :tid) "
                "AND (status = 'sold' OR leading_team_id IS NOT NULL)"
            ),
            {"tid": tournament_id},
        )
        teams = sync_conn.execute(
            text("SELECT id FROM teams WHERE tournament_id = :tid"),
            {"tid": tournament_id},
        ).fetchall()
        for (team_id,) in teams:
            spent = sync_conn.execute(
                text(
                    "SELECT COALESCE(SUM(sold_price), 0) FROM players "
                    "WHERE owned_by_team_id = :team_id"
                ),
                {"team_id": team_id},
            ).scalar()
            spent_i = int(spent or 0)
            sync_conn.execute(
                text(
                    "UPDATE teams SET budget_total = 200, "
                    "budget_remaining = :remaining WHERE id = :team_id"
                ),
                {"team_id": team_id, "remaining": max(0, 200 - spent_i)},
            )
