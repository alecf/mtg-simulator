""" "That many": how many cards or permanents something was just done to. Loaded after `library.py`,
which gives names to what was moved."""

from __future__ import annotations

import re

from ..parse import AFTER, NAMED_LATER, Text
from .library import innermost

MANY = re.compile(r"\b(?:any number of|up to|all|each|hand|one or more|graveyard|permanents)\b")


def after(t: Text, clause: str, found: list[str]) -> None:
    last = innermost(found[-1])[0] if found else ""
    word = last.partition("(")[0]
    if word not in ("Discard", "Move", "Sacrifice") or not MANY.search(clause):
        return
    if "target" in clause and not re.search(r"\b(?:any number of|up to|all)\b", clause):
        return  # "Target card from your graveyard" is one.
    one = r'You|Target\(\d\)|TriggeringPlayer|Slot\("they"\)'
    if (who := re.search(r"who: (.+?), ", last)) and not re.fullmatch(one, who[1]):
        return
    if m := re.search(r', slot: "([^"]+)"\)$', last):
        t.much = f'Count(Slot("{m[1]}"))'
    elif word == "Sacrifice":
        t.much = f'Count(Slot("gone {t.slots + 1}"))'
    elif t.seen and t.seen.fresh and t.seen.one and t.seen.one.ref.startswith('Slot("then '):
        t.much = f"Count({t.seen.one.ref})"


def named(found: list[str], more: list[str]) -> list[str]:
    for name in dict.fromkeys(re.findall(r'Slot\("(gone \d+)"\)', str(more))):
        inner, end = innermost(found[-1]) if found else ("", "")
        if inner.startswith("Sacrifice(") and f'"{name}"' not in str(found):
            whole = found[-1][: len(found[-1]) - len(end)]
            found = [*found[:-1], f'{whole[:-1]}, slot: "{name}"){end}']
    return found


AFTER.append(after)
NAMED_LATER.append(named)
