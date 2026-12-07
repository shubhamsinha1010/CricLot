"""Regenerate app/data/catalog/entitysport_ids.json: normalized player name -> EntitySport pid.

The free EntitySport token has no player search, so ids come from the squads of every
competition the token can see. Only names that are unique there are kept, and matching is
exact (no initials / last-name guessing) so a card never shows the wrong player's stats.

One exception: catalog names that differ only by a common short first name ("Steve Smith"
vs "Steven Smith") are aliased when the rest of the name is identical and exactly one
EntitySport player fits. Every alias is printed; review them before committing.

Run from backend/:  .venv/bin/python -m scripts.build_entitysport_ids
"""

import asyncio
import json
from pathlib import Path

from app.data.local_catalog import LocalCatalogStore
from app.integrations.entitysport import EntitySportClient
from app.services.name_match import normalize_name

OUT = Path(__file__).resolve().parents[1] / "app" / "data" / "catalog" / "entitysport_ids.json"

# First names that are the same person's name. Extend when a real miss turns up.
_NICKNAMES = [
    {"steve", "steven", "stephen"},
    {"mitch", "mitchell"},
    {"matt", "matthew"},
    {"tom", "thomas"},
    {"will", "william"},
    {"dan", "daniel"},
    {"josh", "joshua"},
    {"chris", "christopher"},
    {"sam", "samuel"},
    {"alex", "alexander"},
    {"nic", "nick", "nicholas"},
    {"ben", "benjamin"},
    {"jake", "jacob"},
    {"mike", "michael"},
    {"rob", "robert"},
    {"tim", "timothy"},
    {"jim", "jimmy", "james", "jamie"},
    {"ollie", "oliver"},
    {"andy", "andrew"},
    {"joe", "joseph"},
    {"dave", "david"},
    {"pat", "patrick"},
    {"zak", "zac", "zachary"},
]
_GROUP = {name: i for i, group in enumerate(_NICKNAMES) for name in group}


def _same_person_first_name(a: str, b: str) -> bool:
    return a != b and a in _GROUP and _GROUP.get(b) == _GROUP[a]


def nickname_aliases(catalog_names: set[str], ids: dict[str, int]) -> dict[str, int]:
    """catalog name -> pid for names that only differ from one EntitySport name by nickname."""
    aliases: dict[str, int] = {}
    for name in sorted(catalog_names - ids.keys()):
        first, _, rest = name.partition(" ")
        if not rest:
            continue
        matches = {
            pid
            for es_name, pid in ids.items()
            if es_name.partition(" ")[2] == rest
            and _same_person_first_name(first, es_name.partition(" ")[0])
        }
        if len(matches) == 1:
            aliases[name] = matches.pop()
    return aliases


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
    ids = {name: next(iter(p)) for name, p in pids_by_name.items() if len(p) == 1}
    by_pid = {pid: name for name, pid in ids.items()}

    catalog = {
        normalize_name(p["name"])
        for t in LocalCatalogStore().list_tournaments()
        for p in t.get("players") or []
    }
    aliases = nickname_aliases(catalog, ids)
    for name, pid in aliases.items():
        print(f"alias  {name!r:28} -> {by_pid[pid]!r}")

    out = {**ids, **aliases}
    OUT.write_text(json.dumps(out, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {len(ids)} ids + {len(aliases)} aliases to {OUT}")


if __name__ == "__main__":
    asyncio.run(main())
