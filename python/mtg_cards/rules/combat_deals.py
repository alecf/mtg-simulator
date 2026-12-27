"""Damage that is another number for each player, that several creatures deal, and more of it if
something is so."""

import re

from ..parse import NUM, Refused, Text, rule
from .combat import QUANTITY, deal, dealer, whom
from .combat_life_each import ONE, SEVERAL, THEIRS, for_one, which

WHOSE = rf"(?:{SEVERAL}|each player)(?: who [^,\"]+?)?"


@rule(rf"(~|it) deals damage to ({WHOSE}) equal to ([^\"]+)")
@rule(rf"(~|it) deals X damage to ({WHOSE}), where X is ([^\"]+)")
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


@rule(
    r"(target creature an opponent controls) deals damage equal to its power to (another target|each other) "
    r"creature that player controls"
)
def one_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or t.that_player:
        raise Refused(m[0])
    source = dealer(t, m[1])
    theirs = f"ControlledBy(Controller({source}))"
    if m[2] == "each other":
        to = f"All([Type(Creature), Not(Among({source})), {theirs}])"
    else:
        to = whom(t, "another target creature", source)
        t.targets[-1] = t.targets[-1].replace("])", f", {theirs}])", 1)
        if theirs not in t.targets[-1]:
            t.targets[-1] = f"(what: [Type(Creature), Not(Among({source})), {theirs}])"
    return [f"Damage(source: {source}, to: {to}, amount: Power({source}))"]


@rule(r"[Tt]his spell deals ([^\"]+)")
def this_spell(t: Text, m: re.Match[str]) -> list[str]:
    if not t.spell:
        raise Refused(m[0])
    return t.clause(f"~ deals {m[1]}")


@rule(
    rf"(~ deals ({NUM}) damage to [^.\"]+)\. (?:~|It) deals ({QUANTITY}|X plus \d+) damage"
    r"(?: to (?:that \w+|it|that creature or planeswalker))? instead if ([^.\"]+)"
)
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
