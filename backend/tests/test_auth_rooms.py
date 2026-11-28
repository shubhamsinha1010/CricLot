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


async def _auth(client: AsyncClient, username: str) -> str:
    response = await client.post(
        "/api/v1/auth/signup",
        json={"username": username, "password": "secret12"},
    )
    assert response.status_code == 201, response.text
    return response.json()["access_token"]


@pytest.mark.asyncio
async def test_signup_login_and_room_flow(client: AsyncClient):
    host_token = await _auth(client, "hostuser")
    guest_token = await _auth(client, "guestuser")

    created = await client.post(
        "/api/v1/rooms",
        headers={"Authorization": f"Bearer {host_token}"},
        json={"catalog_competition_id": 2025001, "name": "CT Friends Cup"},
    )
    assert created.status_code == 201, created.text
    room = created.json()
    assert room["room_code"]
    assert room["is_host"] is True
    assert room["player_count"] >= 100
    code = room["room_code"]

    joined = await client.post(
        "/api/v1/rooms/join",
        headers={"Authorization": f"Bearer {guest_token}"},
        json={"room_code": code, "team_name": "Night Owls"},
    )
    assert joined.status_code == 200, joined.text
    body = joined.json()
    assert body["my_team"]["name"] == "Night Owls"
    assert body["my_team"]["access_key"]
    assert any(t["name"] == "Night Owls" for t in body["teams"])

    # Host can also claim a team
    host_join = await client.post(
        "/api/v1/rooms/join",
        headers={"Authorization": f"Bearer {host_token}"},
        json={"room_code": code, "team_name": "Host XI"},
    )
    assert host_join.status_code == 200, host_join.text
    assert host_join.json()["my_team"]["name"] == "Host XI"

    mine = await client.get(
        "/api/v1/rooms",
        headers={"Authorization": f"Bearer {guest_token}"},
    )
    assert mine.status_code == 200, mine.text
    codes = [r["room_code"] for r in mine.json()]
    assert code in codes
    guest_room = next(r for r in mine.json() if r["room_code"] == code)
    assert guest_room["team_name"] == "Night Owls"
    assert guest_room["is_host"] is False

    # Room payload includes browsable player pool
    assert len(room["players"]) == room["player_count"]
    assert room["players"][0]["name"]

    # Host can kick a team before start
    guest_team_id = body["my_team"]["id"]
    kicked = await client.delete(
        f"/api/v1/rooms/{code}/teams/{guest_team_id}",
        headers={"Authorization": f"Bearer {host_token}"},
    )
    assert kicked.status_code == 200, kicked.text
    assert all(t["id"] != guest_team_id for t in kicked.json()["teams"])

    # Guest cannot kick
    rejoin = await client.post(
        "/api/v1/rooms/join",
        headers={"Authorization": f"Bearer {guest_token}"},
        json={"room_code": code, "team_name": "Night Owls"},
    )
    assert rejoin.status_code == 200, rejoin.text
    forbidden = await client.delete(
        f"/api/v1/rooms/{code}/teams/{rejoin.json()['my_team']['id']}",
        headers={"Authorization": f"Bearer {guest_token}"},
    )
    assert forbidden.status_code == 403


@pytest.mark.asyncio
async def test_password_reset_flow(client: AsyncClient):
    signup = await client.post(
        "/api/v1/auth/signup",
        json={"username": "returnhost", "password": "oldpass1"},
    )
    assert signup.status_code == 201, signup.text

    missing = await client.post(
        "/api/v1/auth/forgot-password",
        json={"username": "nobody_here"},
    )
    assert missing.status_code == 200
    assert missing.json()["reset_token"] is None

    forgot = await client.post(
        "/api/v1/auth/forgot-password",
        json={"username": "ReturnHost"},
    )
    assert forgot.status_code == 200, forgot.text
    token = forgot.json()["reset_token"]
    assert token
    assert forgot.json()["expires_in_minutes"] == 30

    bad = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": "not-a-real-token-xx", "new_password": "newpass1"},
    )
    assert bad.status_code == 422

    reset = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "newpass1"},
    )
    assert reset.status_code == 200, reset.text
    assert reset.json()["user"]["username"] == "returnhost"
    assert reset.json()["access_token"]

    # Old password fails; new works; token is one-time
    old_login = await client.post(
        "/api/v1/auth/login",
        json={"username": "returnhost", "password": "oldpass1"},
    )
    assert old_login.status_code == 403

    new_login = await client.post(
        "/api/v1/auth/login",
        json={"username": "returnhost", "password": "newpass1"},
    )
    assert new_login.status_code == 200

    reuse = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "another1"},
    )
    assert reuse.status_code == 422


@pytest.mark.asyncio
async def test_room_uses_host_chosen_rules_and_joined_team_gets_purse(client: AsyncClient):
    token = await _auth(client, "rulehost")
    headers = {"Authorization": f"Bearer {token}"}

    created = await client.post(
        "/api/v1/rooms",
        headers=headers,
        json={
            "catalog_competition_id": 2026004,
            "default_budget": 120,
            "default_base_price": 2,
            "bid_increment": 2,
            "hold_seconds": 20,
            "max_squad_size": 11,
        },
    )
    assert created.status_code == 201, created.text
    room = created.json()
    tournament = room["tournament"]
    assert tournament["default_budget"] == 120
    assert tournament["default_base_price"] == 2
    assert tournament["bid_increment"] == 2
    assert tournament["hold_seconds"] == 20
    assert tournament["max_squad_size"] == 11
    assert {p["base_price"] for p in room["players"]} == {2}

    guest = await _auth(client, "ruleguest")
    joined = await client.post(
        "/api/v1/rooms/join",
        headers={"Authorization": f"Bearer {guest}"},
        json={"room_code": room["room_code"], "team_name": "Rule Riders"},
    )
    assert joined.status_code == 200, joined.text
    assert joined.json()["my_team"]["budget_total"] == 120


@pytest.mark.asyncio
async def test_room_rejects_purse_that_cannot_fill_a_squad(client: AsyncClient):
    token = await _auth(client, "badpurse")
    response = await client.post(
        "/api/v1/rooms",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "catalog_competition_id": 2026004,
            "default_budget": 50,
            "default_base_price": 10,
            "max_squad_size": 13,
        },
    )
    assert response.status_code == 422, response.text
    assert "cannot fill a squad" in response.json()["detail"]
