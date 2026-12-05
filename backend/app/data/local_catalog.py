"""Local curated tournament catalog (tournament name + auction player pool).

Seeded from public squad lists (IPL 2026, BBL 2025-26, Champions Trophy 2025,
The Hundred 2026).
Primary catalog — no third-party API required for the MVP auction flow.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.exceptions import NotFoundError

_DATA_PATH = Path(__file__).resolve().parent / "catalog" / "tournaments.json"
_FIXTURES_DIR = Path(__file__).resolve().parent / "catalog" / "fixtures"

# competition_id -> fixtures filename under catalog/fixtures/
_FIXTURE_FILES: dict[int, str] = {
    2026002: "hundred-men-2026.json",
    2026004: "bbl-2026-27.json",
}

_tournaments_cache: list[dict[str, Any]] | None = None
_tournaments_mtime: float | None = None
_fixtures_cache: dict[int, dict[str, Any]] = {}
_fixtures_mtime: dict[int, float] = {}


def _load_raw() -> list[dict[str, Any]]:
    global _tournaments_cache, _tournaments_mtime
    if not _DATA_PATH.exists():
        _tournaments_cache = []
        _tournaments_mtime = None
        return []
    mtime = _DATA_PATH.stat().st_mtime
    if _tournaments_cache is not None and _tournaments_mtime == mtime:
        return _tournaments_cache
    payload = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
    _tournaments_cache = list(payload.get("tournaments") or [])
    _tournaments_mtime = mtime
    return _tournaments_cache


class LocalCatalogStore:
    def list_tournaments(self) -> list[dict[str, Any]]:
        return sorted(_load_raw(), key=lambda t: t.get("date_start") or "", reverse=True)

    def get_tournament(self, tournament_id: int) -> dict[str, Any]:
        match = next((t for t in _load_raw() if int(t["id"]) == tournament_id), None)
        if match is None:
            raise NotFoundError("Catalog tournament not found")
        return match

    def get_fixtures(self, competition_id: int) -> dict[str, Any]:
        filename = _FIXTURE_FILES.get(competition_id)
        if filename is None:
            raise NotFoundError("No fixtures published for this competition yet")
        path = _FIXTURES_DIR / filename
        if not path.exists():
            raise NotFoundError("Fixtures file missing")
        mtime = path.stat().st_mtime
        cached = _fixtures_cache.get(competition_id)
        if cached is not None and _fixtures_mtime.get(competition_id) == mtime:
            return cached
        payload = json.loads(path.read_text(encoding="utf-8"))
        _fixtures_cache[competition_id] = payload
        _fixtures_mtime[competition_id] = mtime
        return payload

    def list_fixture_competition_ids(self) -> list[int]:
        return sorted(_FIXTURE_FILES.keys())
