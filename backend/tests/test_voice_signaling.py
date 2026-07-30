from app.realtime.voice import parse_voice_message


def test_parse_voice_join_leave_signal():
    join = parse_voice_message(
        '{"event":"voice","type":"join","peer_id":"abc","name":"Owls"}'
    )
    assert join == {
        "event": "voice",
        "type": "join",
        "peer_id": "abc",
        "name": "Owls",
    }

    leave = parse_voice_message('{"event":"voice","type":"leave","peer_id":"abc"}')
    assert leave == {"event": "voice", "type": "leave", "peer_id": "abc"}

    signal = parse_voice_message(
        '{"event":"voice","type":"signal","peer_id":"a","to":"b","data":{"sdp":{"type":"offer","sdp":"v=0"}}}'
    )
    assert signal is not None
    assert signal["type"] == "signal"
    assert signal["to"] == "b"


def test_parse_voice_rejects_junk():
    assert parse_voice_message("not-json") is None
    assert parse_voice_message('{"event":"reaction"}') is None
    assert parse_voice_message('{"event":"voice","type":"join"}') is None
    assert (
        parse_voice_message(
            '{"event":"voice","type":"signal","peer_id":"a","to":"b","data":"nope"}'
        )
        is None
    )
