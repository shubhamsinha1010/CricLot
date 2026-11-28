"""Map tournaments to UI theme keys (e.g. BBL night)."""

from __future__ import annotations

import re

# Local catalog competition ids → frontend theme slug.
_CATALOG_THEMES: dict[int, str] = {
    2026004: "bbl",  # Big Bash League
}

_NOTES_CATALOG_RE = re.compile(r"local catalog #(\d+)", re.IGNORECASE)


def resolve_league_theme(*, name: str | None, notes: str | None) -> str | None:
    """Return a theme slug for the frontend, or None for the default look."""
    match = _NOTES_CATALOG_RE.search(notes or "")
    if match:
        theme = _CATALOG_THEMES.get(int(match.group(1)))
        if theme:
            return theme

    label = (name or "").lower()
    if "bbl" in label or "big bash" in label:
        return "bbl"
    return None
