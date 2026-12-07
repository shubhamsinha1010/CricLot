from fastapi import APIRouter

from app.api.deps import DbSession
from app.core.exceptions import NotFoundError
from app.core.rate_limit import LimitGlobalApi
from app.models import Player
from app.schemas import PlayerCareerStats
from app.services.player_stats import get_career_stats

router = APIRouter(prefix="/players", tags=["players"])


@router.get("/{player_id}/stats", response_model=PlayerCareerStats | None)
async def get_player_stats(
    player_id: int, db: DbSession, _: LimitGlobalApi
) -> PlayerCareerStats | None:
    """Public like the auction board itself; null when no stats are available."""
    player = await db.get(Player, player_id)
    if player is None:
        raise NotFoundError("Player not found")
    return await get_career_stats(player.name)
