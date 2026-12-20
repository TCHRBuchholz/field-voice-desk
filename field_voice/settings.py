"""Environment settings. Read on each call so tests can change the process env."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    dev: bool
    public_base_url: str
    auth_token: str
    model_mode: str
    xai_api_key: str
    xai_base_url: str
    xai_model: str

    @property
    def http_base(self) -> str:
        return self.public_base_url.rstrip("/")

    @property
    def relay_ws_url(self) -> str:
        base = self.http_base
        if base.startswith("https://"):
            return "wss://" + base[len("https://") :] + "/relay"
        if base.startswith("http://"):
            return "ws://" + base[len("http://") :] + "/relay"
        return "wss://" + base + "/relay"

    @property
    def action_url(self) -> str:
        return self.http_base + "/voice/action"

    @property
    def voice_url(self) -> str:
        return self.http_base + "/voice"


def get_settings() -> Settings:
    dev_raw = (os.environ.get("FIELD_VOICE_DEV") or "").strip().lower()
    return Settings(
        dev=dev_raw in {"1", "true", "yes", "on"},
        public_base_url=(os.environ.get("PUBLIC_BASE_URL") or "http://127.0.0.1:8080").strip(),
        auth_token=(os.environ.get("TWILIO_AUTH_TOKEN") or "").strip(),
        model_mode=(os.environ.get("FIELD_VOICE_MODEL") or "auto").strip().lower(),
        xai_api_key=(os.environ.get("XAI_API_KEY") or "").strip(),
        xai_base_url=(os.environ.get("XAI_BASE_URL") or "https://api.grok.com/v1").strip().rstrip("/"),
        xai_model=(os.environ.get("XAI_MODEL") or "grok-4.7").strip(),
    )
