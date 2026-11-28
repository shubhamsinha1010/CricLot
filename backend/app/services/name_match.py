"""Map Cricsheet player names onto our catalog names.

Cricsheet uses initials ("V Kohli"); our catalog often has full names
("Virat Kohli"). Match order: exact → unique last name → unique initial+last.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_SPACE = re.compile(r"\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9\s]")


def normalize_name(name: str) -> str:
    cleaned = _NON_ALNUM.sub(" ", name.lower())
    return _SPACE.sub(" ", cleaned).strip()


@dataclass(frozen=True, slots=True)
class NameCandidate:
    player_id: int
    name: str
    normalized: str
    last: str
    initial: str  # first letter of first token, or ""


def build_candidates(
    players: list[tuple[int, str]],
) -> list[NameCandidate]:
    out: list[NameCandidate] = []
    for player_id, name in players:
        norm = normalize_name(name)
        parts = norm.split()
        last = parts[-1] if parts else ""
        initial = parts[0][0] if parts and parts[0] else ""
        out.append(
            NameCandidate(
                player_id=player_id,
                name=name,
                normalized=norm,
                last=last,
                initial=initial,
            )
        )
    return out


def match_name(
    source_name: str, candidates: list[NameCandidate]
) -> NameCandidate | None:
    needle = normalize_name(source_name)
    if not needle:
        return None

    exact = [c for c in candidates if c.normalized == needle]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        return None  # ambiguous

    parts = needle.split()
    last = parts[-1]
    initial = parts[0][0] if parts and parts[0] else ""

    by_last = [c for c in candidates if c.last == last]
    if len(by_last) == 1:
        return by_last[0]

    if initial:
        by_initial = [c for c in by_last if c.initial == initial]
        if len(by_initial) == 1:
            return by_initial[0]
        # Also allow "V Kohli" → "Virat Kohli" when last matches and initial matches
        # any first-token start among candidates with that last name.
        by_first_start = [
            c
            for c in by_last
            if c.normalized.split() and c.normalized.split()[0].startswith(initial)
        ]
        if len(by_first_start) == 1:
            return by_first_start[0]

    return None
