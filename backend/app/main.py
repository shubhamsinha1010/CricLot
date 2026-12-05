import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.db.bootstrap import prepare_database
from app.db.session import engine
from app.models import *  # noqa: F401,F403 — register metadata

logger = logging.getLogger(__name__)
settings = get_settings()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "camera=(), microphone=(self), geolocation=()"
        )
        # Only force HTTPS headers when not local debug (tunnels/prod terminate TLS)
        if not settings.debug:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response


@asynccontextmanager
async def lifespan(_: FastAPI):
    if not settings.debug and settings.is_default_jwt_secret:
        raise RuntimeError(
            "JWT_SECRET is still the default. Set a strong secret before "
            "running with DEBUG=false (public / always-on deploy)."
        )
    if settings.is_default_jwt_secret:
        logger.warning(
            "JWT_SECRET is the default dev value — change it before any public URL"
        )
    if settings.expose_password_reset_token:
        logger.warning(
            "EXPOSE_PASSWORD_RESET_TOKEN is on — reset codes appear in API responses "
            "(OK for friend-group MVP; set false for public deploy)"
        )

    async with engine.begin() as conn:
        await prepare_database(conn)
    logger.info("Database ready (%s)", settings.database_url.split("://")[0])

    from app.db.session import SessionLocal
    from app.services.auction_engine import AuctionEngine

    async with SessionLocal() as session:
        restored = await AuctionEngine(session).restore_timers()
        await session.commit()
    if restored:
        logger.info("Restored timers for %s live auction(s)", restored)

    yield
    await engine.dispose()


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    status = {
        "not_found": 404,
        "forbidden": 403,
        "conflict": 409,
        "validation_error": 422,
        "auction_rule": 400,
        "catalog_provider_error": 502,
        "rate_limited": 429,
    }.get(exc.code, 400)
    headers = {"Retry-After": "60"} if exc.code == "rate_limited" else None
    return JSONResponse(
        status_code=status,
        content={"detail": exc.message, "code": exc.code},
        headers=headers,
    )


@app.exception_handler(ValidationError)
async def model_error_handler(_: Request, exc: ValidationError) -> JSONResponse:
    # Models built inside services (file import) would otherwise surface as a 500.
    errors = [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
