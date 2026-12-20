"""Field desk turns. Facts are decided here. A model may only phrase them."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from field_voice.lots import DemoLot, find_lot, lot_by_key, strip_lot_mentions
from field_voice.notes import NoteBook
from field_voice.weather import WeatherClient, WeatherError

_FILLER = re.compile(
    r"\b(i saw|i see|we saw|there is|there are|there's|note that|please note|reporting|report|wait|actually|instead|i meant|scratch that|sorry)\b",
    re.IGNORECASE,
)
_GOODBYE = re.compile(
    r"\b(goodbye|good bye|hang up|bye|that's all|that is all|we are done|we're done|that is it|that's it)\b",
    re.IGNORECASE,
)
_READ_WORDS = re.compile(
    r"\b(read|repeat|that|the|note|notes|back|last|what|did|i|say|said|report|please|me)\b",
    re.IGNORECASE,
)
_READ = re.compile(r"\b(read|repeat|what did i (say|report)|last note)\b", re.IGNORECASE)
_WEATHER = re.compile(r"\b(weather|forecast|temperature)\b", re.IGNORECASE)
_CLOSING_WORDS = re.compile(
    r"\b(goodbye|good bye|bye|hang up|that's all|that is all|we are done|we're done|that is it|that's it)\b",
    re.IGNORECASE,
)


@dataclass
class DeskReply:
    text: str
    facts: dict
    end_session: bool = False


@dataclass
class _Call:
    pending_lot: DemoLot | None = None
    last_lot: DemoLot | None = None


@dataclass
class FieldDesk:
    notes: NoteBook = field(default_factory=NoteBook)
    weather: WeatherClient = field(default_factory=WeatherClient)
    calls: dict[str, _Call] = field(default_factory=dict)

    def turn(self, call_sid: str, utterance: str) -> DeskReply:
        call = self.calls.setdefault(call_sid, _Call())
        text = " ".join((utterance or "").split())
        if not text:
            return self._reply("I did not catch that. Name a demo lot and what you saw.", {})
        closing = _GOODBYE.search(text) is not None
        match = find_lot(text)
        named = match[0] if match else None
        observation = _observation(text)
        report = _report(observation)
        lot = named or call.pending_lot or (call.last_lot if report else None)

        if _read_only(text, report):
            latest = self.notes.latest(call_sid)
            if latest is None:
                return self._reply("There is no note on this call yet. Name a demo lot and what you saw.", {"action": "read", "note": None})
            spoken = f"The last note for {latest.lot_spoken} says {latest.observation}."
            if closing:
                spoken = f"{spoken} Goodbye."
            return DeskReply(spoken, {"action": "read", "lot": latest.lot_spoken, "observation": latest.observation}, end_session=closing)
        if closing and not report:
            latest = self.notes.latest(call_sid)
            if latest:
                spoken = f"The note for {latest.lot_spoken} is saved. Goodbye."
            else:
                spoken = "Goodbye."
            return DeskReply(spoken, {"action": "end"}, end_session=True)
        if lot is None:
            return self._reply(
                "Which demo lot? North demo, South demo, or East demo.",
                {"action": "ask_lot"},
            )
        call.last_lot = lot
        call.pending_lot = lot
        wants_weather = _WEATHER.search(text) is not None
        if wants_weather and not report:
            weather = self._weather_clause()
            spoken = f"{lot.spoken}. {weather}"
            return self._reply(spoken, {"action": "weather", "lot": lot.spoken, "weather": weather})
        if not report:
            return self._reply(
                f"{lot.spoken}. What did you see?",
                {"action": "ask_observation", "lot": lot.spoken},
            )
        return self._save(call_sid, call, lot, report, closing)

    def turn_resolved(self, call_sid: str, lot_key: str, observation: str) -> DeskReply | None:
        """Apply a lot and observation chosen by the model after the phrase list missed."""
        lot = lot_by_key(lot_key)
        if lot is None:
            return None
        call = self.calls.setdefault(call_sid, _Call())
        call.last_lot = lot
        call.pending_lot = lot
        report = _report(observation)
        if not report:
            return self._reply(
                f"{lot.spoken}. What did you see?",
                {"action": "ask_observation", "lot": lot.spoken},
            )
        return self._save(call_sid, call, lot, report, closing=False)

    def _save(self, call_sid: str, call: _Call, lot: DemoLot, report: str, closing: bool) -> DeskReply:
        note = self.notes.add(call_sid, lot.key, lot.spoken, report)
        call.pending_lot = None
        weather = self._weather_clause()
        spoken = (
            f"{lot.spoken}. You reported {note.observation}. "
            f"I wrote that note. {weather}"
        )
        if closing:
            spoken = f"{spoken} Goodbye."
        return DeskReply(
            spoken,
            {
                "action": "note",
                "lot": lot.spoken,
                "observation": note.observation,
                "weather": weather,
            },
            end_session=closing,
        )

    def _weather_clause(self) -> str:
        try:
            return "Field weather: " + self.weather.speak()
        except WeatherError:
            return "I could not read the field weather just now."

    @staticmethod
    def _reply(text: str, facts: dict) -> DeskReply:
        return DeskReply(text=text, facts=facts)


def _observation(text: str) -> str:
    cleaned = strip_lot_mentions(text)
    cleaned = _FILLER.sub(" ", cleaned)
    cleaned = re.sub(r"[,.!?]", " ", cleaned)
    return " ".join(cleaned.split())


def _report(observation: str) -> str:
    """Empty when the caller only asked for weather. Keep temperature inside a real note."""
    probe = observation.replace("'", "").replace("’", "")
    probe = _WEATHER.sub(" ", probe)
    probe = _CLOSING_WORDS.sub(" ", probe)
    probe = re.sub(
        r"\b(and|also|please|just|uh|um|so|the|a|an|what|whats|what's|is|it|like|today|now|out|there|how|about|on|for|me|check|tell)\b",
        " ",
        probe,
        flags=re.IGNORECASE,
    )
    if not " ".join(probe.split()):
        return ""
    kept = _CLOSING_WORDS.sub(" ", observation)
    kept = re.sub(r"^(?:(?:and|also|please|just|uh|um|so)\s+)+", "", kept, flags=re.IGNORECASE)
    kept = re.sub(r"^has\s+", "", kept, flags=re.IGNORECASE)
    return " ".join(kept.split())


def _read_only(text: str, report: str) -> bool:
    if _READ.search(text) is None:
        return False
    if _WEATHER.search(text) and "note" not in text.lower():
        return False
    residue = _READ_WORDS.sub(" ", report)
    return " ".join(residue.split()) == ""
