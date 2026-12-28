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
# The same, but for anything in the place of the set. Some names have parentheses, so this comes second.
ODD_EXTRAS = re.compile(r"\s+[(\[*^<].*$")
# "(M21) 123", or "[M21]". Whether there is such a set is for `images.py` to find out.
PRINTING = re.compile(r"\s\(([A-Za-z0-9]{3,6})\)(?:\s+([\w★†-]{1,12})(?=\s|$))?")
PRINTING_IN_BRACKETS = re.compile(r"\s\[([A-Za-z0-9]{3,6})\]")


@dataclass(frozen=True)
class Printing:
    set: str
    number: str | None = None


@dataclass
class Imported:
    main: Counter[str] = field(default_factory=Counter)
    commanders: list[str] = field(default_factory=list)
    #: Cards that the engine doesn't have, with names that look like them.
    missing: dict[str, list[str]] = field(default_factory=dict)
    #: The first printing that the list names for a card. The engine doesn't tell copies apart.
    printings: dict[str, Printing] = field(default_factory=dict)


def read(text: str) -> Imported:
    """The cards of a list. The sideboard is left out."""
    known = {name.lower(): name for name in mtg_sim.card_names()}
    out = Imported()
    section = "main"
    for raw in text.splitlines():
        line = raw.strip()
        if not line and section == "commander" and out.commanders:
            section = "main"  # Not every list says where the deck begins.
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

        def find(name: str) -> str | None:
            # Cards with two names are known by the first one.
            return known.get(name.lower()) or known.get(re.split(r"\s*//?\s*", name)[0].lower())

        if (found := find(name)) is None:
            name = ODD_EXTRAS.sub("", name).strip() or name
            found = find(name)
        if found is None:
            close = difflib.get_close_matches(name.lower(), known, n=3, cutoff=0.75)
            out.missing[name] = [known[c] for c in close]
            continue
        printing = PRINTING.search(match[2]) or PRINTING_IN_BRACKETS.search(match[2])
        if printing:
            number = printing[2] if printing.re is PRINTING else None
            out.printings.setdefault(found, Printing(printing[1].lower(), number))
        if section == "commander":
            out.commanders += [found] * count
        else:
            out.main[found] += count
    return out
