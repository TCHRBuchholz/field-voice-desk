"""Ask grok-4.7 only when the phrase list did not name a lot.

The model may select a lot only when the caller said that direction.
A failed call, a second lot, or an unanchored answer leaves the desk question in place.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from urllib.error import URLError

from field_voice.lots import normalize
from field_voice.phrase import _post_json, extract_output_text
from field_voice.settings import Settings

_DIRECTIONS = {
    "north-demo": "north",
    "south-demo": "south",
    "east-demo": "east",
}


def resolve_unclear(
    utterance: str,
    settings: Settings,
    post: Callable[[str, dict, str], dict] | None = None,
) -> dict | None:
    use_model = settings.model_mode == "grok" or (
        settings.model_mode == "auto" and bool(settings.xai_api_key)
    )
    if settings.model_mode == "desk" or not use_model or not settings.xai_api_key:
        return None
    instruction = (
        "Map one phone utterance to a field desk. "
        "Allowed lot_key values are only north-demo, south-demo, and east-demo. "
        "Return one JSON object with keys lot_key, evidence, and observation. "
        "evidence is the exact words the caller used for the lot they kept. "
        "If they correct themselves, evidence is the lot they kept, not the one they rejected. "
        "observation is what they saw, without the lot name. Use an empty string when they reported nothing. "
        "Do not invent a lot or a sighting. No markdown.\n"
        f"Utterance: {(utterance or '').strip()[:500]}"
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
        raw = extract_output_text(payload)
    except (URLError, TimeoutError, ValueError, OSError, json.JSONDecodeError):
        return None
    return _accepted(utterance, raw)


def _accepted(utterance: str, raw: str) -> dict | None:
    parsed = _json_object(raw)
    if parsed is None:
        return None
    lot_key = _lot_key(str(parsed.get("lot_key") or ""))
    evidence = str(parsed.get("evidence") or "")
    if not _anchored(utterance, lot_key, evidence):
        return None
    observation = _observation_without_evidence(str(parsed.get("observation") or ""), evidence)
    return {"lot_key": lot_key, "observation": observation}


def _json_object(text: str) -> dict | None:
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        payload = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    return payload


def _lot_key(value: str) -> str:
    raw = " ".join(re.sub(r"[^a-z0-9]+", " ", value.lower()).split())
    compact = raw.replace(" ", "-")
    if compact in _DIRECTIONS:
        return compact
    hits = [
        key
        for key, direction in _DIRECTIONS.items()
        if any(word.startswith(direction) for word in raw.split())
    ]
    if len(hits) == 1:
        return hits[0]
    return ""


def _anchored(utterance: str, lot_key: str, evidence: str) -> bool:
    direction = _DIRECTIONS.get(lot_key)
    if not direction:
        return False
    ev = " ".join(re.sub(r"[^a-z0-9]+", " ", evidence.lower()).split())
    if not ev or not any(word.startswith(direction) for word in ev.split()):
        return False
    flat = normalize(utterance)
    needle = f" {ev} "
    at = flat.find(needle)
    if at < 0:
        return False
    window = flat[:at].split()[-3:]
    return "not" not in window


def _observation_without_evidence(observation: str, evidence: str) -> str:
    cleaned = observation
    ev = evidence.strip()
    if ev:
        cleaned = re.sub(re.escape(ev), " ", cleaned, count=1, flags=re.IGNORECASE)
    return " ".join(cleaned.split())[:240]
