"""Entity Sport HTTP client — single upstream for competition catalog + squads.

Docs: https://www.doc.entitysport.com/
Free dev token covers a fixed set of completed competitions (incl. IPL 2023,
Champions Trophy 2025). Paid tokens unlock live/fixture competitions.
"""

from __future__ import annotations

from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import AppError, NotFoundError


class CatalogProviderError(AppError):
    def __init__(self, message: str) -> None:
        super().__init__(message, code="catalog_provider_error")


class EntitySportClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    async def list_competitions(
        self,
        *,
        statuses: tuple[str, ...] = ("live", "fixture", "result"),
        per_page: int = 50,
        max_pages: int = 3,
    ) -> list[dict[str, Any]]:
        """Fetch competitions across statuses; dedupe by cid, newest first."""
        by_id: dict[int, dict[str, Any]] = {}
        async with httpx.AsyncClient(timeout=self._settings.entitysport_timeout_seconds) as client:
            for status in statuses:
                for page in range(1, max_pages + 1):
                    payload = await self._get(
                        client,
                        "/competitions/",
                        params={"status": status, "per_page": per_page, "paged": page},
                    )
                    items = (payload.get("response") or {}).get("items") or []
                    for item in items:
                        cid = int(item["cid"])
                        by_id[cid] = item
                    total = int((payload.get("response") or {}).get("total_pages") or 1)
                    if page >= total or not items:
                        break
        return sorted(
            by_id.values(),
            key=lambda c: (c.get("datestart") or "", c.get("cid") or 0),
            reverse=True,
        )

    async def get_competition(self, competition_id: int) -> dict[str, Any]:
        competitions = await self.list_competitions()
        match = next((c for c in competitions if int(c["cid"]) == competition_id), None)
        if match is None:
            # Direct pull via filtered list may miss — try squads endpoint as existence check
            await self.get_squads(competition_id)
            return {"cid": competition_id, "title": f"Competition {competition_id}"}
        return match

    async def get_squads(self, competition_id: int) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=self._settings.entitysport_timeout_seconds) as client:
            payload = await self._get(client, f"/competitions/{competition_id}/squads/")
        response = payload.get("response")
        if not response or not response.get("squads"):
            raise NotFoundError("No squads found for this competition")
        return response

    async def get_player_stats(self, player_id: int) -> dict[str, Any]:
        """Career stats: {"player", "batting", "bowling"}; batting/bowling keyed by format
        (test, odi, t20, lista, firstclass, t10). Player ids come from get_squads()."""
        async with httpx.AsyncClient(timeout=self._settings.entitysport_timeout_seconds) as client:
            payload = await self._get(client, f"/players/{player_id}/stats")
        response = payload.get("response")
        if not response or not response.get("player"):
            raise NotFoundError("No stats found for this player")
        return response

    async def _get(
        self,
        client: httpx.AsyncClient,
        path: str,
        *,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        query = {"token": self._settings.entitysport_token}
        if params:
            query.update(params)
        url = f"{self._settings.entitysport_base_url.rstrip('/')}{path}"
        try:
            response = await client.get(url, params=query)
            response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise CatalogProviderError("Cricket catalog provider timed out") from exc
        except httpx.HTTPStatusError as exc:
            raise CatalogProviderError(
                f"Catalog provider returned HTTP {exc.response.status_code}"
            ) from exc
        except httpx.HTTPError as exc:
            raise CatalogProviderError("Catalog provider request failed") from exc

        data = response.json()
        if str(data.get("status", "")).lower() not in {"ok", "success", ""}:
            raise CatalogProviderError(
                f"Catalog provider error: {data.get('response') or data.get('msg') or data}"
            )
        return data
