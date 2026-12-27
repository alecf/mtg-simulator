""" "The creature", which was mentioned before, and "the creature you control", which is one of two."""

from __future__ import annotations

import re

from ..parse import Refused, Text, last_rule, listing, more, rule
from .combat_more import chosen, so

KIND = r"(?:creature|permanent|land|artifact|planeswalker)"
WHOSE = r"(?:you control|you don't control|an opponent controls|the opponent controls)"
#: Not "the creature that died" or "the creature you sacrificed", which say themselves which one.
AGAIN = re.compile(
    rf"\b([Tt])he ({KIND})(?='s |[.,]|$| (?:gets|gains|loses|deals|becomes|has|is|can't|doesn't|until|"
    r"and|if|unless|instead|for each|to its|this turn)\b)"
)


@last_rule(rf"(?s:.*\b[Tt]he {KIND}\b.*)")
def the_same(t: Text, m: re.Match[str]) -> list[str]:
    """ "Untap the creature" is "untap that creature", as far as there is only one."""
    text = AGAIN.sub(lambda x: ("T" if x[1] == "T" else "t") + f"hat {x[2]}", m[0])
    if text == m[0] or '"' in m[0] or re.search(rf"\bthat {KIND}\b", m[0]):
        raise Refused(f"clause {m[0]!r}")
    return t.clause(text)


@last_rule(rf"([^\"]*?)\b([Tt])he creature ({WHOSE})\b([^\"]*)")
def one_of_two(t: Text, m: re.Match[str]) -> list[str]:
    """What is said of one of two targets, which is "it" in this sentence."""
    if re.search(rf"\btarget\b|\b[Tt]he creature {WHOSE}|\bthat creature\b", m[1] + m[4]):
        raise Refused(f"clause {m[0]!r}")
    known, one = t.known_as, chosen(t, m[3])
    t.known_as = known | {"that creature": one, "it": one}
    text, cond = f"{m[1]}{m[2]}hat creature{m[4]}", ""
    if n := re.fullmatch(r"[Ii]f that creature (?!would )([^,]+), ([^,]+)", text):
        cond, text = f"it {n[1]}", n[2]
    elif n := re.fullmatch(r"([^,]+) if (it(?:'s| is| has| had) [^,]+)", text):
        text, cond = n[1], n[2]
    then = so(t, one, cond) if cond else ""
    found = t.clause(text)
    t.known_as = known
    return [f"If(cond: {then}, then: {listing(found)})"] if then else found


@rule(
    r"(target creature you control) fights (target creature (?:you don't control|an opponent controls))"
    r"\. The creature you control gets ([+-]\d+/[+-]\d+) until end of turn before it fights if ([^.]+)"
)
def before_it_fights(t: Text, m: re.Match[str]) -> list[str]:
    """Savage Punch: the later sentence is what happens first."""
    choose = t.clause(f"choose {m[1]} and {m[2]}")
    first = t.effects(f"If {m[4]}, the creature you control gets {m[3]} until end of turn.")
    return [*choose, *first, *t.clause("those creatures fight each other")]


@rule(r"counter ~")
def counter_itself(t: Text, m: re.Match[str]) -> list[str]:
    """ "When you cast this spell, any player may pay 5 life. If a player does, counter it"."""
    if t.when != "Casts(who: You, what: [This])":
        raise Refused("where it is")
    return ["Counter(This)"]


@more("player", r"that player or that permanent's controller")
def whoever_was_hit(t: Text, m: re.Match[str]) -> str:
    """After "any target". The controller of a player is that player."""
    if len(t.targets) != 1 or "AnyTarget" not in t.targets[0] or "max" in t.targets[0]:
        raise Refused(m[0])
    return "Controller(Target(0))"
