"""Career stats for the auction card, from EntitySport, matched on exact player name."""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path
from typing import Any

from app.core.exceptions import AppError
from app.integrations.entitysport import EntitySportClient
from app.schemas import PlayerCareerStats
from app.services.name_match import normalize_name

_IDS_PATH = Path(__file__).resolve().parents[1] / "data" / "catalog" / "entitysport_ids.json"
_FORMATS = ("t20", "odi", "test", "lista", "firstclass")  # first one the player has played

# ponytail: process-lifetime cache; career stats move slowly and the free token is rate
# limited. Add a TTL if a long-running process starts showing stale numbers.
_cache: dict[int, PlayerCareerStats | None] = {}


@cache
def _entitysport_ids() -> dict[str, int]:
    return json.loads(_IDS_PATH.read_text(encoding="utf-8"))


def _num(value: Any) -> float | None:
    try:
        n = float(value)
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def summarize(raw: dict[str, Any]) -> PlayerCareerStats | None:
    batting = raw.get("batting") or {}
    bowling = raw.get("bowling") or {}
    for fmt in _FORMATS:
        bat = batting.get(fmt) or {}
        bowl = bowling.get(fmt) or {}
        matches = int(bat.get("matches") or bowl.get("matches") or 0)
        if not matches:
            continue
        wickets = int(bowl.get("wickets") or 0)
        return PlayerCareerStats(
            format=fmt,
            matches=matches,
            runs=int(bat.get("runs") or 0),
            batting_average=_num(bat.get("average")),
            strike_rate=_num(bat.get("strike")),
            wickets=wickets,
            economy=_num(bowl.get("econ")) if int(bowl.get("balls") or 0) else None,
        )
    return None


async def get_career_stats(
    player_name: str, client: EntitySportClient | None = None
) -> PlayerCareerStats | None:
    """None when the player isn't in EntitySport's free data or the provider is down."""
    pid = _entitysport_ids().get(normalize_name(player_name))
    if pid is None:
        return None
    if pid not in _cache:
        try:
            raw = await (client or EntitySportClient()).get_player_stats(pid)
        except AppError:
            return None  # don't cache failures; a later card view can retry
        _cache[pid] = summarize(raw)
    return _cache[pid]
