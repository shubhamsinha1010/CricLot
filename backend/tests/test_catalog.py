import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.data.local_catalog import LocalCatalogStore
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


def test_local_catalog_has_modern_tournaments():
    tournaments = LocalCatalogStore().list_tournaments()
    titles = {t["title"] for t in tournaments}
    assert "Indian Premier League 2026" in titles
    assert "ICC Champions Trophy 2025" in titles
    assert "The Hundred Men 2026" in titles
    assert "The Hundred Women 2026" in titles
    assert "Big Bash League 2026-27" in titles
    hundred = next(t for t in tournaments if t["id"] == 2026002)
    assert len(hundred["players"]) >= 100
    assert any(p["name"] == "Jos Buttler" for p in hundred["players"])
    from app.core.themes import resolve_league_theme

    assert resolve_league_theme(
        name="Friends Cup", notes="Imported from local catalog #2026004"
    ) == "bbl"
    assert resolve_league_theme(name="BBL Auction", notes=None) == "bbl"
    assert resolve_league_theme(name="IPL Night", notes=None) is None

    bbl = next(t for t in tournaments if t["id"] == 2026004)
    assert len(bbl["players"]) >= 130  # eight squads of 16-19
    assert any(p["name"] == "Steve Smith" for p in bbl["players"])
    assert {p["team_name"] for p in bbl["players"]} >= {
        "Adelaide Strikers",
        "Sydney Sixers",
        "Perth Scorchers",
    }


@pytest.mark.asyncio
async def test_list_and_import_ipl(client: AsyncClient):
    listed = await client.get("/api/v1/catalog/competitions")
    assert listed.status_code == 200
    body = listed.json()
    assert any(c["id"] == 2026001 for c in body)

    detail = await client.get("/api/v1/catalog/competitions/2026001")
    assert detail.status_code == 200
    players = detail.json()["players"]
    assert len(players) >= 200
    assert any(p["name"] == "Virat Kohli" for p in players)

    imported = await client.post(
        "/api/v1/catalog/import",
        json={"competition_id": 2026001, "use_suggested_base_prices": True},
    )
    assert imported.status_code == 201, imported.text
    payload = imported.json()
    assert payload["tournament"]["name"] == "Indian Premier League 2026"
    assert len(payload["players"]) == len(players)
