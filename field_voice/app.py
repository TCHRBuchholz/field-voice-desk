"""HTTP voice webhook and Conversation Relay WebSocket. Not the production IVR."""

from __future__ import annotations

from urllib.parse import parse_qsl

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import PlainTextResponse, Response

from field_voice.desk import FieldDesk
from field_voice.relay import run_relay
from field_voice.settings import get_settings
from field_voice.signature import signature_matches
from field_voice.twiml import conversation_relay_twiml, hangup_twiml


def create_app(desk: FieldDesk | None = None) -> FastAPI:
    app = FastAPI(title="Field voice desk", version="0.1.0")
    app.state.desk = desk or FieldDesk()

    @app.get("/health")
    def health() -> dict:
        settings = get_settings()
        model = "desk"
        if settings.xai_api_key and settings.model_mode in {"grok", "auto"}:
            model = settings.xai_model
        return {"ok": True, "relay": "conversation-relay", "model": model}

    @app.post("/voice")
    async def voice(request: Request) -> Response:
        settings = get_settings()
        raw = (await request.body()).decode("utf-8", errors="replace")
        params = {key: value for key, value in parse_qsl(raw, keep_blank_values=True)}
        if not _authorized(settings, _public_url(settings, "/voice"), params, request.headers.get("X-Twilio-Signature", "")):
            return PlainTextResponse("forbidden", status_code=403)
        xml = conversation_relay_twiml(relay_url=settings.relay_ws_url, action_url=settings.action_url)
        return Response(content=xml, media_type="text/xml")

    @app.post("/voice/action")
    async def voice_action(request: Request) -> Response:
        settings = get_settings()
        raw = (await request.body()).decode("utf-8", errors="replace")
        params = {key: value for key, value in parse_qsl(raw, keep_blank_values=True)}
        if not _authorized(settings, _public_url(settings, "/voice/action"), params, request.headers.get("X-Twilio-Signature", "")):
            return PlainTextResponse("forbidden", status_code=403)
        return Response(content=hangup_twiml(), media_type="text/xml")

    @app.websocket("/relay")
    async def relay(socket: WebSocket) -> None:
        settings = get_settings()
        signature = socket.headers.get("x-twilio-signature", "")
        if not _socket_allowed(settings, settings.relay_ws_url, signature):
            await socket.close(code=1008)
            return
        await socket.accept()

        async def receive() -> dict:
            return await socket.receive_json()

        async def send(message: dict) -> None:
            await socket.send_json(message)

        await run_relay(receive, send, app.state.desk, settings)

    return app


def _public_url(settings, path: str) -> str:
    """Twilio signs the public URL, which a reverse proxy does not put on request.url."""
    return settings.http_base.rstrip("/") + path


def _authorized(settings, url: str, params: dict[str, str], signature: str) -> bool:
    if settings.dev:
        return True
    return signature_matches(url, params, settings.auth_token, signature)


def _socket_allowed(settings, url: str, signature: str) -> bool:
    if settings.dev:
        return True
    return signature_matches(url, {}, settings.auth_token, signature)


app = create_app()
