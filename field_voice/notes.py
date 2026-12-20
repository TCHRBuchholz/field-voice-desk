"""In-memory field notes for one process. A reconnect with the same call keeps them."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class FieldNote:
    call_sid: str
    lot_key: str
    lot_spoken: str
    observation: str
    written_at: str


@dataclass
class NoteBook:
    notes: list[FieldNote] = field(default_factory=list)

    def add(self, call_sid: str, lot_key: str, lot_spoken: str, observation: str) -> FieldNote:
        note = FieldNote(
            call_sid=call_sid,
            lot_key=lot_key,
            lot_spoken=lot_spoken,
            observation=observation.strip(),
            written_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        self.notes.append(note)
        return note

    def latest(self, call_sid: str) -> FieldNote | None:
        for note in reversed(self.notes):
            if note.call_sid == call_sid:
                return note
        return None
