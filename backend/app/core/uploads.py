"""Shared upload size caps."""

from __future__ import annotations

from fastapi import UploadFile

from app.core.exceptions import ValidationAppError

# Player CSV/XLSX imports — plenty for MVP squads, blocks memory bombs
MAX_UPLOAD_BYTES = 2 * 1024 * 1024


async def read_upload_capped(
    file: UploadFile,
    *,
    max_bytes: int = MAX_UPLOAD_BYTES,
) -> bytes:
    data = await file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValidationAppError(
            f"File too large (max {max_bytes // (1024 * 1024)}MB)"
        )
    return data
