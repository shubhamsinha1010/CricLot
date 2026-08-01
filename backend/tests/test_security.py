"""Security: secrets must not leak on public GETs; rate limiter basics."""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rate_limit import allow
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import *  # noqa: F401,F403


@pytest_asyncio.fixture
async def client():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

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


@pytest.mark.asyncio
async def test_tournament_get_hides_secrets_without_host_key(client: AsyncClient):
    created = (
        await client.post("/api/v1/tournaments", json={"name": "Secret Cup"})
    ).json()
    tid = created["id"]
    host = created["host_key"]
    assert host

    await client.post(
        f"/api/v1/tournaments/{tid}/teams",
        headers={"X-Host-Key": host},
        json={"name": "Alpha", "short_code": "ALP"},
    )

    public = await client.get(f"/api/v1/tournaments/{tid}")
    assert public.status_code == 200
    body = public.json()
    assert body["host_key"] is None
    assert body["teams"]
    assert all(t.get("access_key") is None for t in body["teams"])

    as_host = await client.get(
        f"/api/v1/tournaments/{tid}",
        headers={"X-Host-Key": host},
    )
    assert as_host.status_code == 200
    host_body = as_host.json()
    assert host_body["host_key"] == host
    assert host_body["teams"][0]["access_key"]


@pytest.mark.asyncio
async def test_room_guest_does_not_see_host_key(client: AsyncClient):
    host_signup = await client.post(
        "/api/v1/auth/signup",
        json={"username": "sechost", "password": "pass1234"},
    )
    guest_signup = await client.post(
        "/api/v1/auth/signup",
        json={"username": "secguest", "password": "pass1234"},
    )
    host_token = host_signup.json()["access_token"]
    guest_token = guest_signup.json()["access_token"]

    created = await client.post(
        "/api/v1/rooms",
        headers={"Authorization": f"Bearer {host_token}"},
        json={"catalog_competition_id": 2026002, "name": "Sec Room"},
    )
    assert created.status_code == 201, created.text
    code = created.json()["room_code"]
    assert created.json()["tournament"]["host_key"]

    joined = await client.post(
        "/api/v1/rooms/join",
        headers={"Authorization": f"Bearer {guest_token}"},
        json={"room_code": code, "team_name": "Visitors"},
    )
    assert joined.status_code == 200, joined.text
    assert joined.json()["tournament"]["host_key"] is None
    assert joined.json()["my_team"]["access_key"]


def test_sliding_window_rate_limit_blocks():
    key = "unit-test-bucket-unique"
    assert allow(key, limit=3, window_seconds=60.0)
    assert allow(key, limit=3, window_seconds=60.0)
    assert allow(key, limit=3, window_seconds=60.0)
    assert not allow(key, limit=3, window_seconds=60.0)
