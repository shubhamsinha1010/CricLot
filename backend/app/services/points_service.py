from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import NotFoundError, ValidationAppError
from app.models import Player
from app.models.points import MatchImport, PlayerMatchPoints
from app.repositories import AuctionRepository, TournamentRepository
from app.services.cricsheet import parse_cricsheet_json
from app.services.name_match import build_candidates, match_name
from app.services.scoring_rules import (
    DEFAULT_RULES,
    PlayerStats,
    rules_as_dict,
    score_player,
)


class PointsService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._auctions = AuctionRepository(session)
        self._tournaments = TournamentRepository(session)

    async def _tournament_id(self, auction_id: int) -> int:
        tournament_id = await self._auctions.get_tournament_id(auction_id)
        if tournament_id is None:
            raise NotFoundError("Auction not found")
        return tournament_id

    async def import_cricsheet(
        self, auction_id: int, raw: str | bytes
    ) -> dict:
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

        candidates = build_candidates([(p.id, p.name) for p in owned])
        by_id = {p.id: p for p in owned}

        matched_rows: list[tuple[Player, str, PlayerStats, int]] = []
        unmatched: list[str] = []
        for source_name, stats in parsed.players.items():
            # Skip players with zero contribution (declared XI who never batted/bowled/fielded).
            if (
                stats.runs == 0
                and stats.balls == 0
                and stats.wickets == 0
                and stats.catches == 0
                and stats.stumpings == 0
                and stats.run_outs == 0
            ):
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
                    run_outs=stats.run_outs,
                    points=points,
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

    async def get_standings(self, auction_id: int) -> dict:
        tournament_id = await self._tournament_id(auction_id)
        tournament = await self._tournaments.get_with_relations(tournament_id)
        if tournament is None:
            raise NotFoundError("Tournament not found")

        matches = (
            await self._session.scalars(
                select(MatchImport)
                .where(MatchImport.tournament_id == tournament_id)
                .options(selectinload(MatchImport.player_points))
                .order_by(MatchImport.id)
            )
        ).all()

        team_points: dict[int, int] = {t.id: 0 for t in tournament.teams}
        player_points: dict[int, int] = {}
        match_summaries: list[dict] = []

        for match in matches:
            match_summaries.append(
                {
                    "id": match.id,
                    "title": match.title,
                    "played_on": match.played_on,
                    "source": match.source,
                    "player_count": len(match.player_points),
                    "points": sum(row.points for row in match.player_points),
                }
            )
            for row in match.player_points:
                team_points[row.team_id] = team_points.get(row.team_id, 0) + row.points
                player_points[row.player_id] = (
                    player_points.get(row.player_id, 0) + row.points
                )

        teams_out = []
        for team in tournament.teams:
            roster = []
            for player in team.players:
                roster.append(
                    {
                        "player_id": player.id,
                        "name": player.name,
                        "role": player.role,
                        "points": player_points.get(player.id, 0),
                    }
                )
            roster.sort(key=lambda r: (-r["points"], r["name"]))
            teams_out.append(
                {
                    "team_id": team.id,
                    "name": team.name,
                    "short_code": team.short_code,
                    "points": team_points.get(team.id, 0),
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
