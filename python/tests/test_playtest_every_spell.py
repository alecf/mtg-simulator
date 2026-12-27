"""Auras on what they are attached to, and spells on the stack, as the playtester shows them."""

import re
from collections.abc import Sequence
from typing import Any

from every_card import CARDS, TEXTS, playable

from mtg_playtest.decks import Imported
from mtg_playtest.session import Session
from mtg_sim import Permanent, Position, Side

BASICS = ("Plains", "Island", "Swamp", "Mountain", "Forest")
MINE = [*BASICS * 4, "Runeclaw Bear", "Sol Ring", "Glorious Anthem"]
HOSTS = ("Runeclaw Bear", "Memnite", "Forest", "Glorious Anthem", "Smuggler's Copter", 0, 1)


def at(mine: Sequence[Permanent], hand: Sequence[str] = ()) -> Session:
    forests = {"Forest": 9}
    sides = [
        Side(mine, hand=hand, library=forests, graveyard=["Runeclaw Bear", "Shock"]),
        Side(["Hill Giant", "Sol Ring", "Swamp"], library=forests, graveyard=["Runeclaw Bear"]),
    ]
    s = Session(Imported(), seats=("human", "human"), seed=1, texts=TEXTS, position=Position(sides))
    s.configure(stop_always=True)  # Otherwise it goes on until there is something to do.
    return s


def seen(s: Session) -> list[Any]:
    """What both players see. All of it has a name, and all that is asked has words."""
    views = [s.view(0), s.view(1)]
    for v in views:
        for c in [*v["stack"], *v["battlefield"], *v["exile"]]:
            assert c["name"], c
        for o in (v["question"] or {}).get("options", []):
            assert o["text"] and not re.search(r"\bnull\b", o["text"]), o
    return views


def attached(name: str) -> bool:
    for h in HOSTS:
        host = Permanent(h) if isinstance(h, str) else h
        try:
            s = at([*([host] if isinstance(host, Permanent) else []), Permanent(name, on=host)])
        except ValueError:
            continue  # It can't be on that.
        if any(name in c["name"] for c in seen(s)[0]["battlefield"]):
            return True
    return False


def test_auras_can_be_seen_on_what_they_enchant() -> None:
    auras = [n for n in playable() if "Aura" in CARDS[n].get("subtypes", [])]
    without = [n for n in auras if not attached(n)]
    # Those are for Walls, planeswalkers, and such, or kill what they are on.
    assert len(auras) > 1000 and len(without) < 60, without


def on_the_stack(name: str) -> bool | None:
    """Whether it gets there, or None if it can't be cast now."""
    s = at([Permanent(n) for n in MINE], [name, "Forest"])
    options = s.view(0)["question"]["options"]
    cast = [i for i, o in enumerate(options) if o["text"].startswith("Cast ")]
    if not cast:
        return None
    s.pick(0, cast[0])
    for _ in range(60):
        views = seen(s)
        if views[0]["stack"]:
            return True
        asked = [p for p in (0, 1) if (views[p]["question"] or {}).get("options")]
        if not asked:
            return False
        s.pick(asked[0], 0)
    return False


def test_spells_can_be_seen_on_the_stack() -> None:
    """Some of them: all together take many minutes."""
    names = [n for n in playable() if CARDS[n]["types"] != ["Land"]][::50]
    there = {n: on_the_stack(n) for n in names}
    assert [n for n, ok in there.items() if ok is False] == []
    assert sum(ok is True for ok in there.values()) > 0.9 * len(names)
