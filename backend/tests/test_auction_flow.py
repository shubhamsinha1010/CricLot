import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import *  # noqa: F401,F403


@pytest_asyncio.fixture
async def client():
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
    second = settled["current_lot"]["player"]["name"]
    assert second in {"Virat", "Bumrah"}
    assert second != first_player
    blue = next(t for t in settled["teams"] if t["id"] == seed["team_b"]["id"])
    assert blue["budget_remaining"] == 1000 - 120
    assert blue["squad_count"] == 1
