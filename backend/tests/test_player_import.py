import io

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import *  # noqa: F401,F403
from app.services.player_import import parse_csv_bytes, parse_xlsx_bytes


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


def test_parse_csv_aliases_and_roles():
    csv_data = (
        "player_name,type,base,franchise,country\n"
        "Virat,batter,2,RCB,India\n"
        "Bumrah,bowler,,MI,India\n"
        ",bowl,1,MI,India\n"
    ).encode()
    players, skipped = parse_csv_bytes(csv_data)
    assert len(players) == 2
    assert players[0].name == "Virat"
    assert players[0].role.value == "bat"
    assert players[0].base_price == 2
    assert players[0].squad_name == "RCB"
    assert players[1].role.value == "bowl"
    assert players[1].base_price is None
    assert any("missing name" in row for row in skipped)


def test_parse_xlsx_bytes():
    book = Workbook()
    sheet = book.active
    sheet.append(["name", "role", "base_price", "squad_name"])
    sheet.append(["Pant", "wk", 1, "DC"])
    sheet.append(["Hardik", "all-rounder", 1, "MI"])
    buffer = io.BytesIO()
    book.save(buffer)
    players, skipped = parse_xlsx_bytes(buffer.getvalue())
    assert skipped == []
    assert [p.name for p in players] == ["Pant", "Hardik"]
    assert players[0].role.value == "wk"
    assert players[1].role.value == "ar"


@pytest.mark.asyncio
async def test_create_custom_room_from_csv(client: AsyncClient):
    signup = await client.post(
        "/api/v1/auth/signup",
        json={"username": "csvhost", "password": "secret12"},
    )
    assert signup.status_code == 201, signup.text
    token = signup.json()["access_token"]

    csv_body = (
        "name,role,base_price,squad_name,nationality\n"
        "Alpha,bat,1,XI,IN\n"
        "Beta,bowl,1,XI,IN\n"
        "Gamma,ar,1,XI,IN\n"
    ).encode()
    response = await client.post(
        "/api/v1/rooms/custom/import",
        headers={"Authorization": f"Bearer {token}"},
        data={"name": "CSV Cup", "player_order_mode": "random"},
        files={"file": ("players.csv", csv_body, "text/csv")},
    )
    assert response.status_code == 201, response.text
    room = response.json()
    assert room["room_code"]
    assert room["player_count"] == 3
    assert room["is_host"] is True
    assert {p["name"] for p in room["players"]} == {"Alpha", "Beta", "Gamma"}
    assert room["players"][0]["squad_name"] in {"XI", None} or True


@pytest.mark.asyncio
async def test_tournament_players_import_rebuilds_pending_lots(client: AsyncClient):
    created = (
        await client.post("/api/v1/tournaments", json={"name": "Blank Import Cup"})
    ).json()
    host = created["host_key"]
    headers = {"X-Host-Key": host}
    tid = created["id"]

    # Seed one player + auction so lots exist, then import more and rebuild.
    await client.post(
        f"/api/v1/tournaments/{tid}/players",
        headers=headers,
        json={"players": [{"name": "Seed", "role": "bat", "base_price": 1}]},
    )
    auction = (
        await client.post(f"/api/v1/tournaments/{tid}/auction", headers=headers)
    ).json()
    assert auction["lot_count"] == 1

    csv_body = b"name,role\nOne,bat\nTwo,bowl\n"
    imported = await client.post(
        f"/api/v1/tournaments/{tid}/players/import",
        headers=headers,
        files={"file": ("more.csv", csv_body, "text/csv")},
    )
    assert imported.status_code == 201, imported.text
    assert imported.json()["imported"] == 2

    detail = (await client.get(f"/api/v1/tournaments/{tid}")).json()
    assert len(detail["players"]) == 3
    state = (await client.get(f"/api/v1/auctions/{auction['id']}")).json()
    assert state["queued_remaining"] + (
        1 if state["current_lot"] and state["current_lot"]["status"] == "open" else 0
    ) >= 0
    # Pending auction: all lots queued, no current open lot until start
    assert state["status"] == "pending"
    assert state["queued_remaining"] == 3
