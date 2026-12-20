"""Conversation Relay session loop. Answer only a finished caller turn."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable

from field_voice.desk import FieldDesk
from field_voice.phrase import phrase_reply
from field_voice.settings import Settings
from field_voice.tokens import end_message, text_messages
from field_voice.understand import resolve_unclear


class StreamGate:
    def __init__(self) -> None:
        self.stopped = False

    def interrupt(self) -> None:
        self.stopped = True

    def reset(self) -> None:
        self.stopped = False


def outbound_for_prompt(
    desk: FieldDesk,
    settings: Settings,
    call_sid: str,
    voice_prompt: str,
    gate: StreamGate,
    post=None,
) -> list[dict]:
    gate.reset()
    reply = desk.turn(call_sid, voice_prompt)
    if reply.facts.get("action") == "ask_lot":
        resolved = resolve_unclear(voice_prompt, settings, post=post)
        if resolved:
            applied = desk.turn_resolved(call_sid, resolved["lot_key"], resolved.get("observation") or "")
            if applied is not None:
                reply = applied
    spoken = phrase_reply(reply, settings, post=post)
    messages = text_messages(spoken, stopped=lambda: gate.stopped)
    if reply.end_session:
        reason = json.dumps({"reason": "caller finished"})
        messages.append(end_message(reason))
    return messages


async def run_relay(
    receive: Callable[[], Awaitable[dict]],
    send: Callable[[dict], Awaitable[None]],
    desk: FieldDesk,
    settings: Settings,
) -> None:
    """Read Twilio events and speak. An interrupt arriving mid-reply stops later tokens."""
    incoming_queue: asyncio.Queue = asyncio.Queue()

    async def reader() -> None:
        while True:
            try:
                message = await receive()
            except Exception:
                await incoming_queue.put(None)
                return
            await incoming_queue.put(message)

    reader_task = asyncio.create_task(reader())
    call_sid = ""
    gate = StreamGate()
    try:
        while True:
            incoming = await incoming_queue.get()
            if incoming is None:
                return
            if not isinstance(incoming, dict):
                continue
            kind = incoming.get("type")
            if kind == "setup":
                call_sid = str(incoming.get("callSid") or incoming.get("sessionId") or call_sid)
                continue
            if kind == "interrupt":
                gate.interrupt()
                continue
            if kind != "prompt" or incoming.get("last") is not True:
                continue
            call_sid = call_sid or "session"
            messages = outbound_for_prompt(
                desk,
                settings,
                call_sid,
                str(incoming.get("voicePrompt") or ""),
                gate,
            )
            for message in messages:
                if await _interrupted(incoming_queue, gate):
                    break
                if message.get("type") == "text" and gate.stopped:
                    break
                await send(message)
                await asyncio.sleep(0)
    finally:
        reader_task.cancel()


async def _interrupted(queue: asyncio.Queue, gate: StreamGate) -> bool:
    if gate.stopped:
        return True
    while True:
        try:
            nxt = queue.get_nowait()
        except asyncio.QueueEmpty:
            return False
        if nxt is None:
            gate.interrupt()
            await queue.put(None)
            return True
        if isinstance(nxt, dict) and nxt.get("type") == "interrupt":
            gate.interrupt()
            return True
        if isinstance(nxt, dict) and nxt.get("type") == "prompt" and nxt.get("last") is True:
            gate.interrupt()
            await queue.put(nxt)
            return True
        # Drop partial prompts and notices that arrive while we are speaking.
