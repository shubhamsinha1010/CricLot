import httpx
import pytest

from app.core.exceptions import NotFoundError
from app.integrations import entitysport
from app.integrations.entitysport import EntitySportClient
from app.services import player_stats


def _mock(monkeypatch: pytest.MonkeyPatch, body: dict) -> None:
    real = httpx.AsyncClient
    transport = httpx.MockTransport(lambda req: httpx.Response(200, json=body))
    monkeypatch.setattr(
        entitysport.httpx, "AsyncClient", lambda **kw: real(transport=transport, **kw)
    )


async def test_player_stats_returns_formats(monkeypatch: pytest.MonkeyPatch):
    _mock(monkeypatch, {"status": "ok", "response": {
        "player": {"pid": 45420},
        "batting": {"test": {"runs": 2196}},
        "bowling": {"test": {"wickets": 0}},
    }})
    stats = await EntitySportClient().get_player_stats(45420)
    assert stats["batting"]["test"]["runs"] == 2196


async def test_player_stats_missing_player(monkeypatch: pytest.MonkeyPatch):
    _mock(monkeypatch, {"status": "ok", "response": {}})
    with pytest.raises(NotFoundError):
        await EntitySportClient().get_player_stats(1)


def test_summarize_prefers_t20_and_falls_back():
    raw = {
        "batting": {
            "t20": {"matches": 430, "runs": 14218, "average": "42.44", "strike": "135.89"},
            "odi": {"matches": 322, "runs": 15195},
        },
        "bowling": {"t20": {"matches": 430, "wickets": 4, "balls": 0, "econ": "0"}},
    }
    s = player_stats.summarize(raw)
    assert (s.format, s.runs, s.strike_rate, s.economy) == ("t20", 14218, 135.89, None)

    test_only = {"batting": {"t20": {"matches": 0}, "test": {"matches": 27, "runs": 2196}}}
    assert player_stats.summarize(test_only).format == "test"
    assert player_stats.summarize({"batting": {}, "bowling": {}}) is None


async def test_career_stats_exact_name_only(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(player_stats, "_cache", {})
    monkeypatch.setattr(player_stats, "_entitysport_ids", lambda: {"virat kohli": 7})
    calls = []

    class FakeClient:
        async def get_player_stats(self, pid):
            calls.append(pid)
            return {"batting": {"t20": {"matches": 1, "runs": 50}}, "bowling": {}}

    assert await player_stats.get_career_stats("V Kohli", FakeClient()) is None
    stats = await player_stats.get_career_stats("Virat  Kohli", FakeClient())
    assert stats.runs == 50
    await player_stats.get_career_stats("Virat Kohli", FakeClient())
    assert calls == [7]  # second lookup served from cache


def test_id_map_covers_catalog_stars():
    ids = player_stats._entitysport_ids()
    assert "virat kohli" in ids and "jos buttler" in ids
    assert ids["steve smith"] == ids["steven smith"]


def test_nickname_aliases_only_same_surname_and_name_group():
    from scripts.build_entitysport_ids import nickname_aliases

    ids = {"steven smith": 1, "sam curran": 2, "matt henry": 3, "matthew henry": 4}
    catalog = {"steve smith", "tom curran", "matthew henry", "matt henry x", "steve"}
    # Tom/Sam aren't the same name; "matthew henry" already matches exactly.
    assert nickname_aliases(catalog, ids) == {"steve smith": 1}
    # Steve could be Steven or Stephen: two EntitySport players fit -> no alias.
    assert nickname_aliases({"steve smith"}, {"steven smith": 1, "stephen smith": 5}) == {}
