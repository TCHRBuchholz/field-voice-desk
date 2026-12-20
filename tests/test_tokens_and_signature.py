from field_voice.signature import signature_matches
from field_voice.tokens import speech_pieces, text_messages

KNOWN_URL = "https://field-desk.example/voice"
KNOWN_PARAMS = {"CallSid": "CA1", "From": "+15550001111"}
KNOWN_TOKEN = "test-token"
KNOWN_SIGNATURE = "z3p8r0znxuGO+S7PcViVEWPGHJI="


def test_spaces_stay_on_the_following_token():
    pieces = speech_pieces("Hello world.")
    assert pieces == ["Hello", " world."]
    messages = text_messages("Hello world.")
    assert messages[0]["last"] is False
    assert messages[-1]["last"] is True
    assert all(item["interruptible"] is True and item["preemptible"] is True for item in messages)
    assert "".join(item["token"] for item in messages) == "Hello world."


def test_stop_cuts_the_stream_and_closes_the_turn():
    state = {"n": 0}

    def stopped() -> bool:
        state["n"] += 1
        return state["n"] > 2

    messages = text_messages("one two three four", stopped=stopped)
    assert [item["token"] for item in messages] == ["one", " two"]
    assert messages[-1]["last"] is True


def test_signature_accepts_the_known_vector_and_rejects_a_tamper():
    assert signature_matches(KNOWN_URL, KNOWN_PARAMS, KNOWN_TOKEN, KNOWN_SIGNATURE)
    assert signature_matches(KNOWN_URL, KNOWN_PARAMS, KNOWN_TOKEN, "nope") is False
    assert signature_matches(KNOWN_URL, {"From": "+15550001111", "CallSid": "CA1"}, KNOWN_TOKEN, KNOWN_SIGNATURE)
