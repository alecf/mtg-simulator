"""Damage that is another number for each player, that several creatures deal, and more of it if
something is so."""

import re

from ..parse import Refused, Text, rule
from .damage import deal, dealer
from .life_for_each_player import ONE, SEVERAL, THEIRS, for_one, which

WHOSE = rf"(?:{SEVERAL}|each player)(?: who [^,\"]+?)?"


@rule(rf"(~|it) deals damage to ({WHOSE}) equal to ([^\"]+)")
def each_their_own(t: Text, m: re.Match[str]) -> list[str]:
    """ "Damage to each player equal to the number of lands they control". The numbers are of what is
    there now: what is dealt to one of them changes nobody else's."""
    if not THEIRS.search(m[3]) or "this way" in m[3] or ". " in m[3]:
        raise Refused(m[0])
    if dealer(t, m[1]) != "This":
        raise Refused("what deals damage")
    who = which(t.copy(), m[2])
    n = for_one(t, m[3]).value(m[3])
    if ONE not in n:
        raise Refused(m[0])
    t.unclear = True
    return [f'ForEach(what: {who}, slot: "each", do: [Damage(to: {ONE}, amount: {n})])']


@rule(
    r"(they|those creatures|[^.\"]*\btarget [^.\"]+?) each (deal damage equal to their (?:power|toughness) to [^.\"]+)"
)
def each_of_them(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} {m[2]}")


@rule(
    r"(each (?!of |player|opponent)[^.\"]+?) deals damage equal to its (power|toughness) to ([^.\"]+)"
)
def each_deals(t: Text, m: re.Match[str]) -> list[str]:
    if m[3] == "itself" or re.search(r"\b(?:its|it)\b", m[3]) or t.targets and " target " in m[3]:
        raise Refused(m[0])
    source = t.thing(m[1])
    if not source.startswith("All("):
        raise Refused(m[0])
    return deal(t, source, f"damage equal to their {m[2]} to {m[3]}")


def more_if(t: Text, m: re.Match[str]) -> list[str]:
    """ "It deals 5 damage instead if you control a Spacecraft"."""
    if "target" not in m[1]:
        raise Refused(m[0])
    asked = re.sub(r"^that target (?=is )", "that creature ", m[4])
    if asked != m[4] and "target creature" not in m[1]:
        raise Refused("what kind of target")
    found = t.effects(f"{m[1]}. If {asked}, ~ deals {m[3]} damage instead.")
    if len(found) != 1 or not found[0].startswith("If("):
        raise Refused(m[0])
    return found
