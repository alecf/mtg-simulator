"""Reading decklists as people paste them."""

from __future__ import annotations

import difflib
import re
from collections import Counter
from dataclasses import dataclass, field

import mtg_sim

SECTIONS = {
    "deck": "main",
    "mainboard": "main",
    "main": "main",
    "sideboard": "side",
    "maybeboard": "side",
    "companion": "side",
    "commander": "commander",
    "commanders": "commander",
}
LINE = re.compile(r"(?:(\d+)\s*x?\s+)?(.+)", re.IGNORECASE)
# What sites write after a name: "(M21) 123", "*F*", "[Ramp]", "^Have,#0a0^".
EXTRAS = re.compile(r"\s+(\([A-Za-z0-9]{2,6}\)(\s+\S+)?|\*[A-Z]+\*|\[.*\]|\^.*\^).*$")


@dataclass
class Imported:
    main: Counter[str] = field(default_factory=Counter)
    commanders: list[str] = field(default_factory=list)
    #: Cards that the engine doesn't have, with names that look like them.
    missing: dict[str, list[str]] = field(default_factory=dict)


def read(text: str) -> Imported:
    """The cards of a list. The sideboard is left out."""
    known = {name.lower(): name for name in mtg_sim.card_names()}
    out = Imported()
    section = "main"
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", "//")):
            continue
        header = re.sub(r"\s*\(\d+\)$", "", line).rstrip(":").lower()
        if header in SECTIONS:
            section = SECTIONS[header]
            continue
        if header == "about" or line.lower().startswith("name "):
            continue
        if line.upper().startswith("SB:") or section == "side":
            continue
        match = LINE.fullmatch(line)
        assert match is not None
        count, name = int(match[1] or 1), EXTRAS.sub("", match[2]).strip()
        # Cards with two names are known by the first one.
        found = known.get(name.lower()) or known.get(re.split(r"\s*//?\s*", name)[0].lower())
        if found is None:
            close = difflib.get_close_matches(name.lower(), known, n=3, cutoff=0.75)
            out.missing[name] = [known[c] for c in close]
        elif section == "commander":
            out.commanders += [found] * count
        else:
            out.main[found] += count
    return out
