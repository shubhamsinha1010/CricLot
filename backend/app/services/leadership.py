"""Default captain / vice-captain when a team has not picked them.

Rule: highest sold price first, then name. First → captain (×3),
second → vice-captain (×2). So match points always have leaders.
"""

from __future__ import annotations

from app.models import Player, Team


def rank_squad(players: list[Player]) -> list[Player]:
    return sorted(
        players,
        key=lambda p: (-(p.sold_price or 0), (p.name or "").lower(), p.id),
    )


def pick_default_leadership(
    players: list[Player],
) -> tuple[int | None, int | None]:
    ranked = rank_squad(players)
    if not ranked:
        return None, None
    captain_id = ranked[0].id
    vc_id = ranked[1].id if len(ranked) >= 2 else None
    return captain_id, vc_id


def _next_after(ranked: list[Player], *, exclude: set[int]) -> int | None:
    for player in ranked:
        if player.id not in exclude:
            return player.id
    return None


def ensure_team_leadership(team: Team) -> bool:
    """Fill or repair C/VC. Returns True if the team row changed."""
    owned = list(team.players or [])
    owned_ids = {p.id for p in owned}
    ranked = rank_squad(owned)

    captain_id = team.captain_player_id
    vc_id = team.vice_captain_player_id

    if captain_id is not None and captain_id not in owned_ids:
        captain_id = None
    if vc_id is not None and vc_id not in owned_ids:
        vc_id = None
    if captain_id is not None and vc_id == captain_id:
        vc_id = None

    if not owned:
        captain_id, vc_id = None, None
    else:
        if captain_id is None:
            captain_id = _next_after(ranked, exclude={vc_id} if vc_id else set())
        if len(owned) >= 2 and vc_id is None:
            vc_id = _next_after(ranked, exclude={captain_id} if captain_id else set())
        if len(owned) < 2:
            vc_id = None

    changed = (
        team.captain_player_id != captain_id
        or team.vice_captain_player_id != vc_id
    )
    if changed:
        team.captain_player_id = captain_id
        team.vice_captain_player_id = vc_id
    return changed
