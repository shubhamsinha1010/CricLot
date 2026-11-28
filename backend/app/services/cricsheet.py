"""Parse Cricsheet JSON match files into per-player batting/bowling/fielding stats.

Format: https://cricsheet.org/format/json/
We only need finished-match JSON (no live feed). YAML is not supported — download
the JSON zip from Cricsheet (same matches).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from app.core.exceptions import ValidationAppError
from app.services.scoring_rules import PlayerStats

# Dismissals credited to the bowler.
_BOWLER_KINDS = frozenset(
    {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
)


@dataclass
class ParsedMatch:
    external_key: str
    title: str
    played_on: str | None
    teams: list[str]
    players: dict[str, PlayerStats] = field(default_factory=dict)


def parse_cricsheet_json(raw: str | bytes) -> ParsedMatch:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValidationAppError(f"Invalid Cricsheet JSON: {exc.msg}") from exc
    if not isinstance(data, dict):
        raise ValidationAppError("Cricsheet file must be a JSON object")
    return _parse_match(data)


def _parse_match(data: dict[str, Any]) -> ParsedMatch:
    info = data.get("info")
    innings = data.get("innings")
    if not isinstance(info, dict):
        raise ValidationAppError("Cricsheet file missing info block")
    if not isinstance(innings, list):
        raise ValidationAppError("Cricsheet file missing innings list")

    teams = [str(t) for t in (info.get("teams") or [])]
    dates = info.get("dates") or []
    played_on = str(dates[0]) if dates else None
    title = " vs ".join(teams) if len(teams) >= 2 else (teams[0] if teams else "Match")
    if played_on:
        title = f"{title} ({played_on})"

    external_key = _external_key(info, teams, played_on)
    stats: dict[str, PlayerStats] = {}

    # Seed from the declared XI so non-batters still appear if they field/bowl.
    players_block = info.get("players") or {}
    if isinstance(players_block, dict):
        for names in players_block.values():
            if not isinstance(names, list):
                continue
            for name in names:
                stats.setdefault(str(name), PlayerStats())

    for innings_block in innings:
        if not isinstance(innings_block, dict):
            continue
        if innings_block.get("forfeited"):
            continue
        overs = innings_block.get("overs") or []
        if not isinstance(overs, list):
            continue
        for over in overs:
            if not isinstance(over, dict):
                continue
            deliveries = over.get("deliveries") or []
            if not isinstance(deliveries, list):
                continue
            for delivery in deliveries:
                if isinstance(delivery, dict):
                    _apply_delivery(stats, delivery)

    return ParsedMatch(
        external_key=external_key,
        title=title,
        played_on=played_on,
        teams=teams,
        players=stats,
    )


def _external_key(info: dict[str, Any], teams: list[str], played_on: str | None) -> str:
    """Stable id so re-importing the same match replaces points instead of doubling."""
    event = info.get("event") if isinstance(info.get("event"), dict) else {}
    parts = [
        str(info.get("season") or ""),
        str(event.get("name") or info.get("competition") or ""),
        str(event.get("match_number") or event.get("stage") or ""),
        played_on or "",
        " vs ".join(sorted(teams)),
    ]
    joined = "|".join(parts).strip("|")
    if joined.replace("|", ""):
        digest = hashlib.sha1(joined.encode(), usedforsecurity=False).hexdigest()[:16]
        return f"cs:{digest}"
    # Fallback: hash the team list alone.
    digest = hashlib.sha1(" vs ".join(teams).encode(), usedforsecurity=False).hexdigest()[
        :16
    ]
    return f"cs:{digest}"


def _apply_delivery(stats: dict[str, PlayerStats], delivery: dict[str, Any]) -> None:
    batter = str(delivery.get("batter") or "")
    bowler = str(delivery.get("bowler") or "")
    runs = delivery.get("runs") if isinstance(delivery.get("runs"), dict) else {}
    extras = delivery.get("extras") if isinstance(delivery.get("extras"), dict) else {}
    batter_runs = int(runs.get("batter") or 0)
    is_wide = "wides" in extras
    is_noball = "noballs" in extras
    non_boundary = bool(runs.get("non_boundary"))

    if batter:
        bat = stats.setdefault(batter, PlayerStats())
        bat.runs += batter_runs
        # Wides do not count as a ball faced; no-balls do.
        if not is_wide:
            bat.balls += 1
        if not non_boundary:
            if batter_runs == 4:
                bat.fours += 1
            elif batter_runs == 6:
                bat.sixes += 1

    wickets = delivery.get("wickets") or []
    if isinstance(wickets, list):
        for wicket in wickets:
            if not isinstance(wicket, dict):
                continue
            kind = str(wicket.get("kind") or "").lower()
            if bowler and kind in _BOWLER_KINDS:
                stats.setdefault(bowler, PlayerStats()).wickets += 1
            _apply_fielding(stats, kind, wicket.get("fielders") or [])


def _apply_fielding(
    stats: dict[str, PlayerStats], kind: str, fielders: Any
) -> None:
    if not isinstance(fielders, list) or not fielders:
        # caught and bowled with no fielder list — credit the catch to nobody here;
        # the bowler already got the wicket.
        return
    first = fielders[0]
    name = first.get("name") if isinstance(first, dict) else first
    if not name:
        return
    fielder = stats.setdefault(str(name), PlayerStats())
    if kind == "caught":
        fielder.catches += 1
    elif kind == "caught and bowled":
        # Fielder entry is usually the bowler; still count the catch.
        fielder.catches += 1
    elif kind == "stumped":
        fielder.stumpings += 1
    elif kind == "run out":
        fielder.run_outs += 1
