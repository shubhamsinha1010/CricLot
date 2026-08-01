import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.config import get_settings
from app.core.exceptions import RateLimitError
from app.core.rate_limit import check_ws_connect, check_ws_message
from app.db.session import SessionLocal
from app.realtime.chat import (
    accept_chat,
    build_chat_history_event,
    chat_rate_limiter,
    parse_chat_message,
)
from app.realtime.hub import auction_hub
from app.realtime.reactions import (
    build_reaction_event,
    parse_reaction_message,
    reaction_rate_limiter,
)
from app.realtime.voice import parse_voice_message
from app.services.auction_engine import AuctionEngine

logger = logging.getLogger(__name__)

router = APIRouter(tags=["realtime"])


@router.websocket("/ws/auctions/{auction_id}")
async def auction_ws(websocket: WebSocket, auction_id: int) -> None:
    try:
        check_ws_connect(websocket, get_settings())
    except RateLimitError as exc:
        await websocket.close(code=1008, reason=str(exc.message)[:100])
        return

    await auction_hub.connect(auction_id, websocket)
    connection_id = id(websocket)
    voice_peer_id: str | None = None
    try:
        async with SessionLocal() as session:
            engine = AuctionEngine(session)
            state = await engine.get_state(auction_id)
            await websocket.send_json(
                {"event": "snapshot", "state": state.model_dump(mode="json")}
            )
        await websocket.send_json(build_chat_history_event(auction_id))

        while True:
            raw = await websocket.receive_text()
            if not check_ws_message(connection_id):
                continue

            emoji = parse_reaction_message(raw)
            if emoji is not None:
                if not reaction_rate_limiter.allow(connection_id):
                    continue
                await auction_hub.broadcast(auction_id, build_reaction_event(emoji))
                continue

            chat = parse_chat_message(raw)
            if chat is not None:
                if not chat_rate_limiter.allow(connection_id):
                    continue
                event = accept_chat(
                    auction_id, text=chat["text"], name=chat["name"]
                )
                await auction_hub.broadcast(auction_id, event)
                continue

            voice = parse_voice_message(raw)
            if voice is None:
                continue
            if voice["type"] == "join":
                voice_peer_id = voice["peer_id"]
                await auction_hub.register_voice_peer(
                    auction_id, voice_peer_id, websocket
                )
                await auction_hub.broadcast(auction_id, voice)
            elif voice["type"] == "leave":
                if voice["peer_id"] == voice_peer_id:
                    await auction_hub.unregister_voice_peer(
                        auction_id, voice_peer_id
                    )
                    voice_peer_id = None
                await auction_hub.broadcast(auction_id, voice)
            elif voice["type"] == "signal":
                await auction_hub.send_to_voice_peer(
                    auction_id, voice["to"], voice
                )
            else:
                await auction_hub.broadcast(auction_id, voice)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("WebSocket error for auction %s", auction_id)
    finally:
        if voice_peer_id is not None:
            try:
                await auction_hub.unregister_voice_peer(auction_id, voice_peer_id)
                await auction_hub.broadcast(
                    auction_id,
                    {
                        "event": "voice",
                        "type": "leave",
                        "peer_id": voice_peer_id,
                    },
                )
            except Exception:
                logger.debug("voice leave broadcast failed", exc_info=True)
        reaction_rate_limiter.forget(connection_id)
        chat_rate_limiter.forget(connection_id)
        await auction_hub.disconnect(auction_id, websocket)
