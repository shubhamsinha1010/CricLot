from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import ForbiddenError, NotFoundError, ValidationAppError
from app.models import Player, Team, User
from app.models.points import MatchImport, PlayerMatchPoints
from app.repositories import AuctionRepository, TeamRepository, TournamentRepository
from app.services.cricsheet import parse_cricsheet_json
from app.services.leadership import ensure_team_leadership
from app.services.name_match import build_candidates, match_name
from app.services.scoring_rules import (
    DEFAULT_RULES,
    PlayerStats,
    apply_role_multiplier,
    rules_as_dict,
    score_player,
)


def _has_stats(stats: PlayerStats) -> bool:
    return bool(
        stats.in_playing_xi
        or stats.man_of_the_match
        or stats.runs
        or stats.balls
        or stats.wickets
        or stats.catches
        or stats.stumpings
        or stats.run_outs_direct
        or stats.run_outs_assist
        or stats.balls_bowled
        or stats.maidens
        or stats.dismissed
    )


class PointsService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._auctions = AuctionRepository(session)
        self._tournaments = TournamentRepository(session)
        self._teams = TeamRepository(session)

    async def _tournament_id(self, auction_id: int) -> int:
        tournament_id = await self._auctions.get_tournament_id(auction_id)
        if tournament_id is None:
            raise NotFoundError("Auction not found")
        return tournament_id

    async def import_cricsheet(self, auction_id: int, raw: str | bytes) -> dict:
        tournament_id = await self._tournament_id(auction_id)
        tournament = await self._tournaments.get_with_relations(tournament_id)
        if tournament is None:
            raise NotFoundError("Tournament not found")

        parsed = parse_cricsheet_json(raw)
        owned = [p for p in tournament.players if p.owned_by_team_id is not None]
        if not owned:
            raise ValidationAppError(
                "No sold players yet — finish the auction before importing points"
            )

        # Auto-fill C/VC so multipliers apply even if owners never picked.
        changed = False
        for team in tournament.teams:
            if ensure_team_leadership(team):
                changed = True
        if changed:
            await self._session.flush()

        candidates = build_candidates([(p.id, p.name) for p in owned])
        by_id = {p.id: p for p in owned}

        matched_rows: list[tuple[Player, str, PlayerStats, int]] = []
        unmatched: list[str] = []
        for source_name, stats in parsed.players.items():
            if not _has_stats(stats):
                continue
            hit = match_name(source_name, candidates)
            if hit is None:
                unmatched.append(source_name)
                continue
            player = by_id[hit.player_id]
            points = score_player(stats)
            matched_rows.append((player, source_name, stats, points))

        existing = await self._session.scalar(
            select(MatchImport).where(
                MatchImport.tournament_id == tournament_id,
                MatchImport.external_key == parsed.external_key,
            )
        )
        if existing is not None:
            await self._session.execute(
                delete(PlayerMatchPoints).where(
                    PlayerMatchPoints.match_import_id == existing.id
                )
            )
            existing.title = parsed.title
            existing.played_on = parsed.played_on
            match_row = existing
        else:
            match_row = MatchImport(
                tournament_id=tournament_id,
                external_key=parsed.external_key,
                title=parsed.title,
                played_on=parsed.played_on,
                source="cricsheet",
            )
            self._session.add(match_row)
            await self._session.flush()

        for player, source_name, stats, points in matched_rows:
            assert player.owned_by_team_id is not None
            self._session.add(
                PlayerMatchPoints(
                    match_import_id=match_row.id,
                    player_id=player.id,
                    team_id=player.owned_by_team_id,
                    source_name=source_name,
                    runs=stats.runs,
                    balls=stats.balls,
                    fours=stats.fours,
                    sixes=stats.sixes,
                    wickets=stats.wickets,
                    catches=stats.catches,
                    stumpings=stats.stumpings,
                    run_outs=stats.run_outs_direct + stats.run_outs_assist,
                    points=points,  # base points; C/VC applied when reading standings
                )
            )
        await self._session.commit()

        return {
            "match_id": match_row.id,
            "title": match_row.title,
            "played_on": match_row.played_on,
            "matched": len(matched_rows),
            "unmatched": sorted(unmatched),
            "points_awarded": sum(p for *_, p in matched_rows),
        }

    async def set_leadership(
        self,
        auction_id: int,
        *,
        team: Team,
        captain_player_id: int | None,
        vice_captain_player_id: int | None,
    ) -> dict:
        tournament_id = await self._tournament_id(auction_id)
        if team.tournament_id != tournament_id:
            raise ForbiddenError("Team is not in this auction")

        owned_ids = {p.id for p in team.players}
        if captain_player_id is not None and captain_player_id not in owned_ids:
            raise ValidationAppError("Captain must be a player you own")
        if (
            vice_captain_player_id is not None
            and vice_captain_player_id not in owned_ids
        ):
            raise ValidationAppError("Vice-captain must be a player you own")
        if (
            captain_player_id is not None
            and vice_captain_player_id is not None
            and captain_player_id == vice_captain_player_id
        ):
            raise ValidationAppError("Captain and vice-captain must be different players")

        team.captain_player_id = captain_player_id
        team.vice_captain_player_id = vice_captain_player_id
        # Clearing C/VC falls back to price-based defaults when the squad allows.
        ensure_team_leadership(team)
        await self._session.commit()
        return {
            "team_id": team.id,
            "captain_player_id": team.captain_player_id,
            "vice_captain_player_id": team.vice_captain_player_id,
        }

    async def resolve_team_actor(
        self,
        auction_id: int,
        *,
        team_key: str | None,
        user: User | None,
    ) -> Team:
        tournament_id = await self._tournament_id(auction_id)
        if team_key:
            team = await self._teams.get_by_access_key(team_key)
            if team is None or team.tournament_id != tournament_id:
                raise NotFoundError("Team not found for access key")
            return team
        if user is not None:
            team = await self._teams.get_user_team_in_tournament(
                tournament_id=tournament_id, user_id=user.id
            )
            if team is not None:
                return team
        raise ForbiddenError("Team access required to set captain")

    async def get_standings(self, auction_id: int) -> dict:
        tournament_id = await self._tournament_id(auction_id)
        tournament = await self._tournaments.get_with_relations(tournament_id)
        if tournament is None:
            raise NotFoundError("Tournament not found")

        changed = False
        for team in tournament.teams:
            if ensure_team_leadership(team):
                changed = True
        if changed:
            await self._session.commit()

        matches = (
            await self._session.scalars(
                select(MatchImport)
                .where(MatchImport.tournament_id == tournament_id)
                .options(selectinload(MatchImport.player_points))
                .order_by(MatchImport.id)
            )
        ).all()

        teams_by_id = {t.id: t for t in tournament.teams}
        team_points: dict[int, int] = {t.id: 0 for t in tournament.teams}
        player_base: dict[int, int] = {}
        player_fantasy: dict[int, int] = {}
        match_summaries: list[dict] = []

        for match in matches:
            match_total = 0
            for row in match.player_points:
                team = teams_by_id.get(row.team_id)
                fantasy = apply_role_multiplier(
                    row.points,
                    player_id=row.player_id,
                    captain_player_id=getattr(team, "captain_player_id", None)
                    if team
                    else None,
                    vice_captain_player_id=getattr(team, "vice_captain_player_id", None)
                    if team
                    else None,
                )
                match_total += fantasy
                team_points[row.team_id] = team_points.get(row.team_id, 0) + fantasy
                player_base[row.player_id] = player_base.get(row.player_id, 0) + row.points
                player_fantasy[row.player_id] = (
                    player_fantasy.get(row.player_id, 0) + fantasy
                )
            match_summaries.append(
                {
                    "id": match.id,
                    "title": match.title,
                    "played_on": match.played_on,
                    "source": match.source,
                    "player_count": len(match.player_points),
                    "points": match_total,
                }
            )

        teams_out = []
        for team in tournament.teams:
            roster = []
            for player in team.players:
                role = None
                if team.captain_player_id == player.id:
                    role = "C"
                elif team.vice_captain_player_id == player.id:
                    role = "VC"
                roster.append(
                    {
                        "player_id": player.id,
                        "name": player.name,
                        "role": player.role,
                        "base_points": player_base.get(player.id, 0),
                        "points": player_fantasy.get(player.id, 0),
                        "leadership": role,
                    }
                )
            roster.sort(key=lambda r: (-r["points"], r["name"]))
            teams_out.append(
                {
                    "team_id": team.id,
                    "name": team.name,
                    "short_code": team.short_code,
                    "points": team_points.get(team.id, 0),
                    "captain_player_id": team.captain_player_id,
                    "vice_captain_player_id": team.vice_captain_player_id,
                    "players": roster,
                }
            )
        teams_out.sort(key=lambda t: (-t["points"], t["name"]))

        return {
            "tournament_id": tournament_id,
            "tournament_name": tournament.name,
            "rules": rules_as_dict(DEFAULT_RULES),
            "matches": match_summaries,
            "teams": teams_out,
        }
