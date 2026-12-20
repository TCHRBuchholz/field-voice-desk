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
    DemoLot(
        "north-demo",
        "North demo",
        (
            "north demo",
            "north lot",
            "the north demo",
            "north field",
            "the north field",
            "north side",
            "the north side",
            "north one",
            "the north one",
        ),
    ),
    DemoLot(
        "south-demo",
        "South demo",
        (
            "south demo",
            "south lot",
            "the south demo",
            "south field",
            "the south field",
            "south side",
            "the south side",
            "south one",
            "the south one",
        ),
    ),
    DemoLot(
        "east-demo",
        "East demo",
        (
            "east demo",
            "east lot",
            "the east demo",
            "east field",
            "the east field",
            "east side",
            "the east side",
            "east one",
            "the east one",
        ),
    ),
)


def lot_by_key(key: str) -> DemoLot | None:
    for lot in DEMO_LOTS:
        if lot.key == key:
            return lot
    return None


def normalize(text: str) -> str:
    """Lowercase, punctuation as space, and don't / do not as not."""
    flat = " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())
    flat = re.sub(r"\bdon t\b", "not", flat)
    flat = re.sub(r"\bdo not\b", "not", flat)
    return f" {flat} "


def _alias_spans(flat: str) -> list[tuple[int, int, DemoLot, str]]:
    found: list[tuple[int, int, DemoLot, str]] = []
    for lot in DEMO_LOTS:
        for alias in lot.aliases:
            needle = f" {alias} "
            start = 0
            while True:
                at = flat.find(needle, start)
                if at < 0:
                    break
                found.append((at + 1, at + 1 + len(alias), lot, alias))
                start = at + 1
    outer: list[tuple[int, int, DemoLot, str]] = []
    for span in found:
        covered = False
        for other in found:
            if other == span:
                continue
            if other[0] <= span[0] and other[1] >= span[1] and (other[1] - other[0]) > (span[1] - span[0]):
                covered = True
                break
        if not covered:
            outer.append(span)
    return outer


def _negated(flat: str, start: int) -> bool:
    """True when 'not' sits in the three words before this span."""
    window = flat[:start].split()[-3:]
    return "not" in window


def find_lots(text: str) -> list[tuple[DemoLot, str]]:
    """Lots named in the utterance, in spoken order, skipping a negated mention."""
    flat = normalize(text)
    spans = [span for span in _alias_spans(flat) if not _negated(flat, span[0])]
    spans.sort(key=lambda span: span[0])
    return [(span[2], span[3]) for span in spans]


def choose_lot(text: str) -> tuple[DemoLot, str] | None:
    """The lot the caller kept. The last named lot wins a mind-change."""
    matches = find_lots(text)
    if not matches:
        return None
    return matches[-1]


def find_lot(text: str) -> tuple[DemoLot, str] | None:
    """Return the lot and the alias that matched.

    Commas and other punctuation are treated as spaces so "North demo," still matches.
    """
    return choose_lot(text)


def strip_lot_mentions(text: str) -> str:
    """Remove lot names, including a short 'not the north demo' clause."""
    aliases = sorted({alias for lot in DEMO_LOTS for alias in lot.aliases}, key=len, reverse=True)
    cleaned = text
    for alias in aliases:
        cleaned = re.sub(
            rf"\b(?:not|don't|do not)\b(?:\s+\w+){{0,3}}\s+{re.escape(alias)}\b",
            " ",
            cleaned,
            flags=re.IGNORECASE,
        )
    for alias in aliases:
        cleaned = re.sub(rf"\b{re.escape(alias)}\b", " ", cleaned, flags=re.IGNORECASE)
    return cleaned
