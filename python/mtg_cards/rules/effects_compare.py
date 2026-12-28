"""Conditions that compare two numbers, and those about what an event was about although something
else was mentioned since; as many targets as "that many"."""

from __future__ import annotations

import re

from ..parse import Refused, Text, more, rule
from ..words import STATS
from .effects_said import what_left
from .effects_values import one

HOW = {"less than": "Lt", "greater than": "Gt", "less than or equal to": "Le", "equal to or less than": "Le",
       "greater than or equal to": "Ge", "equal to or greater than": "Ge", "equal to": "Eq"}  # fmt: skip
THAT = r"that (?:creature|permanent|land|artifact|enchantment)"
#: What there is only while it is on the battlefield is asked of it as it last was there. [CR 608.2h]
TYPES = {
    "creature": "Creature",
    "land": "Land",
    "artifact": "Artifact",
    "enchantment": "Enchantment",
}


# ---- What the event was about ----


@more("thing", r"that (creature|permanent|land|artifact|enchantment)")
def what_it_was_about(t: Text, m: re.Match[str]) -> str:
    """ "Whenever a land you control enters, put a +1/+1 counter on ~. If that land is a Mountain": "it"
    would be ~ by now, but "that land" can only be the one that entered."""
    about = re.match(r"(?:Moves|Attacks)\(what: \[([^\[\]]*)\]", t.when)
    if (
        not about
        or t.it != "This"
        or t.together
        or t.targets
        or t.unclear
        or t.group == "Triggering"
    ):
        raise Refused(m[0])
    if t.gone or t.made or t.that_other or t.they or t.moved and "from: Battlefield" not in t.when:
        raise Refused(m[0])
    if "This" in re.findall(r"\w+", about[1]) or "each: " in t.when or "AnyOf(" in t.when:
        raise Refused(m[0])
    if m[1] != "permanent" and f"Type({TYPES[m[1]]})" not in about[1]:
        raise Refused(m[0])
    return "Triggering"


def asked(t: Text, who: str, verb: str) -> str:
    """What it was is asked of what has moved, what it is of what is still there."""
    if t.gone and t.targets and verb in ("was", "had"):
        return what_left(t, who)
    if (verb in ("was", "had")) != t.moved:
        raise Refused(f"{who} {verb}")
    ref = t.the(who)
    if ref == "This" and verb in ("was", "had") and "what: [This" not in t.when:
        raise Refused(f"{who}: this, or what died?")
    return ref


# ---- One number and another ----


def number_of(t: Text, p: str) -> str:
    if m := re.fullmatch(r"your (starting )?life total", p):
        return "StartingLife" if m[1] else "Life(You)"
    if m := re.fullmatch(
        rf"(its|{THAT}'s|~'s|(?:enchanted|equipped) creature's) (power|toughness|mana value)", p
    ):
        who = "it" if m[1] == "its" else m[1].removesuffix("'s")
        try:
            what = one(t, who)
        except Refused:
            what = t.thing(who)
        return f"{STATS[m[2]]}({what})"
    return t.value(p)


@more("condition", rf"((?:its|~'s|your|the|{THAT}'s|equipped creature's|enchanted creature's) [^,.\"]+?) (?:is|was) "
                   rf"({'|'.join(sorted(HOW, key=len, reverse=True))}) ([^,.\"]+)")  # fmt: skip
def one_or_the_other(t: Text, m: re.Match[str]) -> str:
    """ "Its power is greater than ~'s power"."""
    if re.search(r"\btarget\b|\bthis way\b", m[0]):
        raise Refused(m[0])
    if " was " in m[0] and not t.moved:
        raise Refused(m[0])
    a, b = number_of(t, m[1]), number_of(t, m[3])
    if m[2] in ("less than", "greater than"):
        less = m[2] == "less than"
        t.notes["difference"] = f"Sum([{b if less else a}, Times(-1, {a if less else b})])"
    return f"Compare({a}, {HOW[m[2]]}, {b})"


# ---- As many targets ----


@rule(r"([^\"]*\bup to) that many ((?:other )?target [^\"]+)")
def that_many_targets(t: Text, m: re.Match[str]) -> list[str]:
    """How many is settled as they are chosen. [CR 601.2c]"""
    n = t.amount("that many")
    if t.has_x or re.search(r"(?<![\w{])X(?![\w}])", m[0]) or "that many" in m[2]:
        raise Refused(m[0])
    before = len(t.targets)
    state = t.copy()
    state.has_x = True
    found = state.effects(f"{m[1]} X {m[2]}.")
    if not state.used_x or len(state.targets) != before + 1 or re.search(r"\bX\b", str(found)):
        raise Refused(m[0])
    t.__dict__.update(state.__dict__)
    t.has_x, t.used_x = False, False
    t.targets = [*t.targets[:before], re.sub(r"\bX\b", n, t.targets[before])]
    return found
