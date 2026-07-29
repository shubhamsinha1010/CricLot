"""Local curated tournament catalog (tournament name + auction player pool).

Seeded from public squad lists (IPL 2026, Champions Trophy 2025, The Hundred 2026).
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
}


def _load_raw() -> list[dict[str, Any]]:
    if not _DATA_PATH.exists():
        return []
    payload = json.loads(_DATA_PATH.read_text(encoding="utf-8"))
    return list(payload.get("tournaments") or [])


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
        return json.loads(path.read_text(encoding="utf-8"))

    def list_fixture_competition_ids(self) -> list[int]:
        return sorted(_FIXTURE_FILES.keys())
