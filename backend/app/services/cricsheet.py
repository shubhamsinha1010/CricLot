"""Parse Cricsheet JSON match files into per-player batting/bowling/fielding stats.

Format: https://cricsheet.org/format/json/
JSON only — download the JSON zip from Cricsheet (same matches as YAML).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from app.core.exceptions import ValidationAppError
from app.services.scoring_rules import PlayerStats

_BOWLER_KINDS = frozenset(
    {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
)
_BOWLED_LBW = frozenset({"bowled", "lbw"})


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

    players_block = info.get("players") or {}
    if isinstance(players_block, dict):
        for names in players_block.values():
            if not isinstance(names, list):
                continue
            for name in names:
                row = stats.setdefault(str(name), PlayerStats())
                row.in_playing_xi = True

    # Cricsheet: info.player_of_match is a list of names (usually one).
    pom = info.get("player_of_match") or []
    if isinstance(pom, str):
        pom = [pom]
    if isinstance(pom, list):
        for name in pom:
            if name:
                stats.setdefault(str(name), PlayerStats()).man_of_the_match = True

    for innings_block in innings:
        if not isinstance(innings_block, dict) or innings_block.get("forfeited"):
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
            _apply_over(stats, deliveries)

    return ParsedMatch(
        external_key=external_key,
        title=title,
        played_on=played_on,
        teams=teams,
        players=stats,
    )


def _external_key(info: dict[str, Any], teams: list[str], played_on: str | None) -> str:
    event = info.get("event") if isinstance(info.get("event"), dict) else {}
    parts = [
        str(info.get("season") or ""),
        str(event.get("name") or info.get("competition") or ""),
        str(event.get("match_number") or event.get("stage") or ""),
        played_on or "",
        " vs ".join(sorted(teams)),
    ]
    joined = "|".join(parts).strip("|")
    seed = joined if joined.replace("|", "") else " vs ".join(teams)
    digest = hashlib.sha1(seed.encode()).hexdigest()[:16]
    return f"cs:{digest}"


def _apply_over(stats: dict[str, PlayerStats], deliveries: list[Any]) -> None:
    """Accumulate one over: deliveries + maiden check for the over's bowler."""
    bowler_name: str | None = None
    bowler_runs = 0
    legal_balls = 0

    for delivery in deliveries:
        if not isinstance(delivery, dict):
            continue
        batter = str(delivery.get("batter") or "")
        bowler = str(delivery.get("bowler") or "")
        runs = delivery.get("runs") if isinstance(delivery.get("runs"), dict) else {}
        extras = delivery.get("extras") if isinstance(delivery.get("extras"), dict) else {}
        batter_runs = int(runs.get("batter") or 0)
        is_wide = "wides" in extras
        is_noball = "noballs" in extras
        non_boundary = bool(runs.get("non_boundary"))
        wides = int(extras.get("wides") or 0)
        noballs = int(extras.get("noballs") or 0)

        if bowler:
            bowler_name = bowler
            bowl = stats.setdefault(bowler, PlayerStats())
            # Legal balls only (not wide / no-ball).
            if not is_wide and not is_noball:
                bowl.balls_bowled += 1
                legal_balls += 1
            conceded = batter_runs + wides + noballs
            bowl.runs_conceded += conceded
            bowler_runs += conceded

        if batter:
            bat = stats.setdefault(batter, PlayerStats())
            bat.runs += batter_runs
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
                player_out = wicket.get("player_out")
                if player_out:
                    stats.setdefault(str(player_out), PlayerStats()).dismissed = True
                if bowler and kind in _BOWLER_KINDS:
                    stats.setdefault(bowler, PlayerStats()).wickets += 1
                    if kind in _BOWLED_LBW:
                        stats.setdefault(bowler, PlayerStats()).bowled_lbw += 1
                _apply_fielding(stats, kind, wicket.get("fielders") or [])

    if bowler_name and legal_balls >= 6 and bowler_runs == 0:
        stats.setdefault(bowler_name, PlayerStats()).maidens += 1


def _apply_fielding(stats: dict[str, PlayerStats], kind: str, fielders: Any) -> None:
    if not isinstance(fielders, list) or not fielders:
        return
    first = fielders[0]
    name = first.get("name") if isinstance(first, dict) else first
    if not name:
        return
    fielder = stats.setdefault(str(name), PlayerStats())
    if kind in {"caught", "caught and bowled"}:
        fielder.catches += 1
    elif kind == "stumped":
        fielder.stumpings += 1
    elif kind == "run out":
        if len(fielders) == 1:
            fielder.run_outs_direct += 1
        else:
            fielder.run_outs_assist += 1
            second = fielders[1]
            other = second.get("name") if isinstance(second, dict) else second
            if other:
                stats.setdefault(str(other), PlayerStats()).run_outs_assist += 1
