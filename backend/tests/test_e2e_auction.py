"""End-to-end auction coverage: full host flow, realtime fan-out, timers, purse, roles.

Two client styles are used on purpose:

* ``client`` — async httpx/ASGITransport against an in-memory DB (fast, no timers).
  The REST path uses the ``get_db`` dependency, so a dependency override is enough.
* ``live_app`` — starlette ``TestClient`` over a temp file DB. The WebSocket route and
  the engine's timer tasks open their own sessions via ``SessionLocal``, so those
  module attributes are patched too; the blocking portal keeps every request, timer
  and socket on one event loop.
"""

from __future__ import annotations

import queue
import threading
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, TypeVar

import anyio
import pytest
import pytest_asyncio
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.testclient import WebSocketTestSession

from app.api.v1 import ws as ws_module
from app.core.config import get_settings
from app.db import session as session_module
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import *  # noqa: F401,F403 — register metadata
from app.models import Tournament
from app.realtime.runtime import runtime_registry
from app.services import auction_engine as auction_engine_module

T = TypeVar("T")


# --------------------------------------------------------------------------- fixtures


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


@dataclass
class LiveApp:
    """TestClient plus an escape hatch to run coroutines on the app's event loop."""

    client: TestClient

    def run(self, factory: Callable[[], Awaitable[T]]) -> T:
        return self.client.portal.call(factory)


@pytest.fixture
def live_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_url = f"sqlite+aiosqlite:///{tmp_path / 'e2e.db'}"
    engine = create_async_engine(db_url)
    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )

    async def override_db():
        async with session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise

    settings = get_settings()
    # Lifespan refuses to boot with the default JWT secret unless debug is on.
    monkeypatch.setattr(settings, "debug", True)
    monkeypatch.setattr(auction_engine_module, "SessionLocal", session_factory)
    monkeypatch.setattr(ws_module, "SessionLocal", session_factory)
    monkeypatch.setattr(session_module, "SessionLocal", session_factory)
    # Lifespan bootstraps the schema on this engine instead of the dev database.
    monkeypatch.setattr("app.main.engine", engine)
    app.dependency_overrides[get_db] = override_db

    with TestClient(app) as test_client:
        harness = LiveApp(client=test_client)
        # Earlier tests leave locks/tasks bound to dead loops under the same ids.
        harness.run(runtime_registry.clear)
        yield harness
        # Stop timers and close the aiosqlite workers while the portal loop is
        # still alive; otherwise loop shutdown waits on them forever.
        harness.run(runtime_registry.clear)
        harness.run(engine.dispose)

    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------- helpers


def _tournament_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": "E2E Cup",
        "hold_seconds": 30,
        "bid_increment": 10,
        "default_budget": 1000,
        "default_base_price": 100,
        "max_squad_size": 2,
    }
    payload.update(overrides)
    return payload


async def _seed(
    client: AsyncClient,
    *,
    players: int = 4,
    team_budgets: tuple[int | None, ...] = (None, None),
    **tournament_overrides: Any,
) -> dict[str, Any]:
    tournament = (
        await client.post("/api/v1/tournaments", json=_tournament_payload(**tournament_overrides))
    ).json()
    headers = {"X-Host-Key": tournament["host_key"]}
    base_price = tournament["default_base_price"]

    teams = []
    for index, budget in enumerate(team_budgets):
        body: dict[str, Any] = {"name": f"Team {index}", "short_code": f"T{index}"}
        if budget is not None:
            body["budget_total"] = budget
        response = await client.post(
            f"/api/v1/tournaments/{tournament['id']}/teams", json=body, headers=headers
        )
        assert response.status_code == 201, response.text
        teams.append(response.json())

    await client.post(
        f"/api/v1/tournaments/{tournament['id']}/players",
        json={
            "players": [
                {
                    "name": f"Player {index}",
                    "role": "bat",
                    "base_price": base_price,
                    "sort_order": index,
                }
                for index in range(1, players + 1)
            ]
        },
        headers=headers,
    )
    auction = (
        await client.post(f"/api/v1/tournaments/{tournament['id']}/auction", headers=headers)
    ).json()
    return {
        "tournament": tournament,
        "headers": headers,
        "teams": teams,
        "auction_id": auction["id"],
    }


def _seed_live(
    live: LiveApp,
    *,
    players: int = 3,
    hold_seconds: int = 30,
) -> dict[str, Any]:
    client = live.client
    tournament = client.post(
        "/api/v1/tournaments", json=_tournament_payload(hold_seconds=hold_seconds)
    ).json()
    headers = {"X-Host-Key": tournament["host_key"]}
    teams = [
        client.post(
            f"/api/v1/tournaments/{tournament['id']}/teams",
            json={"name": f"Team {index}", "short_code": f"T{index}"},
            headers=headers,
        ).json()
        for index in range(2)
    ]
    client.post(
        f"/api/v1/tournaments/{tournament['id']}/players",
        json={
            "players": [
                {"name": f"Player {i}", "role": "bat", "base_price": 100, "sort_order": i}
                for i in range(1, players + 1)
            ]
        },
        headers=headers,
    )
    auction = client.post(
        f"/api/v1/tournaments/{tournament['id']}/auction", headers=headers
    ).json()
    return {
        "tournament": tournament,
        "headers": headers,
        "teams": teams,
        "auction_id": auction["id"],
    }


@dataclass
class Frames:
    """Bounded reader for a test WebSocket.

    ``receive_json`` blocks forever, so a missing broadcast would hang the suite
    instead of failing it. A daemon pump thread plus a deadline turns that into an
    assertion error.
    """

    frames: "queue.Queue[dict[str, Any]]"

    def next(self, timeout: float = 15.0) -> dict[str, Any]:
        try:
            return self.frames.get(timeout=timeout)
        except queue.Empty:
            raise AssertionError(f"no WebSocket frame within {timeout}s") from None

    def until(self, event: str, *, limit: int = 20, timeout: float = 15.0) -> dict[str, Any]:
        """Skip chat history / state noise until the wanted event shows up."""
        for _ in range(limit):
            frame = self.next(timeout)
            if frame.get("event") == event:
                return frame
        raise AssertionError(f"never received {event!r} in {limit} frames")


def _reader(ws: WebSocketTestSession) -> Frames:
    received: queue.Queue[dict[str, Any]] = queue.Queue()

    def pump() -> None:
        while True:
            try:
                received.put(ws.receive_json())
            except (
                WebSocketDisconnect,
                RuntimeError,
                anyio.EndOfStream,
                anyio.ClosedResourceError,
            ):
                return

    threading.Thread(target=pump, daemon=True).start()
    return Frames(frames=received)


# ----------------------------------------------------------------- a. full host flow


async def test_full_host_flow_budgets_and_squads(client: AsyncClient, monkeypatch):
    """MVP done-when: two teams fill their squads and money/rosters add up."""
    monkeypatch.setattr(get_settings(), "lot_reveal_seconds", 0)

    seed = await _seed(client, players=4)
    auction_id = seed["auction_id"]
    headers = seed["headers"]
    team_a, team_b = seed["teams"]

    started = (await client.post(f"/api/v1/auctions/{auction_id}/start", headers=headers)).json()
    assert started["status"] == "live"
    assert started["current_lot"]["status"] == "open"

    winners = [team_a, team_b, team_a, team_b]
    bought: dict[int, list[str]] = {team_a["id"]: [], team_b["id"]: []}
    for winner in winners:
        state = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
        assert state["status"] == "live"
        lot = state["current_lot"]
        assert lot["status"] == "open"

        # No amount = match the minimum valid bid, which is the opening price here.
        bid = await client.post(
            f"/api/v1/auctions/{auction_id}/bids",
            json={},
            headers={"X-Team-Key": winner["access_key"]},
        )
        assert bid.status_code == 200, bid.text
        assert bid.json()["current_lot"]["current_price"] == lot["opening_price"]
        assert bid.json()["current_lot"]["leading_team_id"] == winner["id"]

        settled = await client.post(f"/api/v1/auctions/{auction_id}/settle", headers=headers)
        assert settled.status_code == 200, settled.text
        bought[winner["id"]].append(lot["player"]["name"])
        # Zero-length reveal: this GET advances to the next lot.
        await client.get(f"/api/v1/auctions/{auction_id}")

    done = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    assert done["status"] == "completed"
    assert done["sold_count"] == 4
    assert done["unsold_count"] == 0
    assert done["queued_remaining"] == 0

    for team in done["teams"]:
        assert team["squad_count"] == 2
        assert team["slots_remaining"] == 0
        assert team["budget_remaining"] == 1000 - 2 * 100
        assert {player["name"] for player in team["players"]} == set(bought[team["id"]])
        assert all(player["sold_price"] == 100 for player in team["players"])

    spent = {
        team["id"]: team["budget_total"] - team["budget_remaining"] for team in done["teams"]
    }
    for lot in done["sold_lots"]:
        spent[lot["team_id"]] -= lot["sold_price"]
    assert set(spent.values()) == {0}


# ------------------------------------------------------------- b. multi-client realtime


def test_two_clients_receive_snapshot_and_bid_events(live_app: LiveApp):
    seed = _seed_live(live_app)
    client = live_app.client
    auction_id = seed["auction_id"]
    team = seed["teams"][0]
    client.post(f"/api/v1/auctions/{auction_id}/start", headers=seed["headers"])

    with (
        client.websocket_connect(f"/api/v1/ws/auctions/{auction_id}") as team_ws,
        client.websocket_connect(f"/api/v1/ws/auctions/{auction_id}") as display_ws,
    ):
        readers = {ws: _reader(ws) for ws in (team_ws, display_ws)}

        for reader in readers.values():
            snapshot = reader.next()
            assert snapshot["event"] == "snapshot"
            assert snapshot["state"]["auction_id"] == auction_id
            assert snapshot["state"]["status"] == "live"
            assert snapshot["state"]["current_lot"]["status"] == "open"

        bid = client.post(
            f"/api/v1/auctions/{auction_id}/bids",
            json={"amount": 150},
            headers={"X-Team-Key": team["access_key"]},
        )
        assert bid.status_code == 200, bid.text

        for reader in readers.values():
            frame = reader.until("bid_placed")
            patch = frame["patch"]
            assert set(patch) == {"server_time", "current_lot", "teams"}
            assert patch["current_lot"]["current_price"] == 150
            assert patch["current_lot"]["leading_team_id"] == team["id"]
            caps = {entry["id"]: entry for entry in patch["teams"]}
            assert set(caps) == {t["id"] for t in seed["teams"]}
            assert set(caps[team["id"]]) == {"id", "max_bid", "can_bid"}

        settled = client.post(f"/api/v1/auctions/{auction_id}/settle", headers=seed["headers"])
        assert settled.status_code == 200, settled.text

        for reader in readers.values():
            frame = reader.until("lot_settled")
            state = frame["state"]
            assert state["sold_count"] == 1
            assert state["sold_lots"][0]["team_id"] == team["id"]
            assert state["sold_lots"][0]["sold_price"] == 150


# -------------------------------------------------------------------- c. lot timers


def _shorten_hold(live: LiveApp, tournament_id: int, seconds: int) -> None:
    """The create schema floors hold_seconds at 5s; tests need a 2s lot."""

    async def _apply() -> None:
        async with session_module.SessionLocal() as session:
            await session.execute(
                update(Tournament)
                .where(Tournament.id == tournament_id)
                .values(hold_seconds=seconds)
            )
            await session.commit()

    live.run(_apply)


def test_bid_resets_timer_then_lot_auto_settles(live_app: LiveApp, monkeypatch):
    monkeypatch.setattr(get_settings(), "lot_reveal_seconds", 0)
    seed = _seed_live(live_app, players=2)
    client = live_app.client
    auction_id = seed["auction_id"]
    team = seed["teams"][0]
    _shorten_hold(live_app, seed["tournament"]["id"], 2)

    started = client.post(
        f"/api/v1/auctions/{auction_id}/start", headers=seed["headers"]
    ).json()
    assert started["hold_seconds"] == 2
    first_deadline = datetime.fromisoformat(started["current_lot"]["ends_at"])

    with client.websocket_connect(f"/api/v1/ws/auctions/{auction_id}") as ws:
        reader = _reader(ws)
        assert reader.next()["event"] == "snapshot"

        time.sleep(0.4)
        bid = client.post(
            f"/api/v1/auctions/{auction_id}/bids",
            json={},
            headers={"X-Team-Key": team["access_key"]},
        )
        assert bid.status_code == 200, bid.text
        reset_deadline = datetime.fromisoformat(bid.json()["current_lot"]["ends_at"])
        assert reset_deadline > first_deadline

        # No host action from here — the server-side timer must settle the lot.
        frame = reader.until("lot_settled")

    state = frame["state"]
    assert state["sold_count"] == 1
    assert state["sold_lots"][0]["team_id"] == team["id"]
    assert state["sold_lots"][0]["sold_price"] == 100
    sold_team = next(t for t in state["teams"] if t["id"] == team["id"])
    assert sold_team["budget_remaining"] == 900
    assert sold_team["squad_count"] == 1


# ------------------------------------------------------------ d. purse rules in sequence


async def test_purse_reserve_increment_and_squad_cap_in_sequence(
    client: AsyncClient, monkeypatch
):
    monkeypatch.setattr(get_settings(), "lot_reveal_seconds", 0)

    seed = await _seed(
        client,
        players=4,
        team_budgets=(200, 40),
        default_budget=200,
        default_base_price=50,
        bid_increment=10,
        max_squad_size=3,
    )
    auction_id = seed["auction_id"]
    headers = seed["headers"]
    rich, poor = seed["teams"]

    started = (await client.post(f"/api/v1/auctions/{auction_id}/start", headers=headers)).json()
    assert started["reserve_per_slot"] == 50

    # Poor team can never reach the 50L base while reserving 2 more slots.
    poor_state = next(t for t in started["teams"] if t["id"] == poor["id"])
    assert poor_state["can_bid"] is False
    assert poor_state["max_bid"] == 40 - 2 * 50
    denied = await client.post(
        f"/api/v1/auctions/{auction_id}/bids",
        json={"amount": 50},
        headers={"X-Team-Key": poor["access_key"]},
    )
    assert denied.status_code == 400

    # 200L purse, 3 slots: after this buy 2 slots must stay fundable at 50L each.
    rich_state = next(t for t in started["teams"] if t["id"] == rich["id"])
    assert rich_state["max_bid"] == 100
    over = await client.post(
        f"/api/v1/auctions/{auction_id}/bids",
        json={"amount": 110},
        headers={"X-Team-Key": rich["access_key"]},
    )
    assert over.status_code == 400
    assert "max bid is 100" in over.json()["detail"]

    # Increment: the opening bid sits at base, a raise must clear base + increment.
    opened = await client.post(
        f"/api/v1/auctions/{auction_id}/bids",
        json={},
        headers={"X-Team-Key": rich["access_key"]},
    )
    assert opened.status_code == 200
    assert opened.json()["current_lot"]["current_price"] == 50
    underbid = await client.post(
        f"/api/v1/auctions/{auction_id}/bids",
        json={"amount": 55},
        headers={"X-Team-Key": poor["access_key"]},
    )
    assert underbid.status_code == 400
    assert "Minimum bid is 60" in underbid.json()["detail"]

    # Buy three players at base: purse 200 - 150 = 50, one slot reserve released each time.
    for buy, expected_max_bid in enumerate((100, 100, 100)):
        state = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
        rich_state = next(t for t in state["teams"] if t["id"] == rich["id"])
        assert rich_state["max_bid"] == expected_max_bid, buy
        assert rich_state["can_bid"] is True

        if state["current_lot"]["leading_team_id"] != rich["id"]:
            bid = await client.post(
                f"/api/v1/auctions/{auction_id}/bids",
                json={},
                headers={"X-Team-Key": rich["access_key"]},
            )
            assert bid.status_code == 200, bid.text
        await client.post(f"/api/v1/auctions/{auction_id}/settle", headers=headers)
        await client.get(f"/api/v1/auctions/{auction_id}")

    # Squad cap: max-3 squad is full, so the last lot is unbiddable for everyone.
    stuck = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    assert stuck["status"] == "live"
    assert stuck["current_lot"]["status"] == "open"
    rich_state = next(t for t in stuck["teams"] if t["id"] == rich["id"])
    assert rich_state["squad_count"] == 3
    assert rich_state["slots_remaining"] == 0
    assert rich_state["budget_remaining"] == 200 - 3 * 50
    assert rich_state["max_bid"] == 0
    assert rich_state["can_bid"] is False
    assert all(team["can_bid"] is False for team in stuck["teams"])

    capped = await client.post(
        f"/api/v1/auctions/{auction_id}/bids",
        json={},
        headers={"X-Team-Key": rich["access_key"]},
    )
    assert capped.status_code == 400
    assert "Squad is full" in capped.json()["detail"]

    await client.post(f"/api/v1/auctions/{auction_id}/settle", headers=headers)
    final = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    assert final["status"] == "completed"
    assert final["sold_count"] == 3
    assert final["unsold_count"] == 1


# --------------------------------------------------------------- e. role authorization


async def test_host_and_team_authorization_matrix(client: AsyncClient):
    seed = await _seed(client, players=3)
    auction_id = seed["auction_id"]
    headers = seed["headers"]
    team = seed["teams"][0]
    team_headers = {"X-Team-Key": team["access_key"]}

    other = await _seed(client, players=2, name="Other Cup")
    other_team_headers = {"X-Team-Key": other["teams"][0]["access_key"]}

    pending = (await client.get(f"/api/v1/auctions/{auction_id}")).json()
    queued_lot_id = pending["queued_lots"][0]["lot_id"]

    host_only: list[tuple[str, dict[str, Any] | None]] = [
        (f"/api/v1/auctions/{auction_id}/start", None),
        (f"/api/v1/auctions/{auction_id}/settle", None),
        (f"/api/v1/auctions/{auction_id}/nominate", {"lot_id": queued_lot_id}),
        (f"/api/v1/auctions/{auction_id}/skip-queued", {"lot_id": queued_lot_id}),
        (f"/api/v1/auctions/{auction_id}/skip-all-queued", None),
        (f"/api/v1/auctions/{auction_id}/reauction-unsold", None),
    ]
    for url, body in host_only:
        for caller in (team_headers, {}):
            response = await client.post(url, json=body, headers=caller)
            assert response.status_code == 403, f"{url} {caller} -> {response.status_code}"

    # Team endpoint: a key from another tournament is not a seat here.
    for caller, expected in ((other_team_headers, 403), ({}, 403)):
        response = await client.post(
            f"/api/v1/auctions/{auction_id}/bids", json={}, headers=caller
        )
        assert response.status_code == expected, response.text

    started = await client.post(f"/api/v1/auctions/{auction_id}/start", headers=headers)
    assert started.status_code == 200

    seat_url = f"/api/v1/auctions/{auction_id}/seat"
    host_seat = (await client.get(seat_url, headers=headers)).json()
    assert host_seat["role"] == "host"
    assert host_seat["is_host"] is True
    assert host_seat["team"] is None

    team_seat = (await client.get(seat_url, headers=team_headers)).json()
    assert team_seat["role"] == "team"
    assert team_seat["is_host"] is False
    assert team_seat["team"]["id"] == team["id"]
    assert team_seat["team"]["access_key"] == team["access_key"]

    display_seat = (await client.get(seat_url)).json()
    assert display_seat["role"] == "display"
    assert display_seat["is_host"] is False
    assert display_seat["team"] is None

    # A foreign team key is a spectator, not a seat.
    foreign_seat = (await client.get(seat_url, headers=other_team_headers)).json()
    assert foreign_seat["role"] == "display"
    assert foreign_seat["team"] is None


async def test_all_teams_passing_marks_lot_unsold(client: AsyncClient):
    seed = await _seed(client, players=4)
    url = f"/api/v1/auctions/{seed['auction_id']}"
    await client.post(f"{url}/start", headers=seed["headers"])
    first, second = ({"X-Team-Key": t["access_key"]} for t in seed["teams"])

    one = (await client.post(f"{url}/pass", headers=first)).json()
    assert one["current_lot"]["status"] == "open"
    assert one["current_lot"]["passed_team_ids"] == [seed["teams"][0]["id"]]

    both = (await client.post(f"{url}/pass", headers=second)).json()
    assert both["current_lot"]["status"] == "unsold"
    assert both["unsold_count"] == 1


async def test_unsold_round_runs_automatically_once(client: AsyncClient, monkeypatch):
    monkeypatch.setattr(get_settings(), "lot_reveal_seconds", 0)
    seed = await _seed(client, players=2)
    url = f"/api/v1/auctions/{seed['auction_id']}"
    await client.post(f"{url}/start", headers=seed["headers"])

    async def settle_unsold() -> dict:
        await client.post(f"{url}/settle", headers=seed["headers"])
        return (await client.get(url)).json()

    await settle_unsold()
    state = await settle_unsold()
    assert state["status"] == "live"
    assert state["queued_remaining"] == 1
    assert state["current_lot"]["status"] == "open"

    await settle_unsold()
    state = await settle_unsold()
    assert state["status"] == "completed"
    assert state["unsold_count"] == 2
