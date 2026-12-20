"""Optional grok-4.7 phrasing. The desk facts stay the source of the reply."""

from __future__ import annotations

import json
from collections.abc import Callable
from urllib.error import URLError
from urllib.request import Request, urlopen

from field_voice.desk import DeskReply
from field_voice.settings import Settings


def _post_json(url: str, body: dict, api_key: str) -> dict:
    request = Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urlopen(request, timeout=8) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("model payload was not an object")
    return payload


def extract_output_text(payload: dict) -> str:
    direct = payload.get("output_text")
    if isinstance(direct, str) and direct.strip():
        return direct.strip()
    chunks: list[str] = []
    for item in payload.get("output") or []:
        if not isinstance(item, dict) or item.get("type") == "reasoning":
            continue
        content = item.get("content")
        if isinstance(content, str) and content.strip():
            chunks.append(content.strip())
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, dict):
                    text = part.get("text") or part.get("output_text")
                    if isinstance(text, str) and text.strip():
                        chunks.append(text.strip())
    return " ".join(chunks).strip()


def phrase_reply(
    reply: DeskReply,
    settings: Settings,
    post: Callable[[str, dict, str], dict] | None = None,
) -> str:
    """Return spoken text. Model mode never replaces a failed call with silence."""
    use_model = settings.model_mode == "grok" or (
        settings.model_mode == "auto" and bool(settings.xai_api_key)
    )
    if settings.model_mode == "desk" or not use_model:
        return reply.text
    if not settings.xai_api_key:
        return reply.text
    instruction = (
        "Speak one or two short sentences for a phone field desk. "
        "Use only the facts in this JSON. Include the lot, the observation, and the weather when they are present. "
        "Do not add places, prices, phone numbers, or names that are not in the facts. "
        "If action is end, close the call.\n"
        + json.dumps({"fallback": reply.text, **reply.facts}, ensure_ascii=True)
    )
    sender = post or _post_json
    try:
        payload = sender(
            settings.xai_base_url + "/responses",
            {
                "model": settings.xai_model,
                "input": instruction,
                "reasoning": {"effort": "low"},
                "max_output_tokens": 200,
            },
            settings.xai_api_key,
        )
        spoken = extract_output_text(payload)
    except (URLError, TimeoutError, ValueError, OSError, json.JSONDecodeError):
        return reply.text
    return spoken or reply.text
