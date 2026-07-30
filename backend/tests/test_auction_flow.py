import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import *  # noqa: F401,F403
from app.realtime.runtime import runtime_registry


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


async def _seed_ready_auction(client: AsyncClient) -> dict:
    t = (
        await client.post(
            "/api/v1/tournaments",
            json={
                "name": "IPL Friends",
                "hold_seconds": 30,
                "bid_increment": 20,
                "default_budget": 1000,
                "default_base_price": 100,
                "max_squad_size": 3,
            },
        )
    ).json()
    host = t["host_key"]
    headers = {"X-Host-Key": host}

    team_a = (
        await client.post(
            f"/api/v1/tournaments/{t['id']}/teams",
            json={"name": "Reds", "short_code": "RED"},
            headers=headers,
        )
    ).json()
    team_b = (
        await client.post(
            f"/api/v1/tournaments/{t['id']}/teams",
            json={"name": "Blues", "short_code": "BLU"},
            headers=headers,
        )
    ).json()
    await client.post(
        f"/api/v1/tournaments/{t['id']}/players",
        json={
            "players": [
                {"name": "Virat", "role": "bat", "base_price": 100, "sort_order": 1},
                {"name": "Bumrah", "role": "bowl", "base_price": 100, "sort_order": 2},
            ]
        },
        headers=headers,
    )
    auction = (
        await client.post(f"/api/v1/tournaments/{t['id']}/auction", headers=headers)
    ).json()
    return {
        "tournament": t,
        "host": host,
        "headers": headers,
        "team_a": team_a,
        "team_b": team_b,
        "auction_id": auction["id"],
    }


@pytest.mark.asyncio
async def test_full_bid_and_settle_flow(client: AsyncClient):
    seed = await _seed_ready_auction(client)
    auction_id = seed["auction_id"]
    headers = seed["headers"]

    started = (
        await client.post(f"/api/v1/auctions/{auction_id}/start", headers=headers)
    ).json()
    assert started["status"] == "live"
    assert started["current_lot"]["player"]["name"] in {"Virat", "Bumrah"}
    assert started["current_lot"]["current_price"] == 100
    first_player = started["current_lot"]["player"]["name"]

    bid = (
        await client.post(
            f"/api/v1/auctions/{auction_id}/bids",
            json={},
            headers={"X-Team-Key": seed["team_a"]["access_key"]},
        )
    ).json()
    assert bid["current_lot"]["leading_team_id"] == seed["team_a"]["id"]
    assert bid["current_lot"]["current_price"] == 100

    # Cannot underbid
    bad = await client.post(
        f"/api/v1/auctions/{auction_id}/bids",
        json={"amount": 110},
        headers={"X-Team-Key": seed["team_b"]["access_key"]},
    )
    assert bad.status_code == 400

    raised = (
        await client.post(
            f"/api/v1/auctions/{auction_id}/bids",
            json={"amount": 120},
            headers={"X-Team-Key": seed["team_b"]["access_key"]},
        )
    ).json()
    assert raised["current_lot"]["current_price"] == 120
    assert raised["current_lot"]["leading_team_id"] == seed["team_b"]["id"]

    settled = (
        await client.post(f"/api/v1/auctions/{auction_id}/settle", headers=headers)
    ).json()
    assert settled["sold_count"] == 1
    assert settled["sold_lots"]
    assert settled["sold_lots"][0]["sold_price"] == 120
    assert settled["sold_lots"][0]["team_id"] == seed["team_b"]["id"]
    # Reveal beat keeps the settled lot on screen briefly.
    assert settled["current_lot"]["player"]["name"] == first_player
    assert settled["current_lot"]["status"] == "sold"
    blue = next(t for t in settled["teams"] if t["id"] == seed["team_b"]["id"])
    assert blue["budget_remaining"] == 1000 - 120
    assert blue["squad_count"] == 1


@pytest.mark.asyncio
async def test_purse_reserve_blocks_overbid(client: AsyncClient):
    """Must leave default_base_price for each remaining squad slot after the buy."""
    t = (
        await client.post(
            "/api/v1/tournaments",
            json={
                "name": "Reserve Cup",
                "hold_seconds": 30,
                "bid_increment": 10,
                "default_budget": 200,
                "default_base_price": 50,
                "max_squad_size": 3,
            },
        )
    ).json()
    host = t["host_key"]
    headers = {"X-Host-Key": host}
    team_a = (
        await client.post(
            f"/api/v1/tournaments/{t['id']}/teams",
            json={"name": "Reds", "short_code": "RED", "budget_total": 200},
            headers=headers,
        )
    ).json()
    await client.post(
        f"/api/v1/tournaments/{t['id']}/teams",
        json={"name": "Blues", "short_code": "BLU", "budget_total": 200},
        headers=headers,
    )
    await client.post(
        f"/api/v1/tournaments/{t['id']}/players",
        json={
            "players": [
                {"name": "Star", "role": "bat", "base_price": 50, "sort_order": 1},
                {"name": "Two", "role": "bowl", "base_price": 50, "sort_order": 2},
                {"name": "Three", "role": "ar", "base_price": 50, "sort_order": 3},
            ]
        },
        headers=headers,
    )
    auction_id = (
        await client.post(f"/api/v1/tournaments/{t['id']}/auction", headers=headers)
    ).json()["id"]
    started = (
        await client.post(f"/api/v1/auctions/{auction_id}/start", headers=headers)
    ).json()
    # Empty squad of 3 → after this buy must reserve 2×50 = 100 → max bid 100
    red = next(x for x in started["teams"] if x["id"] == team_a["id"])
    assert red["max_bid"] == 100
    assert started["reserve_per_slot"] == 50

    too_high = await client.post(
        f"/api/v1/auctions/{auction_id}/bids",
        json={"amount": 110},
        headers={"X-Team-Key": team_a["access_key"]},
    )
    assert too_high.status_code == 400
    assert "remaining" in too_high.json()["detail"].lower()

    ok = await client.post(
        f"/api/v1/auctions/{auction_id}/bids",
        json={"amount": 100},
        headers={"X-Team-Key": team_a["access_key"]},
    )
    assert ok.status_code == 200
    assert ok.json()["current_lot"]["current_price"] == 100


@pytest.mark.asyncio
async def test_unsold_results_and_reauction_round(client: AsyncClient, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "lot_reveal_seconds", 0)

    seed = await _seed_ready_auction(client)
    auction_id = seed["auction_id"]
    headers = seed["headers"]

    await client.post(f"/api/v1/auctions/{auction_id}/start", headers=headers)

    # Let both players go unsold (no bids) and advance through zero-length reveals.
    for _ in range(2):
        settled = (
            await client.post(f"/api/v1/auctions/{auction_id}/settle", headers=headers)
        ).json()
        # Catch up reveal → next lot / completed
        state = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
        if state["status"] == "completed":
            break
        assert settled["unsold_count"] >= 1

    done = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    assert done["status"] == "completed"
    assert done["unsold_count"] == 2
    assert len(done["unsold_lots"]) == 2
    assert done["sold_count"] == 0
    assert done["can_reauction_unsold"] is True

    restarted = (
        await client.post(
            f"/api/v1/auctions/{auction_id}/reauction-unsold",
            headers=headers,
        )
    ).json()
    assert restarted["status"] == "live"
    assert restarted["queued_remaining"] == 1
    assert restarted["unsold_count"] == 0
    assert restarted["can_reauction_unsold"] is False
    assert restarted["current_lot"]["status"] == "open"
    assert restarted["current_lot"]["player"]["name"] in {"Virat", "Bumrah"}

    # Guest cannot start unsold round
    forbidden = await client.post(
        f"/api/v1/auctions/{auction_id}/reauction-unsold",
        headers={"X-Team-Key": seed["team_a"]["access_key"]},
    )
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_host_nominate_skip_reorder_queue(client: AsyncClient):
    seed = await _seed_ready_auction(client)
    auction_id = seed["auction_id"]
    headers = seed["headers"]

    pending = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    assert pending["status"] == "pending"
    assert len(pending["queued_lots"]) == 2
    names = {lot["player"]["name"] for lot in pending["queued_lots"]}
    assert names == {"Virat", "Bumrah"}

    # Make the second queued player next
    second = pending["queued_lots"][1]
    first = pending["queued_lots"][0]
    nominated = (
        await client.post(
            f"/api/v1/auctions/{auction_id}/nominate",
            json={"lot_id": second["lot_id"]},
            headers=headers,
        )
    ).json()
    assert nominated["queued_lots"][0]["lot_id"] == second["lot_id"]
    assert nominated["queued_lots"][1]["lot_id"] == first["lot_id"]

    # Reorder back to original id order via explicit list
    reordered = (
        await client.post(
            f"/api/v1/auctions/{auction_id}/reorder-queue",
            json={"lot_ids": [first["lot_id"], second["lot_id"]]},
            headers=headers,
        )
    ).json()
    assert [lot["lot_id"] for lot in reordered["queued_lots"]] == [
        first["lot_id"],
        second["lot_id"],
    ]

    await client.post(f"/api/v1/auctions/{auction_id}/start", headers=headers)
    live = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    assert live["status"] == "live"
    assert live["current_lot"]["status"] == "open"
    assert live["queued_remaining"] == 1
    waiting = live["queued_lots"][0]

    skipped = (
        await client.post(
            f"/api/v1/auctions/{auction_id}/skip-queued",
            json={"lot_id": waiting["lot_id"]},
            headers=headers,
        )
    ).json()
    assert skipped["queued_remaining"] == 0
    assert skipped["unsold_count"] == 1
    assert skipped["unsold_lots"][0]["player"]["name"] == waiting["player"]["name"]
    assert skipped["status"] == "live"
    assert skipped["current_lot"]["status"] == "open"

    # Guest cannot nominate
    forbidden = await client.post(
        f"/api/v1/auctions/{auction_id}/nominate",
        json={"lot_id": live["current_lot"]["id"]},
        headers={"X-Team-Key": seed["team_a"]["access_key"]},
    )
    assert forbidden.status_code == 403

    # Cannot skip/nominate the open lot
    bad = await client.post(
        f"/api/v1/auctions/{auction_id}/skip-queued",
        json={"lot_id": live["current_lot"]["id"]},
        headers=headers,
    )
    assert bad.status_code == 400


@pytest.mark.asyncio
async def test_host_skip_all_queued(client: AsyncClient):
    seed = await _seed_ready_auction(client)
    auction_id = seed["auction_id"]
    headers = seed["headers"]

    pending = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    assert len(pending["queued_lots"]) == 2

    skipped = (
        await client.post(
            f"/api/v1/auctions/{auction_id}/skip-all-queued",
            headers=headers,
        )
    ).json()
    assert skipped["queued_remaining"] == 0
    assert skipped["unsold_count"] == 2
    assert skipped["status"] == "pending"
    assert skipped["current_lot"] is None

    # Empty queue → error
    empty = await client.post(
        f"/api/v1/auctions/{auction_id}/skip-all-queued",
        headers=headers,
    )
    assert empty.status_code == 400

    # Live: skip remaining queue, keep open lot
    seed2 = await _seed_ready_auction(client)
    auction_id = seed2["auction_id"]
    headers = seed2["headers"]
    await client.post(f"/api/v1/auctions/{auction_id}/start", headers=headers)
    live = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    open_id = live["current_lot"]["id"]
    assert live["queued_remaining"] == 1

    skipped_live = (
        await client.post(
            f"/api/v1/auctions/{auction_id}/skip-all-queued",
            headers=headers,
        )
    ).json()
    assert skipped_live["queued_remaining"] == 0
    assert skipped_live["current_lot"]["id"] == open_id
    assert skipped_live["current_lot"]["status"] == "open"
    assert skipped_live["status"] == "live"


@pytest.mark.asyncio
async def test_auction_ends_when_all_squads_full(client: AsyncClient, monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "lot_reveal_seconds", 0)

    t = (
        await client.post(
            "/api/v1/tournaments",
            json={
                "name": "Full Squads Cup",
                "hold_seconds": 30,
                "bid_increment": 10,
                "default_budget": 500,
                "default_base_price": 50,
                "max_squad_size": 1,
            },
        )
    ).json()
    host = t["host_key"]
    headers = {"X-Host-Key": host}
    team_a = (
        await client.post(
            f"/api/v1/tournaments/{t['id']}/teams",
            json={"name": "Reds", "short_code": "RED"},
            headers=headers,
        )
    ).json()
    team_b = (
        await client.post(
            f"/api/v1/tournaments/{t['id']}/teams",
            json={"name": "Blues", "short_code": "BLU"},
            headers=headers,
        )
    ).json()
    await client.post(
        f"/api/v1/tournaments/{t['id']}/players",
        json={
            "players": [
                {"name": "One", "role": "bat", "base_price": 50, "sort_order": 1},
                {"name": "Two", "role": "bowl", "base_price": 50, "sort_order": 2},
                {"name": "Three", "role": "ar", "base_price": 50, "sort_order": 3},
            ]
        },
        headers=headers,
    )
    auction_id = (
        await client.post(f"/api/v1/tournaments/{t['id']}/auction", headers=headers)
    ).json()["id"]
    await client.post(f"/api/v1/auctions/{auction_id}/start", headers=headers)

    # Each team buys one player (max squad 1); third player should never open.
    for team in (team_a, team_b):
        state = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
        assert state["status"] == "live"
        assert state["current_lot"]["status"] == "open"
        bid = await client.post(
            f"/api/v1/auctions/{auction_id}/bids",
            json={},
            headers={"X-Team-Key": team["access_key"]},
        )
        assert bid.status_code == 200, bid.text
        settle = await client.post(
            f"/api/v1/auctions/{auction_id}/settle", headers=headers
        )
        assert settle.status_code == 200, settle.text
        # Advance past zero-length reveal
        await client.get(f"/api/v1/auctions/{auction_id}")

    done = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    assert done["status"] == "completed"
    assert done["sold_count"] == 2
    assert done["queued_remaining"] == 0
    assert done["unsold_count"] == 1
    assert len(done["unsold_lots"]) == 1
    sold_names = {lot["player"]["name"] for lot in done["sold_lots"]}
    unsold_name = done["unsold_lots"][0]["player"]["name"]
    assert unsold_name in {"One", "Two", "Three"}
    assert unsold_name not in sold_names
    assert sold_names | {unsold_name} == {"One", "Two", "Three"}
    # No open slots → no unsold re-auction
    assert done["can_reauction_unsold"] is False
    for team in done["teams"]:
        assert team["squad_count"] == 1
        assert team["slots_remaining"] == 0
