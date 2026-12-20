"""Split speech into Conversation Relay text tokens without dropping spaces."""

from __future__ import annotations

from collections.abc import Callable


def speech_pieces(text: str) -> list[str]:
    """Keep the space between words on the following piece, matching Twilio's stream example."""
    if text is None:
        return []
    stripped = text.strip()
    if not stripped:
        return []
    parts = stripped.split(" ")
    pieces: list[str] = []
    for index, part in enumerate(parts):
        if index == 0:
            if part:
                pieces.append(part)
            continue
        pieces.append(" " + part)
    return pieces or [stripped]


def text_messages(text: str, stopped: Callable[[], bool] | None = None) -> list[dict]:
    pieces = speech_pieces(text)
    messages: list[dict] = []
    for index, piece in enumerate(pieces):
        if stopped and stopped():
            break
        messages.append(
            {
                "type": "text",
                "token": piece,
                "last": index == len(pieces) - 1,
                "interruptible": True,
                "preemptible": True,
            }
        )
    if messages and stopped and stopped():
        # A stop that lands on the final piece still marks the last sent token as final
        # so Conversation Relay does not wait for a token that will never arrive.
        messages[-1]["last"] = True
    return messages


def end_message(reason: str) -> dict:
    return {"type": "end", "handoffData": reason}
