"""Field desk turns. Facts are decided here. A model may only phrase them."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from field_voice.lots import DemoLot, find_lot
from field_voice.notes import NoteBook
from field_voice.weather import WeatherClient, WeatherError

_FILLER = re.compile(
    r"\b(i saw|i see|we saw|there is|there are|there's|note that|please note|reporting|report)\b",
    re.IGNORECASE,
)
_GOODBYE = re.compile(r"\b(goodbye|good bye|hang up|that's all|that is all|we are done|we're done)\b", re.IGNORECASE)
_READ = re.compile(r"\b(read|repeat|what did i (say|report)|last note)\b", re.IGNORECASE)
_WEATHER = re.compile(r"\b(weather|forecast|temperature)\b", re.IGNORECASE)


@dataclass
class DeskReply:
    text: str
    facts: dict
    end_session: bool = False


@dataclass
class _Call:
    pending_lot: DemoLot | None = None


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
        if _GOODBYE.search(text):
            latest = self.notes.latest(call_sid)
            if latest:
                spoken = f"The note for {latest.lot_spoken} is saved. Goodbye."
            else:
                spoken = "Goodbye."
            return DeskReply(spoken, {"action": "end"}, end_session=True)
        if _READ.search(text) and (_WEATHER.search(text) is None or "note" in text.lower()):
            latest = self.notes.latest(call_sid)
            if latest is None:
                return self._reply("There is no note on this call yet. Name a demo lot and what you saw.", {"action": "read", "note": None})
            spoken = f"The last note for {latest.lot_spoken} says {latest.observation}."
            return self._reply(spoken, {"action": "read", "lot": latest.lot_spoken, "observation": latest.observation})

        match = find_lot(text)
        lot = match[0] if match else call.pending_lot
        observation = _observation(text, match[1] if match else None)
        wants_weather = _WEATHER.search(text) is not None

        if lot is None:
            return self._reply(
                "Which demo lot? North demo, South demo, or East demo.",
                {"action": "ask_lot"},
            )
        call.pending_lot = lot
        if wants_weather and not observation:
            weather = self._weather_clause()
            spoken = f"{lot.spoken}. {weather}"
            return self._reply(spoken, {"action": "weather", "lot": lot.spoken, "weather": weather})
        if not observation:
            return self._reply(
                f"{lot.spoken}. What did you see?",
                {"action": "ask_observation", "lot": lot.spoken},
            )
        note = self.notes.add(call_sid, lot.key, lot.spoken, observation)
        call.pending_lot = None
        weather = self._weather_clause()
        spoken = (
            f"{lot.spoken}. You reported {note.observation}. "
            f"I wrote that note. {weather}"
        )
        return self._reply(
            spoken,
            {
                "action": "note",
                "lot": lot.spoken,
                "observation": note.observation,
                "weather": weather,
            },
        )

    def _weather_clause(self) -> str:
        try:
            return "Field weather: " + self.weather.speak()
        except WeatherError:
            return "I could not read the field weather just now."

    @staticmethod
    def _reply(text: str, facts: dict) -> DeskReply:
        return DeskReply(text=text, facts=facts)


def _observation(text: str, alias: str | None) -> str:
    cleaned = text
    if alias:
        cleaned = re.sub(re.escape(alias), " ", cleaned, count=1, flags=re.IGNORECASE)
    cleaned = _FILLER.sub(" ", cleaned)
    cleaned = _WEATHER.sub(" ", cleaned)
    cleaned = re.sub(r"[,.!?]", " ", cleaned)
    return " ".join(cleaned.split())
