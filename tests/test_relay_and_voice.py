import asyncio
import os

from fastapi.testclient import TestClient

from field_voice.app import create_app
from field_voice.signature import expected_signature
from field_voice.desk import FieldDesk
from field_voice.phrase import extract_output_text, phrase_reply
from field_voice.relay import run_relay
from field_voice.settings import Settings
from field_voice.weather import WeatherClient


def _weather() -> WeatherClient:
    def fetch(url: str) -> dict:
        if "/points/" in url:
            return {"properties": {"forecast": "https://api.weather.gov/grid/forecast"}}
        return {
            "properties": {
                "periods": [
                    {"name": "Tonight", "shortForecast": "Clear", "temperature": 55, "temperatureUnit": "F"}
                ]
            }
        }

    return WeatherClient(fetch=fetch)


def _settings() -> Settings:
    return Settings(
        dev=True,
        public_base_url="https://field-desk.example",
        auth_token="",
        model_mode="desk",
        xai_api_key="",
        xai_base_url="https://api.grok.com/v1",
        xai_model="grok-4.7",
    )


def test_voice_webhook_is_conversation_relay_not_a_menu():
    client = TestClient(create_app(FieldDesk(weather=_weather())))
    response = client.post("/voice", data={"CallSid": "CA1"})
    assert response.status_code == 200
    body = response.text
    assert "<ConversationRelay " in body
    assert 'interruptible="any"' in body
    assert 'applicationReconnect="true"' in body
    assert "wss://field-desk.example/relay" in body
    assert "https://field-desk.example/voice/action" in body
    assert "<Gather" not in body
    assert "<Record" not in body
    assert "<Say" not in body
    action = client.post("/voice/action", data={"CallSid": "CA1"})
    assert "<Hangup" in action.text


def test_signed_webhook_uses_the_public_base_not_the_proxy_url():
    previous = {
        "FIELD_VOICE_DEV": os.environ.get("FIELD_VOICE_DEV"),
        "PUBLIC_BASE_URL": os.environ.get("PUBLIC_BASE_URL"),
        "TWILIO_AUTH_TOKEN": os.environ.get("TWILIO_AUTH_TOKEN"),
    }
    os.environ["FIELD_VOICE_DEV"] = "0"
    os.environ["PUBLIC_BASE_URL"] = "https://tri-countyhempresources.com/field-voice"
    os.environ["TWILIO_AUTH_TOKEN"] = "test-token"
    try:
        params = {"CallSid": "CA1", "From": "+15550001111"}
        signature = expected_signature(
            "https://tri-countyhempresources.com/field-voice/voice",
            params,
            "test-token",
        )
        client = TestClient(create_app(FieldDesk(weather=_weather())))
        response = client.post("/voice", data=params, headers={"X-Twilio-Signature": signature})
        assert response.status_code == 200
        assert "wss://tri-countyhempresources.com/field-voice/relay" in response.text
        bad = client.post("/voice", data=params, headers={"X-Twilio-Signature": "nope"})
        assert bad.status_code == 403
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def test_unsigned_webhook_is_refused_outside_dev_mode():
    previous = os.environ.get("FIELD_VOICE_DEV")
    os.environ["FIELD_VOICE_DEV"] = "0"
    os.environ["TWILIO_AUTH_TOKEN"] = "test-token"
    try:
        client = TestClient(create_app(FieldDesk(weather=_weather())))
        response = client.post("/voice", data={"CallSid": "CA1"})
        assert response.status_code == 403
    finally:
        if previous is None:
            os.environ.pop("FIELD_VOICE_DEV", None)
        else:
            os.environ["FIELD_VOICE_DEV"] = previous
        os.environ.pop("TWILIO_AUTH_TOKEN", None)


def test_partial_prompt_does_not_save_a_note_and_final_prompt_does():
    app = create_app(FieldDesk(weather=_weather()))
    with TestClient(app) as client:
        with client.websocket_connect("/relay") as socket:
            socket.send_json({"type": "setup", "callSid": "CA7", "sessionId": "VX7"})
            socket.send_json({"type": "prompt", "voicePrompt": "hello", "last": False})
            socket.send_json(
                {
                    "type": "prompt",
                    "voicePrompt": "North demo, standing water on the path",
                    "lang": "en-US",
                    "last": True,
                }
            )
            chunks = []
            while True:
                message = socket.receive_json()
                chunks.append(message)
                if message.get("last") is True:
                    break
    spoken = "".join(item.get("token", "") for item in chunks)
    assert "Which demo lot" not in spoken
    assert "standing water on the path" in spoken
    assert "Clear" in spoken
    assert app.state.desk.notes.latest("CA7") is not None


def test_interrupt_stops_later_tokens():
    sent: list[dict] = []
    inbox: asyncio.Queue = asyncio.Queue()

    async def scenario() -> None:
        await inbox.put({"type": "setup", "callSid": "CA8"})
        await inbox.put(
            {
                "type": "prompt",
                "voicePrompt": "North demo, standing water on the path",
                "last": True,
            }
        )

        async def receive() -> dict:
            item = await inbox.get()
            if item is None:
                raise ConnectionError("closed")
            return item

        async def send(message: dict) -> None:
            sent.append(message)
            if len(sent) == 1:
                await inbox.put(
                    {
                        "type": "interrupt",
                        "utteranceUntilInterrupt": "North demo",
                        "durationUntilInterruptMs": 120,
                    }
                )
                await inbox.put(None)
                await asyncio.sleep(0)

        await asyncio.wait_for(run_relay(receive, send, FieldDesk(weather=_weather()), _settings()), timeout=3)

    asyncio.run(scenario())
    assert sent
    assert sent[0]["type"] == "text"
    assert sent[0]["interruptible"] is True
    assert len(sent) < 4
    assert not any(item.get("type") == "end" for item in sent)


def test_unclear_lot_uses_the_model_only_when_the_caller_named_it():
    import json

    from field_voice.relay import StreamGate, outbound_for_prompt

    desk = FieldDesk(weather=_weather())
    settings = Settings(
        dev=True,
        public_base_url="https://field-desk.example",
        auth_token="",
        model_mode="grok",
        xai_api_key="test-key",
        xai_base_url="https://api.grok.com/v1",
        xai_model="grok-4.7",
    )
    calls: list[str] = []

    def post(url: str, body: dict, api_key: str) -> dict:
        calls.append(body["input"])
        if "lot_key" in body["input"]:
            return {
                "output_text": json.dumps(
                    {
                        "lot_key": "north-demo",
                        "evidence": "northern plot",
                        "observation": "standing water on the path",
                    }
                )
            }
        return {"output_text": "North demo. Standing water on the path is noted."}

    messages = outbound_for_prompt(
        desk,
        settings,
        "CA20",
        "The northern plot has standing water on the path",
        StreamGate(),
        post=post,
    )
    spoken = "".join(item.get("token", "") for item in messages)
    assert "noted" in spoken
    note = desk.notes.latest("CA20")
    assert note is not None
    assert note.lot_key == "north-demo"
    assert "standing water on the path" in note.observation
    assert len(calls) == 2

    def invented(url: str, body: dict, api_key: str) -> dict:
        if "lot_key" in body["input"]:
            return {"output_text": json.dumps({"lot_key": "north-demo", "evidence": "high meadow", "observation": "mud"})}
        return {"output_text": "Which lot?"}

    missed = outbound_for_prompt(
        desk,
        settings,
        "CA21",
        "The high meadow has mud",
        StreamGate(),
        post=invented,
    )
    missed_text = "".join(item.get("token", "") for item in missed)
    assert "Which lot" in missed_text
    assert desk.notes.latest("CA21") is None

    def down(url: str, body: dict, api_key: str) -> dict:
        raise OSError("down")

    failed = outbound_for_prompt(
        desk,
        settings,
        "CA22",
        "The northern plot has mud",
        StreamGate(),
        post=down,
    )
    failed_text = "".join(item.get("token", "") for item in failed)
    assert "Which demo lot" in failed_text
    assert desk.notes.latest("CA22") is None


def test_desk_mode_does_not_call_the_model_for_a_missing_lot():
    from field_voice.relay import StreamGate, outbound_for_prompt

    def post(url: str, body: dict, api_key: str) -> dict:
        raise AssertionError("desk mode must not call the model")

    messages = outbound_for_prompt(
        FieldDesk(weather=_weather()),
        _settings(),
        "CA23",
        "standing water",
        StreamGate(),
        post=post,
    )
    spoken = "".join(item.get("token", "") for item in messages)
    assert "Which demo lot" in spoken


def test_phrase_uses_model_text_and_falls_back_when_the_call_fails():
    from field_voice.desk import DeskReply

    reply = DeskReply("North demo. I wrote that note.", {"action": "note", "lot": "North demo"})
    settings = Settings(
        dev=True,
        public_base_url="https://field-desk.example",
        auth_token="",
        model_mode="grok",
        xai_api_key="test-key",
        xai_base_url="https://api.grok.com/v1",
        xai_model="grok-4.7",
    )

    def post(url: str, body: dict, api_key: str) -> dict:
        assert url == "https://api.grok.com/v1/responses"
        assert body["model"] == "grok-4.7"
        assert body["reasoning"] == {"effort": "low"}
        assert api_key == "test-key"
        return {"output_text": "North demo is noted."}

    assert phrase_reply(reply, settings, post=post) == "North demo is noted."
    assert extract_output_text(
        {
            "output": [
                {"type": "reasoning", "content": [{"text": "thinking about the lot"}]},
                {"type": "message", "content": [{"text": "Saved."}]},
            ]
        }
    ) == "Saved."

    def boom(url: str, body: dict, api_key: str) -> dict:
        raise OSError("down")

    assert phrase_reply(reply, settings, post=boom) == reply.text
    assert extract_output_text({"output": [{"content": [{"text": "Saved."}]}]}) == "Saved."
