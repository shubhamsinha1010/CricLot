from fastapi import APIRouter

from app.api.v1 import auctions, auth, catalog, players, points, rooms, tournaments, ws

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth.router)
api_router.include_router(rooms.router)
api_router.include_router(tournaments.router)
api_router.include_router(players.router)
api_router.include_router(auctions.router)
api_router.include_router(points.router)
api_router.include_router(catalog.router)
api_router.include_router(ws.router)
