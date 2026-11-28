from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import *  # noqa: F401,F403
from app.realtime.runtime import runtime_registry
from app.services.cricsheet import parse_cricsheet_json
from app.services.name_match import build_candidates, match_name
from app.services.scoring_rules import (
    CAPTAIN_MULTIPLIER,
    VICE_CAPTAIN_MULTIPLIER,
    PlayerStats,
    apply_role_multiplier,
    score_player,
)

SAMPLE = Path(__file__).parent / "fixtures" / "cricsheet_sample.json"


@pytest_asyncio.fixture
async def client():
    await runtime_registry.clear()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
    await runtime_registry.clear()
    await engine.dispose()


def test_score_player_milestones_and_duck():
    # 50 + fifty bonus + XI
    assert score_player(PlayerStats(runs=50, balls=40, in_playing_xi=True)) == 50 + 8 + 2
    # Duck while dismissed
    assert score_player(PlayerStats(runs=0, balls=3, dismissed=True, in_playing_xi=True)) == 2 - 2
    # 3 wickets + haul
    assert score_player(PlayerStats(wickets=3, in_playing_xi=True)) == 25 * 3 + 4 + 2
    # Man of the match
    assert score_player(PlayerStats(man_of_the_match=True, in_playing_xi=True)) == 40 + 2


def test_captain_multipliers():
    assert apply_role_multiplier(10, player_id=1, captain_player_id=1, vice_captain_player_id=2) == 10 * CAPTAIN_MULTIPLIER
    assert apply_role_multiplier(10, player_id=2, captain_player_id=1, vice_captain_player_id=2) == 10 * VICE_CAPTAIN_MULTIPLIER
    assert apply_role_multiplier(10, player_id=3, captain_player_id=1, vice_captain_player_id=2) == 10


def test_default_leadership_by_sold_price():
    from app.models import Player, Team
    from app.services.leadership import ensure_team_leadership, pick_default_leadership

    cheap = Player(id=1, name="Cheap", sold_price=50, tournament_id=1, base_price=1)
    star = Player(id=2, name="Star", sold_price=200, tournament_id=1, base_price=1)
    mid = Player(id=3, name="Mid", sold_price=100, tournament_id=1, base_price=1)
    assert pick_default_leadership([cheap, star, mid]) == (2, 3)

    team = Team(
        id=1,
        tournament_id=1,
        name="T",
        short_code="T",
        budget_total=200,
        budget_remaining=200,
    )
    team.players = [cheap, star, mid]
    assert ensure_team_leadership(team) is True
    assert team.captain_player_id == 2
    assert team.vice_captain_player_id == 3
    assert ensure_team_leadership(team) is False  # already set


def test_name_match_initials_to_full():
    candidates = build_candidates(
        [(1, "Virat Kohli"), (2, "Jasprit Bumrah"), (3, "Steve Smith")]
    )
    assert match_name("V Kohli", candidates).player_id == 1
    assert match_name("JJ Bumrah", candidates).player_id == 2
    assert match_name("S Smith", candidates).player_id == 3
    assert match_name("Unknown Star", candidates) is None


def test_parse_cricsheet_aggregates():
    parsed = parse_cricsheet_json(SAMPLE.read_text())
    assert parsed.played_on == "2026-01-15"
    kohli = parsed.players["V Kohli"]
    assert kohli.runs == 11
    assert kohli.fours == 1
    assert kohli.sixes == 1
    assert kohli.catches == 1
    assert kohli.in_playing_xi
    assert kohli.man_of_the_match
    assert score_player(kohli) >= 40  # includes MOTM bonus
    bumrah = parsed.players["JJ Bumrah"]
    assert bumrah.wickets == 1
    assert bumrah.dismissed
    starc = parsed.players["MA Starc"]
    assert starc.wickets == 1
    assert starc.bowled_lbw == 1  # Bumrah bowled


async def _sell_two_players(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> dict:
    monkeypatch.setattr(get_settings(), "lot_reveal_seconds", 0)

    t = (
        await client.post(
            "/api/v1/tournaments",
            json={
                "name": "Points Cup",
                "hold_seconds": 30,
                "bid_increment": 10,
                "default_budget": 500,
                "default_base_price": 50,
                "max_squad_size": 3,
            },
        )
    ).json()
    host = {"X-Host-Key": t["host_key"]}
    team_a = (
        await client.post(
            f"/api/v1/tournaments/{t['id']}/teams",
            json={"name": "Alpha", "short_code": "ALP"},
            headers=host,
        )
    ).json()
    team_b = (
        await client.post(
            f"/api/v1/tournaments/{t['id']}/teams",
            json={"name": "Beta", "short_code": "BET"},
            headers=host,
        )
    ).json()
    await client.post(
        f"/api/v1/tournaments/{t['id']}/players",
        json={
            "players": [
                {"name": "Virat Kohli", "role": "bat", "base_price": 50, "sort_order": 1},
                {"name": "Jasprit Bumrah", "role": "bowl", "base_price": 50, "sort_order": 2},
            ]
        },
        headers=host,
    )
    auction = (
        await client.post(f"/api/v1/tournaments/{t['id']}/auction", headers=host)
    ).json()
    auction_id = auction["id"]
    await client.post(f"/api/v1/auctions/{auction_id}/start", headers=host)

    buyers = [team_a, team_b]
    for buyer in buyers:
        state = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
        assert state["current_lot"]["status"] == "open", state
        await client.post(
            f"/api/v1/auctions/{auction_id}/bids",
            json={},
            headers={"X-Team-Key": buyer["access_key"]},
        )
        await client.post(f"/api/v1/auctions/{auction_id}/settle", headers=host)
        await client.get(f"/api/v1/auctions/{auction_id}")

    return {
        "tournament": t,
        "host": host,
        "team_a": team_a,
        "team_b": team_b,
        "auction_id": auction_id,
    }


def _player_id_by_name(standings: dict, name: str) -> int:
    for team in standings["teams"]:
        for player in team["players"]:
            if player["name"] == name:
                return player["player_id"]
    raise AssertionError(f"player {name} not found")


@pytest.mark.asyncio
async def test_import_match_and_captain_multipliers(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    seed = await _sell_two_players(client, monkeypatch)
    auction_id = seed["auction_id"]

    response = await client.post(
        f"/api/v1/auctions/{auction_id}/points/import",
        headers=seed["host"],
        files={"file": ("match.json", SAMPLE.read_bytes(), "application/json")},
    )
    assert response.status_code == 200, response.text

    standings = (await client.get(f"/api/v1/auctions/{auction_id}/points")).json()
    assert standings["rules"]["captain_multiplier"] == 3
    assert standings["rules"]["vice_captain_multiplier"] == 2
    # Defaults applied automatically (highest buy → C) even before owners pick.
    for team in standings["teams"]:
        if len(team["players"]) >= 2:
            assert team["captain_player_id"] is not None
            assert team["vice_captain_player_id"] is not None
        elif len(team["players"]) == 1:
            assert team["captain_player_id"] is not None
    base_total = sum(t["points"] for t in standings["teams"])
    assert base_total > 0

    # Each team owns one player here — defaults make that player captain (×3).
    # (Two-player C+VC defaults are covered in test_default_leadership_by_sold_price.)
    kohli_id = _player_id_by_name(standings, "Virat Kohli")
    bumrah_id = _player_id_by_name(standings, "Jasprit Bumrah")
    kohli_row = next(
        p for t in standings["teams"] for p in t["players"] if p["player_id"] == kohli_id
    )
    bumrah_row = next(
        p for t in standings["teams"] for p in t["players"] if p["player_id"] == bumrah_id
    )
    assert kohli_row["leadership"] == "C"
    assert bumrah_row["leadership"] == "C"
    assert kohli_row["points"] == kohli_row["base_points"] * 3
    assert bumrah_row["points"] == bumrah_row["base_points"] * 3
    assert base_total == kohli_row["points"] + bumrah_row["points"]

    kohli_team = next(
        t for t in standings["teams"] if any(p["player_id"] == kohli_id for p in t["players"])
    )
    owner = seed["team_a"] if kohli_team["short_code"] == "ALP" else seed["team_b"]
    led = await client.put(
        f"/api/v1/auctions/{auction_id}/points/leadership",
        headers={"X-Team-Key": owner["access_key"]},
        json={"captain_player_id": kohli_id, "vice_captain_player_id": None},
    )
    assert led.status_code == 200, led.text
    assert led.json()["captain_player_id"] == kohli_id


@pytest.mark.asyncio
async def test_leadership_rejects_unowned_player(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
):
    seed = await _sell_two_players(client, monkeypatch)
    auction_id = seed["auction_id"]
    standings = (await client.get(f"/api/v1/auctions/{auction_id}/points")).json()
    # Alpha tries to set a player from Beta's squad as captain.
    beta_player = next(
        p for t in standings["teams"] if t["short_code"] == "BET" for p in t["players"]
    )
    bad = await client.put(
        f"/api/v1/auctions/{auction_id}/points/leadership",
        headers={"X-Team-Key": seed["team_a"]["access_key"]},
        json={"captain_player_id": beta_player["player_id"], "vice_captain_player_id": None},
    )
    assert bad.status_code == 422


@pytest.mark.asyncio
async def test_import_rejects_non_host(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    seed = await _sell_two_players(client, monkeypatch)
    response = await client.post(
        f"/api/v1/auctions/{seed['auction_id']}/points/import",
        files={"file": ("match.json", SAMPLE.read_bytes(), "application/json")},
    )
    assert response.status_code in (401, 403)
