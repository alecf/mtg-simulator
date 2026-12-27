"""What follows about "each ... this way" after one target, which are many if the spell is overloaded. [CR 702.96a]

The target is noted first, under a name that `parse.py` knows, so that "each" can take its place there."""

from __future__ import annotations

import re

from ..parse import Text, rule

EVERY = 'Slot("every")'


def noted(t: Text, p: str) -> str:
    return f'Note(what: {t.target(p)}, slot: "every")'


@rule(
    r"choose (target [^.]+?)\. For each creature chosen this way, create a token that's a copy of it"
)
def copy_of_each(t: Text, m: re.Match[str]) -> list[str]:
    return [noted(t, m[1]), f"Create(token: CopyOf(of: {EVERY}))"]


@rule(
    r"exile (target card that's an instant or sorcery from your graveyard)\. For each card exiled this way, copy it, "
    r"and you may cast the copy without paying its mana cost"
)
def mastered(t: Text, m: re.Match[str]) -> list[str]:
    return [
        noted(t, "target instant or sorcery card from your graveyard"),
        f'Move(what: {EVERY}, to: Exile, slot: "gone")',
        'CopyCard(what: Those(Slot("gone"), [In(Exile)]), slot: "copies")',
        'CastFree(what: Slot("copies"), any_number: true)',
    ]
