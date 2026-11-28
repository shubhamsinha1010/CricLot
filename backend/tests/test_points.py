from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import *  # noqa: F401,F403
from app.realtime.runtime import runtime_registry
from app.services.cricsheet import parse_cricsheet_json
from app.services.name_match import build_candidates, match_name
from app.services.scoring_rules import PlayerStats, score_player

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


def test_score_player_milestones():
    assert score_player(PlayerStats(runs=29, fours=2, sixes=1)) == 29 + 2 + 2
    assert score_player(PlayerStats(runs=50)) == 50 + 8
    assert score_player(PlayerStats(wickets=3)) == 25 * 3 + 8
    assert score_player(PlayerStats(catches=1, stumpings=1)) == 8 + 12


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
    assert "Reds" in parsed.title
    kohli = parsed.players["V Kohli"]
    assert kohli.runs == 11
    assert kohli.fours == 1
    assert kohli.sixes == 1
    assert kohli.catches == 1
    bumrah = parsed.players["JJ Bumrah"]
    assert bumrah.wickets == 1
    starc = parsed.players["MA Starc"]
    assert starc.wickets == 1
    assert starc.runs == 2


async def _sell_two_players(client: AsyncClient, monkeypatch: pytest.MonkeyPatch) -> dict:
    from app.core.config import get_settings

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
        # Zero-length reveal: this GET opens the next lot.
        await client.get(f"/api/v1/auctions/{auction_id}")

    return {
        "tournament": t,
        "host": host,
        "team_a": team_a,
        "team_b": team_b,
        "auction_id": auction_id,
    }


@pytest.mark.asyncio
async def test_import_match_and_standings(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    seed = await _sell_two_players(client, monkeypatch)
    auction_id = seed["auction_id"]

    empty = (await client.get(f"/api/v1/auctions/{auction_id}/points")).json()
    assert empty["matches"] == []
    assert empty["teams"][0]["points"] == 0

    response = await client.post(
        f"/api/v1/auctions/{auction_id}/points/import",
        headers=seed["host"],
        files={"file": ("match.json", SAMPLE.read_bytes(), "application/json")},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["matched"] >= 2
    assert body["points_awarded"] > 0

    # Kohli: 11 runs + 1 four + 1 six + 1 catch = 11+1+2+8 = 22
    # Bumrah: 1 wicket = 25
    standings = (await client.get(f"/api/v1/auctions/{auction_id}/points")).json()
    assert len(standings["matches"]) == 1
    by_code = {t["short_code"]: t for t in standings["teams"]}
    # One team owns Kohli, the other Bumrah — total points across teams = 22+25
    total = sum(t["points"] for t in standings["teams"])
    assert total == 22 + 25
    assert by_code["ALP"]["points"] + by_code["BET"]["points"] == total

    # Re-import replaces, does not double
    again = await client.post(
        f"/api/v1/auctions/{auction_id}/points/import",
        headers=seed["host"],
        files={"file": ("match.json", SAMPLE.read_bytes(), "application/json")},
    )
    assert again.status_code == 200, again.text
    standings2 = (await client.get(f"/api/v1/auctions/{auction_id}/points")).json()
    assert len(standings2["matches"]) == 1
    assert sum(t["points"] for t in standings2["teams"]) == total


@pytest.mark.asyncio
async def test_import_rejects_non_host(client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    seed = await _sell_two_players(client, monkeypatch)
    response = await client.post(
        f"/api/v1/auctions/{seed['auction_id']}/points/import",
        files={"file": ("match.json", SAMPLE.read_bytes(), "application/json")},
    )
    assert response.status_code in (401, 403)
