"""In-process sliding-window rate limits (single-worker MVP).

Volumetric DDoS still needs Cloudflare (or similar) in front of the origin.
These limits stop casual abuse of auth, bids, uploads, and WebSockets.
"""

from __future__ import annotations

import re
import time
from collections import defaultdict
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request, WebSocket

from app.core.config import Settings, get_settings
from app.core.exceptions import RateLimitError

# bucket -> timestamps (monotonic)
_hits: dict[str, list[float]] = defaultdict(list)


def client_ip(request: Request) -> str:
    """Best-effort client IP (Cloudflare / reverse proxy aware)."""
    cf = request.headers.get("cf-connecting-ip")
    if cf:
        return cf.strip()
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def websocket_client_ip(websocket: WebSocket) -> str:
    cf = websocket.headers.get("cf-connecting-ip")
    if cf:
        return cf.strip()
    forwarded = websocket.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if websocket.client and websocket.client.host:
        return websocket.client.host
    return "unknown"


def allow(key: str, limit: int, window_seconds: float) -> bool:
    now = time.monotonic()
    bucket = _hits[key]
    cutoff = now - window_seconds
    # Drop expired entries from the front
    i = 0
    while i < len(bucket) and bucket[i] < cutoff:
        i += 1
    if i:
        del bucket[:i]
    if len(bucket) >= limit:
        return False
    bucket.append(now)
    return True


def enforce(bucket: str, limit: int, window_seconds: float = 60.0) -> Callable:
    async def _dep(request: Request) -> None:
        ip = client_ip(request)
        if not allow(f"{bucket}:{ip}", limit, window_seconds):
            raise RateLimitError("Too many requests — slow down and try again")

    return _dep


LimitAuth = Annotated[None, Depends(enforce("auth", 30, 60))]
LimitBids = Annotated[None, Depends(enforce("bids", 90, 60))]
LimitCreate = Annotated[None, Depends(enforce("create", 15, 60))]
LimitUpload = Annotated[None, Depends(enforce("upload", 10, 60))]
LimitJoin = Annotated[None, Depends(enforce("join", 30, 60))]
LimitGlobalApi = Annotated[None, Depends(enforce("api", 600, 60))]


def origin_allowed(origin: str | None, settings: Settings | None = None) -> bool:
    """Allow missing Origin (non-browser); otherwise match CORS allowlist/regex."""
    if not origin:
        return True
    cfg = settings or get_settings()
    if origin in cfg.cors_origins:
        return True
    pattern = cfg.cors_origin_regex
    if pattern:
        try:
            return re.fullmatch(pattern, origin) is not None
        except re.error:
            return False
    return False


def check_ws_connect(websocket: WebSocket, settings: Settings | None = None) -> None:
    cfg = settings or get_settings()
    origin = websocket.headers.get("origin")
    if not origin_allowed(origin, cfg):
        raise RateLimitError("Origin not allowed")
    ip = websocket_client_ip(websocket)
    if not allow(f"ws-connect:{ip}", 40, 60):
        raise RateLimitError("Too many WebSocket connections")


def check_ws_message(connection_id: int) -> bool:
    return allow(f"ws-msg:{connection_id}", 180, 60)
