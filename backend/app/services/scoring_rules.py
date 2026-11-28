"""Fantasy points — CricBattle-aligned T20 table.

CricBattle docs: captain ×3, vice-captain ×2
(https://www.cricbattles.com/howtoplay).

Base numbers follow the usual Indian T20 fantasy sheet (Dream11-style),
which CricBattle-style auction leagues use. Exact CricBattle cells are
behind login; these are the public industry defaults.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass


CAPTAIN_MULTIPLIER = 3
VICE_CAPTAIN_MULTIPLIER = 2


@dataclass(frozen=True, slots=True)
class ScoringRules:
    # Appearance
    playing_xi: int = 2
    man_of_the_match: int = 40
    # Batting
    run: int = 1
    four_bonus: int = 1
    six_bonus: int = 2
    thirty_bonus: int = 4
    fifty_bonus: int = 8
    hundred_bonus: int = 16
    duck: int = -2
    # Bowling
    wicket: int = 25
    bowled_lbw_bonus: int = 8
    three_wicket_bonus: int = 4
    four_wicket_bonus: int = 8
    five_wicket_bonus: int = 16
    maiden: int = 12
    # Fielding
    catch: int = 8
    stumping: int = 12
    run_out_direct: int = 12
    run_out_assist: int = 6
    three_catch_bonus: int = 4
    # Strike rate (min balls)
    sr_min_balls: int = 10
    # Economy (min balls bowled; 12 = 2 overs)
    economy_min_balls: int = 12


DEFAULT_RULES = ScoringRules()


@dataclass(slots=True)
class PlayerStats:
    runs: int = 0
    balls: int = 0
    fours: int = 0
    sixes: int = 0
    wickets: int = 0
    bowled_lbw: int = 0
    maidens: int = 0
    balls_bowled: int = 0
    runs_conceded: int = 0
    catches: int = 0
    stumpings: int = 0
    run_outs_direct: int = 0
    run_outs_assist: int = 0
    dismissed: bool = False
    in_playing_xi: bool = False
    man_of_the_match: bool = False


def score_player(stats: PlayerStats, rules: ScoringRules = DEFAULT_RULES) -> int:
    points = 0
    if stats.in_playing_xi:
        points += rules.playing_xi
    if stats.man_of_the_match:
        points += rules.man_of_the_match

    points += (
        stats.runs * rules.run
        + stats.fours * rules.four_bonus
        + stats.sixes * rules.six_bonus
        + stats.wickets * rules.wicket
        + stats.bowled_lbw * rules.bowled_lbw_bonus
        + stats.maidens * rules.maiden
        + stats.catches * rules.catch
        + stats.stumpings * rules.stumping
        + stats.run_outs_direct * rules.run_out_direct
        + stats.run_outs_assist * rules.run_out_assist
    )

    if stats.runs >= 100:
        points += rules.hundred_bonus
    elif stats.runs >= 50:
        points += rules.fifty_bonus
    elif stats.runs >= 30:
        points += rules.thirty_bonus

    if stats.dismissed and stats.runs == 0:
        points += rules.duck

    if stats.wickets >= 5:
        points += rules.five_wicket_bonus
    elif stats.wickets >= 4:
        points += rules.four_wicket_bonus
    elif stats.wickets >= 3:
        points += rules.three_wicket_bonus

    if stats.catches >= 3:
        points += rules.three_catch_bonus

    points += _strike_rate_points(stats, rules)
    points += _economy_points(stats, rules)
    return points


def apply_role_multiplier(
    base_points: int,
    *,
    player_id: int,
    captain_player_id: int | None,
    vice_captain_player_id: int | None,
) -> int:
    if captain_player_id is not None and player_id == captain_player_id:
        return base_points * CAPTAIN_MULTIPLIER
    if vice_captain_player_id is not None and player_id == vice_captain_player_id:
        return base_points * VICE_CAPTAIN_MULTIPLIER
    return base_points


def _strike_rate_points(stats: PlayerStats, rules: ScoringRules) -> int:
    if stats.balls < rules.sr_min_balls:
        return 0
    sr = (stats.runs * 100) / stats.balls
    if sr > 170:
        return 6
    if sr > 150:
        return 4
    if sr >= 130:
        return 2
    if 60 <= sr <= 70:
        return -2
    if 50 <= sr < 60:
        return -4
    if sr < 50:
        return -6
    return 0


def _economy_points(stats: PlayerStats, rules: ScoringRules) -> int:
    if stats.balls_bowled < rules.economy_min_balls:
        return 0
    overs = stats.balls_bowled / 6
    eco = stats.runs_conceded / overs
    if eco < 5:
        return 6
    if eco < 6:
        return 4
    if eco <= 7:
        return 2
    if 10 <= eco <= 11:
        return -2
    if 11 < eco <= 12:
        return -4
    if eco > 12:
        return -6
    return 0


def rules_as_dict(rules: ScoringRules = DEFAULT_RULES) -> dict[str, int]:
    data = asdict(rules)
    data["captain_multiplier"] = CAPTAIN_MULTIPLIER
    data["vice_captain_multiplier"] = VICE_CAPTAIN_MULTIPLIER
    return data
