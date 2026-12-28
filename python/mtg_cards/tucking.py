"""Where in a library a card goes, for all that is put there: a target, that card, the rest, a hand, a graveyard,
the permanent itself. Everything that writes `to: Library` does it here, from the words of the card.

- `in_library`: reads the words. "On the bottom of its owner's library in a random order" is a `Place`.
- `into`: the move to a `Place`, and `tuck` the same from the words.
- `top_or_bottom`: whichever somebody chooses.
- `shuffled_in`: put there and shuffled, by whoever the library belongs to.

The order of several cards is asked for by `library.put`.
Nothing here registers a rule.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from .parse import NUM, Refused
from .words import NTH, POSS

IN_ORDER = r"(?: in (?:any|a random) order)?"
#: "On top of your library", "second from the top", "back in any order", "on your choice of the top or bottom of your library".
IN_LIBRARY = (
    rf"(?:back )?(?:on|to)(?: the)? (?:top|bottom)(?: of (?:{POSS}|that) librar(?:y|ies))?{IN_ORDER}|"
    rf"on (?:your|their|its owner's) choice of the top or(?: the)? bottom of (?:{POSS}|that) library|"
    rf"(?:back )?into {POSS} library (?:just )?(?:\w+ from the top(?: or on the bottom)?|"
    rf"beneath the top (?:card|(?:{NUM}) cards)(?: of that library)?)|"
    rf"back{IN_ORDER}"
)
#: Said with "shuffle", which `tuck` leaves to an effect that comes later.
SHUFFLED_IN = rf"into (?:{POSS}|that) librar(?:y|ies)"


@dataclass(frozen=True)
class Place:
    zone: str
    #: Of a library: at the bottom, so many from the top, or whichever somebody wants.
    bottom: bool = False
    nth: int = 0
    #: Beneath so many cards, where that isn't known before.
    beneath: str = ""
    either: bool = False
    #: "any" or "random": how several cards are put there.
    order: str = ""
    #: Whatever else a `Move` says about what enters the battlefield.
    more: str = ""


def in_library(words: str, amount: Callable[[str], str]) -> Place | None:
    """Reads an `IN_LIBRARY`; None if it is about something else. `amount`: how "X" is read."""
    if not re.fullmatch(IN_LIBRARY, words):
        return None
    m = re.search(r" in (any|a random) order$", words)
    order = {"any": "any", "a random": "random"}[m[1]] if m else ""
    p = (words[: m.start()] if m else words).removeprefix("back ")
    if p == "back":
        return Place("Library", order=order)
    if "choice of the top or" in p:
        return Place("Library", either=True)
    if m := re.search(r"library (?:just )?beneath the top (.+?) cards", p):
        return Place("Library", beneath=amount(m[1]))
    if m := re.search(r"library (?:just )?(?:(\w+) from the top( or)?|beneath the top card)", p):
        if m[1] and m[1] not in NTH:
            raise Refused(p)
        return Place("Library", nth=NTH[m[1]] if m[1] else 2, either=bool(m[2]))
    return Place("Library", bottom=bool(re.match(r"(?:on|to)(?: the)? bottom\b", p)), order=order)


def into(what: str, to: Place, slot: str = "", act: str = "Move") -> str:
    """Puts this there. Several cards come in the order that they have in `what`, the last one on top."""
    how = ""
    if to.zone != "Library" or to.either:
        raise Refused("somebody has to choose the place")
    if act == "CounterTo" and (to.nth or to.beneath or to.order == "random" or slot):
        raise Refused("a countered spell that isn't put on the top or the bottom")
    if to.nth or to.beneath:
        # With fewer cards there, it goes to the bottom. [CR 401.7]
        how = f", beneath: {to.beneath}" if to.beneath else f", nth: {to.nth}"
    if to.bottom:
        how = ", bottom: true"
    if to.order == "random":
        how += ", random: true"
    kept = f', slot: "{slot}"' if slot else ""
    return f"{act}(what: {what}, to: Library{how}{kept})"


def tuck(what: str, words: str, slot: str = "", act: str = "Move") -> str:
    """Puts this where the words of the card say: `tuck(IT, "on the bottom of your library")`.
    "Into your library" is for what is shuffled in, if something else comes before the shuffling."""
    if re.fullmatch(SHUFFLED_IN, words):
        return into(what, Place("Library"), slot, act)

    def unknown(n: str) -> str:
        raise Refused(f"beneath how many: {n!r}")

    if not (to := in_library(words, unknown)):
        raise Refused(f"where in a library: {words!r}")
    return into(what, to, slot, act)


def top_or_bottom(what: str, who: str = "You", nth: int = 0, act: str = "Move") -> str:
    """ "On their choice of the top or bottom", or of the second from the top or the bottom."""
    ask = "" if who == "You" else f"who: {who}, "
    top, bottom = Place("Library", nth=nth), Place("Library", bottom=True)
    return f"May({ask}then: [{into(what, top, act=act)}], or_else: [{into(what, bottom, act=act)}])"


def shuffled_in(what: str, who: str = "You", slot: str = "") -> list[str]:
    """ "Shuffle it into its owner's library". Even if nothing is left to put there. [CR 701.24d]"""
    whose = "" if who == "You" else f"who: {who}"
    return [into(what, Place("Library"), slot), f"Shuffle({whose})"]
