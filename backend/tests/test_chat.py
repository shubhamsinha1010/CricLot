from app.realtime.chat import (
    ChatRoomStore,
    accept_chat,
    build_chat_history_event,
    parse_chat_message,
)


def test_parse_chat_message_ok():
    parsed = parse_chat_message(
        '{"event":"chat","text":"  hello   world  ","name":"Night Owls"}'
    )
    assert parsed == {"text": "hello world", "name": "Night Owls"}


def test_parse_chat_rejects_empty_and_too_long():
    assert parse_chat_message('{"event":"chat","text":"   "}') is None
    assert parse_chat_message('{"event":"reaction","emoji":"🔥"}') is None
    assert (
        parse_chat_message(
            '{"event":"chat","text":"' + ("x" * 300) + '","name":"A"}'
        )
        is None
    )


def test_parse_chat_defaults_name():
    parsed = parse_chat_message('{"event":"chat","text":"hi"}')
    assert parsed == {"text": "hi", "name": "Guest"}


def test_chat_store_ring_and_history():
    store = ChatRoomStore()
    for i in range(85):
        store.append(1, {"event": "chat", "id": str(i), "text": str(i)})
    history = store.history(1)
    assert len(history) == 80
    assert history[0]["id"] == "5"
    assert history[-1]["id"] == "84"
    assert store.history(99) == []


def test_accept_chat_and_history_event():
    # Use a fresh auction id to avoid clobbering other tests' process store
    auction_id = 9_001_234
    event = accept_chat(auction_id, text="Sold!", name="Host")
    assert event["event"] == "chat"
    assert event["text"] == "Sold!"
    assert event["name"] == "Host"
    assert "id" in event and "at" in event
    hist = build_chat_history_event(auction_id)
    assert hist["event"] == "chat_history"
    assert hist["messages"][-1]["text"] == "Sold!"
