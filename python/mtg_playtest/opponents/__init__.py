"""Decks for an opponent to play. Each file is a decklist: its first comment is the name of the deck,
and the second says what it does. A new file is a new opponent."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from importlib.resources import files

from ..decks import Imported, read


@dataclass(frozen=True)
class Opponent:
    id: str
    name: str
    about: str
    text: str

    @property
    def commander(self) -> bool:
        return "Commander" in self.text.splitlines()

    def deck(self) -> Imported:
        return read(self.text)


@cache
def opponents() -> dict[str, Opponent]:
    out = {}
    for f in sorted(files(__package__).iterdir(), key=lambda f: f.name):
        if f.name.endswith(".txt"):
            text, key = f.read_text(encoding="utf-8"), f.name.removesuffix(".txt")
            name, about, *_ = [x[2:].strip() for x in text.splitlines() if x.startswith("//")]
            out[key] = Opponent(key, name, about, text)
    return out
