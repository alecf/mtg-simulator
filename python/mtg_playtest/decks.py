"""Reading decklists as people paste them."""

from __future__ import annotations

import difflib
import re
from collections import Counter
from dataclasses import dataclass, field

import mtg_sim
from mtg_sim import _native

SECTIONS = {
    "deck": "main",
    "mainboard": "main",
    "main": "main",
    "sideboard": "side",
    "maybeboard": "left out",
    "companion": "companion",
    "commander": "commander",
    "commanders": "commander",
    "notes": "notes",
    "draft notes": "notes",
}
#: Whom somebody noted, if that is the player who passed them the card.
OPPONENT = "the opponent"
COLORS = {c.lower(): c for c in ("White", "Blue", "Black", "Red", "Green")}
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
    #: What effects may bring into the game: a companion, conspiracies, and what wishes find. A
    #: Commander deck has only a companion there.
    side: Counter[str] = field(default_factory=Counter)
    #: What was noted in a draft, by the card that asked for it: numbers, words, and `OPPONENT`.
    notes: dict[str, list[int | str]] = field(default_factory=dict)
    #: Cards of the sideboard that the engine doesn't have. The deck can be played without them.
    left_out: list[str] = field(default_factory=list)
    #: Cards that the engine doesn't have, with names that look like them.
    missing: dict[str, list[str]] = field(default_factory=dict)
    #: The first printing that the list names for a card. The engine doesn't tell copies apart.
    printings: dict[str, Printing] = field(default_factory=dict)


def read(text: str) -> Imported:
    """The cards of a list."""
    known = {name.lower(): name for name in mtg_sim.card_names()}
    conspiracies = {name.lower(): name for name in mtg_sim.conspiracy_names()}
    out = Imported()
    companions: list[str] = []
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
        if section == "left out":
            continue
        if section == "notes":
            _note(out.notes, line, known)
            continue
        aside = section in ("side", "companion")
        if line.upper().startswith("SB:"):
            aside, line = True, line[3:].strip()
        match = LINE.fullmatch(line)
        assert match is not None
        count, name = int(match[1] or 1), EXTRAS.sub("", match[2]).strip()

        def find(name: str) -> str | None:
            # Cards with two names are known by the first one.
            first = re.split(r"\s*//?\s*", name)[0].lower()
            return known.get(name.lower()) or known.get(first) or conspiracies.get(name.lower())

        if (found := find(name)) is None:
            name = ODD_EXTRAS.sub("", name).strip() or name
            found = find(name)
        if found is None and aside:
            out.left_out.append(name)
            continue
        if found is None:
            close = difflib.get_close_matches(name.lower(), known, n=3, cutoff=0.75)
            out.missing[name] = [known[c] for c in close]
            continue
        printing = PRINTING.search(match[2]) or PRINTING_IN_BRACKETS.search(match[2])
        if printing:
            number = printing[2] if printing.re is PRINTING else None
            out.printings.setdefault(found, Printing(printing[1].lower(), number))
        if section == "companion":
            companions.append(found)
        elif aside or found.lower() in conspiracies:
            out.side[found] += count
        elif section == "commander":
            out.commanders += [found] * count
        else:
            out.main[found] += count
    if out.commanders:
        out.side.clear()
    # Some sites write a companion in the sideboard as well.
    out.side |= Counter(companions)
    return out


def _note(notes: dict[str, list[int | str]], line: str, known: dict[str, str]) -> None:
    """Reads "Lurking Automaton: 3", or "Regicide: Red; Black; Green"."""
    card, colon, said = line.rpartition(":")
    name = known.get(card.strip().lower())
    if not colon or name is None or not takes_notes(name):
        raise ValueError(
            f"under “Draft notes” there should be lines such as “Lurking Automaton: 3”, not “{line}”"
        )
    if '"NotedPlayer":' in (_native.definition_with(name) or ""):
        if said.strip().lower() not in ("opponent", OPPONENT):
            raise ValueError(f"for {name}, a player is noted, as in “{name}: opponent”")
        notes[name] = [OPPONENT]
        return
    # The names of some cards have a comma.
    whole = said.strip().lower() in known
    for x in [said] if whole else re.split(r"[;,]" if ";" not in said else ";", said):
        if word := x.strip():
            named = COLORS.get(word.lower()) or known.get(word.lower())
            notes.setdefault(name, []).append(int(word) if word.isdigit() else named or word)


def takes_notes(name: str) -> bool:
    """Whether this card asks for a number, a word, or a player that was noted in a draft."""
    definition = _native.definition_with(name) or ""
    return re.search(r'"Noted(Name|Word|Type|Color|Player)?":', definition) is not None
