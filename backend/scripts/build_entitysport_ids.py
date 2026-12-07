"""Regenerate app/data/catalog/entitysport_ids.json: normalized player name -> EntitySport pid.

The free EntitySport token has no player search, so ids come from the squads of every
competition the token can see. Only names that are unique there are kept, and matching is
exact (no initials / last-name guessing) so a card never shows the wrong player's stats.

Run from backend/:  .venv/bin/python -m scripts.build_entitysport_ids
"""

import asyncio
import json
from pathlib import Path

from app.integrations.entitysport import EntitySportClient
from app.services.name_match import normalize_name

OUT = Path(__file__).resolve().parents[1] / "app" / "data" / "catalog" / "entitysport_ids.json"


async def main() -> None:
    client = EntitySportClient()
    pids_by_name: dict[str, set[int]] = {}
    for comp in await client.list_competitions():
        try:
            squads = await client.get_squads(int(comp["cid"]))
        except Exception as exc:  # one bad competition shouldn't sink the rebuild
            print(f"skip {comp.get('title')}: {exc}")
            continue
        for squad in squads["squads"]:
            for player in squad.get("players") or []:
                pids_by_name.setdefault(normalize_name(player["title"]), set()).add(
                    int(player["pid"])
                )
    unique = {name: next(iter(p)) for name, p in sorted(pids_by_name.items()) if len(p) == 1}
    OUT.write_text(json.dumps(unique, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {len(unique)} ids to {OUT}")


if __name__ == "__main__":
    asyncio.run(main())
