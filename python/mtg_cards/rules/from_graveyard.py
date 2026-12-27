"""What a card does with itself while it is in its owner's graveyard: "return this card from your
graveyard to the battlefield tapped and attacking". `Text.from_graveyard` in `parse.py` says that the
ability works there."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, number, rule

__all__: list[str] = []

NTH = {"second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7}


def there(t: Text) -> str:
    if "buried" not in t.notes:
        raise Refused("where this card is")
    return t.notes["buried"]


@rule(r"(?:return|put) ~ from your graveyard (?:in)?to your hand")
def to_hand(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Move(what: {there(t)}, to: Hand)"]


@rule(r"exile ~ from your graveyard")
def to_exile(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Move(what: {there(t)}, to: Exile)"]


@rule(
    r"(?:return|put) ~ from your graveyard (?:on)?to the battlefield"
    rf"( tapped and attacking| tapped)?(?: with (an?|{NUM}) ({COUNTERS}) counters? on (?:it|h[ie][mr]))?"
)
def to_battlefield(t: Text, m: re.Match[str]) -> list[str]:
    how = ", tapped: true" if m[1] else ""
    how += ", combat: Attacking()" if "attacking" in (m[1] or "") else ""
    if m[3]:
        n = "N(1)" if m[2] in ("a", "an") else number(m[2])
        how += f', counters: [("{m[3]}", {n})]'
    return [f"Move(what: {there(t)}, to: Battlefield{how})"]


@rule(
    r"put ~ from your graveyard (?:on (top|the bottom) of your library|into your library (second|third|fourth|fifth|sixth|seventh) from the top)"
)
def to_library(t: Text, m: re.Match[str]) -> list[str]:
    where = ", bottom: true" if m[1] == "the bottom" else ""
    if m[2]:
        where = f", nth: {NTH[m[2]]}"
    return [f"Move(what: {there(t)}, to: Library{where})"]
