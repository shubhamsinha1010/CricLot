"""Parse CSV / Excel player lists into PlayerCreate rows."""

from __future__ import annotations

import csv
import io
from typing import Any

from app.core.enums import PlayerRole
from app.core.exceptions import ValidationAppError
from app.schemas import PlayerCreate

_ROLE_MAP = {
    "bat": PlayerRole.BAT,
    "batsman": PlayerRole.BAT,
    "batter": PlayerRole.BAT,
    "bowl": PlayerRole.BOWL,
    "bowler": PlayerRole.BOWL,
    "all": PlayerRole.AR,
    "ar": PlayerRole.AR,
    "allrounder": PlayerRole.AR,
    "all-rounder": PlayerRole.AR,
    "all rounder": PlayerRole.AR,
    "wk": PlayerRole.WK,
    "wicketkeeper": PlayerRole.WK,
    "wicket-keeper": PlayerRole.WK,
    "wicket keeper": PlayerRole.WK,
}

_HEADER_ALIASES: dict[str, str] = {
    "name": "name",
    "player": "name",
    "player_name": "name",
    "playername": "name",
    "role": "role",
    "type": "role",
    "category": "role",
    "base_price": "base_price",
    "base": "base_price",
    "price": "base_price",
    "baseprice": "base_price",
    "squad_name": "squad_name",
    "squad": "squad_name",
    "team": "squad_name",
    "team_name": "squad_name",
    "franchise": "squad_name",
    "nationality": "nationality",
    "country": "nationality",
    "nation": "nationality",
    "sort_order": "sort_order",
    "order": "sort_order",
    "seq": "sort_order",
    "sequence": "sort_order",
}


def normalize_header(raw: str) -> str | None:
    key = (
        raw.strip()
        .lower()
        .replace("-", "_")
        .replace(" ", "_")
        .replace(".", "")
    )
    return _HEADER_ALIASES.get(key)


def map_role(raw: str | None) -> PlayerRole:
    if not raw:
        return PlayerRole.BAT
    return _ROLE_MAP.get(str(raw).strip().lower(), PlayerRole.BAT)


def _cell(row: dict[str, Any], key: str) -> str:
    value = row.get(key)
    if value is None:
        return ""
    return str(value).strip()


def rows_to_players(rows: list[dict[str, Any]]) -> tuple[list[PlayerCreate], list[str]]:
    players: list[PlayerCreate] = []
    skipped: list[str] = []
    for index, row in enumerate(rows, start=1):
        name = _cell(row, "name")
        if not name:
            skipped.append(f"Row {index}: missing name")
            continue
        if len(name) < 2:
            skipped.append(f"Row {index}: name too short ({name!r})")
            continue

        base_raw = _cell(row, "base_price")
        base_price: int | None = None
        if base_raw:
            try:
                base_price = int(float(base_raw.replace(",", "")))
                if base_price <= 0:
                    raise ValueError
            except ValueError:
                skipped.append(f"Row {index}: invalid base_price ({base_raw!r})")
                continue

        sort_raw = _cell(row, "sort_order")
        sort_order = index
        if sort_raw:
            try:
                sort_order = int(float(sort_raw))
                if sort_order < 0:
                    raise ValueError
            except ValueError:
                skipped.append(f"Row {index}: invalid sort_order ({sort_raw!r})")
                continue

        squad = _cell(row, "squad_name") or None
        nationality = _cell(row, "nationality") or None
        players.append(
            PlayerCreate(
                name=name[:120],
                role=map_role(_cell(row, "role")),
                base_price=base_price,
                sort_order=sort_order,
                squad_name=squad[:80] if squad else None,
                nationality=nationality[:80] if nationality else None,
            )
        )
    return players, skipped


def parse_csv_bytes(data: bytes) -> tuple[list[PlayerCreate], list[str]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Excel on Windows saves CSV as cp1252, not UTF-8.
        text = data.decode("cp1252", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValidationAppError("CSV has no header row")
    mapping = {h: normalize_header(h) for h in reader.fieldnames if h}
    if "name" not in mapping.values():
        raise ValidationAppError(
            "CSV must include a name column (name / player / player_name)"
        )
    rows: list[dict[str, Any]] = []
    for raw in reader:
        mapped: dict[str, Any] = {}
        for header, value in raw.items():
            key = mapping.get(header)
            if key:
                mapped[key] = value
        rows.append(mapped)
    return rows_to_players(rows)


def parse_xlsx_bytes(data: bytes) -> tuple[list[PlayerCreate], list[str]]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise ValidationAppError(
            "Excel import requires openpyxl — install backend deps and retry"
        ) from exc

    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:  # openpyxl raises many types for bad files
        raise ValidationAppError(
            "Could not read the Excel file. Save it again as .xlsx or .csv"
        ) from exc
    sheet = workbook.active
    if sheet is None:
        raise ValidationAppError("Excel file has no sheets")

    rows_iter = sheet.iter_rows(values_only=True)
    try:
        header_row = next(rows_iter)
    except StopIteration as exc:
        raise ValidationAppError("Excel sheet is empty") from exc

    headers = [normalize_header(str(cell)) if cell is not None else None for cell in header_row]
    if "name" not in headers:
        raise ValidationAppError(
            "Excel must include a name column (name / player / player_name)"
        )

    rows: list[dict[str, Any]] = []
    for raw in rows_iter:
        mapped: dict[str, Any] = {}
        empty = True
        for key, value in zip(headers, raw, strict=False):
            if key is None:
                continue
            if value is not None and str(value).strip():
                empty = False
            mapped[key] = value
        if not empty:
            rows.append(mapped)
    return rows_to_players(rows)


def parse_player_upload(
    *, filename: str, data: bytes
) -> tuple[list[PlayerCreate], list[str]]:
    if not data:
        raise ValidationAppError("Uploaded file is empty")
    lower = filename.lower()
    if lower.endswith(".csv") or lower.endswith(".txt"):
        return parse_csv_bytes(data)
    if lower.endswith(".xlsx"):
        return parse_xlsx_bytes(data)
    if lower.endswith(".xls"):
        raise ValidationAppError("Legacy .xls is not supported — save as .xlsx or .csv")
    raise ValidationAppError("Unsupported file type — upload a .csv or .xlsx file")
