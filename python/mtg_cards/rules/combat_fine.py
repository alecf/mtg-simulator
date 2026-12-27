"""Damage that each of several creatures deals to itself or its controller, how much was dealt "this
way", and what triggers until your next turn."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, last_rule, listing, more, rule

SELF = 'Slot("source")'

# ---- Each of them, to its own ----


@rule(rf"(each (?!of |player|opponent)[^.\"]+?) deals ({NUM}) damage to its controller")
@rule(
    r"(each (?!of |player|opponent)[^.\"]+?) deals (damage) to (?:itself|its controller) equal to its (?:power|toughness|mana value)"
)
def to_its_own(t: Text, m: re.Match[str]) -> list[str]:
    """All of it at the same time. [CR 120.3]"""
    those = t.thing(m[1])
    if not those.startswith("All("):
        raise Refused(m[0])
    if m[2] == "damage":
        stat = {"power": "Power", "toughness": "Toughness", "value": "ManaValue"}[m[0].split()[-1]]
        n = f"{stat}({SELF})"
    else:
        n = t.amount(m[2])
    to = SELF if " itself " in m[0] else f"Controller({SELF})"
    return [f"Damage(source: {those}, to: {to}, amount: {n})"]


# ---- How much was dealt ----


@rule(r"((?s:.+?))(?:\. |, then | and )([^\"]*\bdamage dealt this way\b[^\"]*)")
def as_much_as_dealt(t: Text, m: re.Match[str]) -> list[str]:
    """What was prevented wasn't dealt, and what was doubled was. [CR 120.10, 615.6]"""
    if re.search(r"\bexcess\b", m[2]) or '"' in m[1]:
        raise Refused(m[0])
    first = t.effects(m[1] + ".")
    dealt = [i for i, f in enumerate(first) if f.startswith("Damage(")]
    if len(dealt) != 1 or str(first).count("Damage(") != 1 or "Divided" in str(first):
        raise Refused(m[0])
    slot = t.new_slot()
    i = dealt[0]
    first[i] = f'{first[i][:-1]}, total: "{slot}")'
    t.notes["dealt"] = slot
    rest = t.effects(re.sub(r"^Then ", "", m[2]).rstrip(".") + ".")
    if f'Stored("{slot}")' not in str(rest):
        raise Refused(m[0])
    del t.notes["dealt"]
    return [*first, *rest]


@more("value", r"the (?:total |amount of )?damage dealt this way")
def dealt_so(t: Text, m: re.Match[str]) -> str:
    if not (slot := t.notes.get("dealt")):
        raise Refused(m[0])
    return f'Stored("{slot}")'


# ---- For longer than a turn ----


@last_rule(r"until your next turn, (whenever [^,\"]+), ([^\"]+)")
def until_then(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 603.7b]"""
    found = t.clause(f"{m[1]} this turn, {m[2]}")
    if not found or found[-1].count("Delayed(this_turn: true") != 1:
        raise Refused(m[0])
    last = found[-1].replace("Delayed(this_turn: true", "Delayed(until: NextTurn(You)")
    return [*found[:-1], last]


# ---- Numbers ----


@more("value", r"the greatest number of (.+) that have a creature type in common")
def like_each_other(t: Text, m: re.Match[str]) -> str:
    return f"MostOfOneType(All({listing(t.filters(m[1]))}))"
