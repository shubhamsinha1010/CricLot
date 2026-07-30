from app.realtime.reactions import (
    ALLOWED_REACTION_EMOJIS,
    build_reaction_event,
    parse_reaction_message,
    reaction_rate_limiter,
)


def test_parse_reaction_message_allowlist():
    assert parse_reaction_message('{"event":"reaction","emoji":"🔥"}') == "🔥"
    assert parse_reaction_message('{"event":"reaction","emoji":"nope"}') is None
    assert parse_reaction_message("not-json") is None
    assert parse_reaction_message('{"event":"ping"}') is None
    assert "🔥" in ALLOWED_REACTION_EMOJIS


def test_build_reaction_event_shape():
    payload = build_reaction_event("👏")
    assert payload["event"] == "reaction"
    assert payload["emoji"] == "👏"
    assert payload["id"]
    assert "at" in payload


def test_reaction_rate_limiter():
    limiter = reaction_rate_limiter.__class__()
    assert limiter.allow(1) is True
    assert limiter.allow(1) is False
    assert limiter.allow(2) is True
    limiter.forget(1)
    assert limiter.allow(1) is True
