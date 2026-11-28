"""Fantasy points from match stats.

Rules are a plain dict so a league can swap them later without a schema change.
Numbers match common private-league fantasy tables (not IPL official).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True, slots=True)
class ScoringRules:
    run: int = 1
    four_bonus: int = 1
    six_bonus: int = 2
    thirty_bonus: int = 4
    fifty_bonus: int = 8
    hundred_bonus: int = 16
    wicket: int = 25
    three_wicket_bonus: int = 8
    five_wicket_bonus: int = 16
    catch: int = 8
    stumping: int = 12
    run_out: int = 6


DEFAULT_RULES = ScoringRules()


@dataclass(slots=True)
class PlayerStats:
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    wickets: int = 0
    catches: int = 0
    stumpings: int = 0
    run_outs: int = 0


def score_player(stats: PlayerStats, rules: ScoringRules = DEFAULT_RULES) -> int:
    points = (
        stats.runs * rules.run
        + stats.fours * rules.four_bonus
        + stats.sixes * rules.six_bonus
        + stats.wickets * rules.wicket
        + stats.catches * rules.catch
        + stats.stumpings * rules.stumping
        + stats.run_outs * rules.run_out
    )
    if stats.runs >= 100:
        points += rules.hundred_bonus
    elif stats.runs >= 50:
        points += rules.fifty_bonus
    elif stats.runs >= 30:
        points += rules.thirty_bonus

    if stats.wickets >= 5:
        points += rules.five_wicket_bonus
    elif stats.wickets >= 3:
        points += rules.three_wicket_bonus

    return points


def rules_as_dict(rules: ScoringRules = DEFAULT_RULES) -> dict[str, int]:
    return asdict(rules)
