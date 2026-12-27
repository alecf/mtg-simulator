"""Every card there is, for tests that look at all of them."""

import json
from collections.abc import Iterator, Sequence
from typing import Any

from mtg_playtest.decks import Imported
from mtg_playtest.oracle import Texts
from mtg_playtest.session import Session
from mtg_sim import Permanent, Position, Side, _native

TEXTS = Texts()
CARDS: dict[str, Any] = {d["name"]: d for d in json.loads(_native.definitions())}
#: They are never in a deck.
KNOWN = set(_native.card_names())
#: Cards for games that are played for ante, and only for those.
ANTE = "OnlyForAnte"
APART = {"Conspiracy", "Vanguard", "Scheme", "Plane", "Phenomenon", "Dungeon"}


def playable() -> list[str]:
    def fits(d: Any) -> bool:
        apart = APART & set(d["types"]) or "Attraction" in d.get("subtypes", [])
        # Those of Unfinity have a version for each choice.
        return not apart and ANTE not in json.dumps(d) and d["name"] in KNOWN

    return [n for n, d in CARDS.items() if fits(d)]


def session(mine: Sequence[Permanent] = (), hand: Sequence[str] = ()) -> Session:
    forests = {"Forest": 9}
    sides = [Side(mine, hand=hand, library=forests), Side(library=forests)]
    return Session(
        Imported(), seats=("human", "human"), seed=1, texts=TEXTS, position=Position(sides)
    )


def parts(names: Sequence[str], size: int) -> Iterator[Sequence[str]]:
    for i in range(0, len(names), size):
        yield names[i : i + size]
