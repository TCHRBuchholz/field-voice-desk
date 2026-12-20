"""Twilio request signature check. The auth token never leaves this process."""

from __future__ import annotations

import base64
import hashlib
import hmac


def expected_signature(url: str, params: dict[str, str], token: str) -> str:
    material = url + "".join(key + params[key] for key in sorted(params))
    digest = hmac.new(token.encode("utf-8"), material.encode("utf-8"), hashlib.sha1).digest()
    return base64.b64encode(digest).decode("ascii")


def signature_matches(url: str, params: dict[str, str], token: str, provided: str) -> bool:
    if not token or not provided:
        return False
    expected = expected_signature(url, params, token)
    return hmac.compare_digest(expected, provided.strip())
