import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import api_router
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.db.bootstrap import prepare_database
from app.db.session import engine
from app.models import *  # noqa: F401,F403 — register metadata

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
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
    }.get(exc.code, 400)
    return JSONResponse(
        status_code=status,
        content={"detail": exc.message, "code": exc.code},
    )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
