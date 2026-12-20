"""Labeled demo lots. These are not license lots and not a street address."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class DemoLot:
    key: str
    spoken: str
    aliases: tuple[str, ...]


DEMO_LOTS: tuple[DemoLot, ...] = (
    DemoLot("north-demo", "North demo", ("north demo", "north lot", "the north demo")),
    DemoLot("south-demo", "South demo", ("south demo", "south lot", "the south demo")),
    DemoLot("east-demo", "East demo", ("east demo", "east lot", "the east demo")),
)


def find_lot(text: str) -> tuple[DemoLot, str] | None:
    """Return the lot and the alias that matched, longest alias first.

    Commas and other punctuation are treated as spaces so "North demo," still matches.
    """
    lowered = " " + " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split()) + " "
    found: tuple[DemoLot, str] | None = None
    for lot in DEMO_LOTS:
        for alias in sorted(lot.aliases, key=len, reverse=True):
            needle = " " + alias + " "
            if needle in lowered and (found is None or len(alias) > len(found[1])):
                found = (lot, alias)
    return found
