"""Which token card shows a token in a game: the one that goes with the printing of its maker.

`tokens.json` has all token cards, emblems and helper cards (the monarch, dungeons), with their
printings, and which cards need them. `token_table.py` makes it from Scryfall's bulk data, so
that no site is asked about the tokens of a deck.
"""

from __future__ import annotations

import datetime
import functools
import json
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from importlib.resources import files
from typing import Any

from .wording import LETTERS, keyword_of, words

Json = Any
#: Scryfall's address for a picture needs nothing but the card's number, and which side it is.
PICTURE = "https://cards.scryfall.io/grid/{side}/{id[0]}/{id[1]}/{id}.webp"
#: Up to this distance, nothing but a size that is worked out, or some wording, is different. Up
#: to the other one, it can be the same token after something changed it, such as +1/+1.
SAME, APART = 2, 8


@dataclass(frozen=True)
class Look:
    """What tells tokens apart."""

    name: str
    #: Also supertypes and subtypes.
    types: frozenset[str] = frozenset()
    colors: frozenset[str] = frozenset()
    size: tuple[str, str] | None = None
    keywords: frozenset[str] = frozenset()
    #: It has abilities that aren't keywords.
    more: bool = False

    def distance(self, other: Look) -> int:
        """How different they look; 0 is the same. The names are not compared."""
        far = 6 * len(self.types ^ other.types) + 8 * (self.colors != other.colors)
        far += 3 * len(self.keywords ^ other.keywords) + (self.more != other.more)
        if self.size is None or other.size is None:
            return far + 4 * (self.size != other.size)
        for a, b in zip(self.size, other.size, strict=True):
            # Of a size that is worked out, "X/X", the card has "*" or nothing.
            far += 0 if a == b else 1 if not (a.isdigit() and b.isdigit()) else 4
        return far

    def is_old(self, now: Look) -> bool:
        """The token card of this very token from before there were Phyrexians: "Wurm" for a
        Phyrexian Wurm. Later sets have it again, under its new name."""
        same = replace(self, types=self.types | {"Phyrexian"}).distance(now) <= SAME
        return same and self.more == now.more and set(self.name.split()) <= now.types


def named(name: str) -> str:
    """As it is compared. The engine calls a token without a name of its own "Elf Warrior Token"."""
    return name.removesuffix(" Token").removesuffix(" Role").replace("’", "'").lower()


def type_words(line: str) -> frozenset[str]:
    return frozenset(re.sub(r"\bToken\b|—", " ", line).split())


def keywords_in(text: str) -> tuple[frozenset[str], bool]:
    """The keywords in the text of a card, without their numbers and costs, and if it says more."""
    found, more = set(), False
    for line in re.sub(r"\([^)]*\)", "", text).split("\n"):
        line = line.strip()
        if not line:
            continue
        if re.search(r"[.:\"]", line):
            more = True
            continue
        for part in re.split(r"[,;] ", line):
            word = re.split(r" (?=[\dX{]|from\b)|—", part)[0].strip().lower()
            # Which lands it walks on, and what it was called before, make no other token of it.
            word = (
                "umbra armor" if word == "totem armor" else re.sub(r"^\w+walk$", "landwalk", word)
            )
            # An Aura says what it enchants, which no effect says of its token.
            if not word.startswith("enchant "):
                found.add(word)
    return frozenset(found), more


def printed_look(face: Mapping[str, Any], whole: Mapping[str, Any] | None = None) -> Look:
    """Of a card, or one face of it, as Scryfall has them."""
    whole = whole or face
    keywords, more = keywords_in(face.get("oracle_text", ""))
    size = (face["power"], face["toughness"]) if "power" in face else None
    colors = face.get("colors", whole.get("colors", []))
    line = face.get("type_line", whole.get("type_line", ""))
    return Look(face["name"], type_words(line), frozenset(colors), size, keywords, more)


def object_look(chars: Json) -> Look:
    """Of an object in a game, from its characteristics."""
    kinds = [keyword_of(a) for a in chars["abilities"]]
    size = None if chars["power"] is None else (str(chars["power"]), str(chars["toughness"]))
    return Look(
        chars["name"] or "",
        frozenset(w for t in ("supertypes", "types", "subtypes") for w in _split(chars[t])),
        frozenset(LETTERS[c] for c in chars["colors"]),
        size,
        frozenset(words(k).lower() for k in kinds if k and k != "Enchant"),
        None in kinds,
    )


def _split(names: Iterable[str]) -> Iterable[str]:
    return (w for n in names for w in n.split())


@dataclass(frozen=True)
class Print:
    id: str
    set: str
    side: int = 0

    @property
    def url(self) -> str:
        return PICTURE.format(id=self.id, side="back" if self.side else "front")


@dataclass(frozen=True)
class Kind:
    """Tokens that look the same, but for the picture."""

    look: Look
    text: str
    #: The oldest one first.
    prints: tuple[Print, ...]
    #: There is no card for this very token. Its pictures are of this one, which comes near.
    stand_in: str = ""


@dataclass
class Table:
    kinds: list[Kind] = field(default_factory=list)
    #: The numbers of the kinds that a card makes or needs, by its whole name.
    cards: dict[str, list[int]] = field(default_factory=dict)
    #: For each set, the one it belongs to, or "", and when it came out.
    sets: dict[str, tuple[str, str]] = field(default_factory=dict)

    @staticmethod
    def of(data: Json) -> Table:
        kinds = []
        for name, line, colors, size, text, prints, *stand_in in data["kinds"]:
            keywords, more = keywords_in(text)
            shape = tuple(size.split("/")) if size else None
            look = Look(name, type_words(line), frozenset(colors), shape, keywords, more)
            kinds.append(Kind(look, text, tuple(Print(*p) for p in prints), *stand_in))
        sets = {code: (parent, date) for code, (parent, date) in data["sets"].items()}
        return Table(kinds, data["cards"], sets)

    def root(self, code: str) -> str:
        """The set that this one belongs to, with its tokens, promos and Commander decks."""
        for _ in range(5):
            parent = self.sets.get(code, ("", ""))[0]
            if not parent:
                break
            code = parent
        return code

    def day(self, code: str) -> int:
        date = self.sets.get(code, ("", ""))[1]
        return datetime.date.fromisoformat(date).toordinal() if date else 0

    def of_card(self, name: str) -> list[Kind]:
        return [self.kinds[i] for i in self.cards.get(name, [])]

    def print_for(self, kind: Kind, card: Mapping[str, Any]) -> Print:
        """The token card that goes with this printing of a card.

        It is one of the same set, or of what came out with it, or else the nearest by date. The one
        that Scryfall names comes first only among those of one set: where a set has none, it names
        the newest, and sometimes also where it has one.
        """
        home = card.get("set", "")
        # The List and the like keep the number of the printing that they show: "M10-146".
        shown = re.match(r"([A-Z0-9]{3,5})-", card.get("collector_number", ""))
        if again := shown is not None and shown[1].lower() in self.sets:
            home = shown[1].lower() if shown else home
        related = {p["id"] for p in card.get("all_parts", [])}
        root = self.root(home)
        # Secret Lairs are one set, of many years.
        date = None if again else card.get("released_at")
        day = datetime.date.fromisoformat(date).toordinal() if date else self.day(home)

        def far(p: Print) -> tuple[bool, bool, int, bool]:
            apart = abs(self.day(p.set) - day)
            return (
                p.set not in (home, f"t{home}"),
                self.root(p.set) != root,
                apart,
                p.id not in related,
            )

        # A set has it as it was called then.
        found = min((p for k in [kind, *self._older(kind)] for p in k.prints), key=far)
        if self.root(found.set) == root:
            return found
        # Many token cards don't say that the token has haste, like the Satyr of Theros. Those
        # of a Secret Lair can be from any year.
        own = [p for p in self._without_haste(kind) if self.root(p.set) == root != "sld"]
        return min(own, key=far, default=found)

    def _without_haste(self, kind: Kind) -> list[Print]:
        if "haste" not in kind.look.keywords:
            return []
        look = replace(kind.look, keywords=kind.look.keywords - {"haste"})
        near = self._by_name.get(named(look.name), [])
        return [p for k in near if k.look == look and not k.stand_in for p in k.prints]

    def _older(self, kind: Kind) -> list[Kind]:
        near = self._by_name.get(named(kind.look.name).removeprefix("phyrexian "), [])
        return [k for k in near if not k.stand_in and k.look.is_old(kind.look)]

    def find(self, look: Look) -> Kind | None:
        """The token that looks most like this of those with its name, whichever card makes it."""
        same = self._by_name.get(named(look.name), [])
        return min(same, key=lambda k: (k.look.distance(look), k.stand_in != ""), default=None)

    @functools.cached_property
    def _by_name(self) -> dict[str, list[Kind]]:
        out: dict[str, list[Kind]] = {}
        for k in self.kinds:
            out.setdefault(named(k.look.name), []).append(k)
        return out


@functools.cache
def table() -> Table:
    return Table.of(json.loads(files(__package__).joinpath("tokens.json").read_bytes()))
