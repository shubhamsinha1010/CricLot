import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.db.session import SessionLocal
from app.realtime.hub import auction_hub
from app.services.auction_engine import AuctionEngine

logger = logging.getLogger(__name__)

router = APIRouter(tags=["realtime"])


@router.websocket("/ws/auctions/{auction_id}")
async def auction_ws(websocket: WebSocket, auction_id: int) -> None:
    await auction_hub.connect(auction_id, websocket)
    try:
        async with SessionLocal() as session:
            engine = AuctionEngine(session)
            state = await engine.get_state(auction_id)
            await websocket.send_json(
                {"event": "snapshot", "state": state.model_dump(mode="json")}
            )

        while True:
            # Keep-alive / ignore client messages for MVP (bids go over HTTP)
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WebSocket error for auction %s", auction_id)
    finally:
        await auction_hub.disconnect(auction_id, websocket)
