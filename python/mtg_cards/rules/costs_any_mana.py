"""Mana of any type for what may be cast, wherever that is said; and numbers for each player."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, more, rule
from .effects_lasting import whole

THEM = r"(?:it|them|that spell|those spells|spells this way|a spell this way|that card|those cards)"
#: The words between what may be cast and what comes next.
MANA = (
    r"(?:(?:,? and |\. )(?:[Yy]ou may spend mana as though it were mana of any (color|type)|"
    r"(?:[Ii]f you (?:cast a spell|do|cast it) this way, )?[Mm]ana of any (type) can be spent|"
    r"If you cast a spell this way, you may spend mana as though it were mana of any (color|type)) "
    rf"to cast {THEM})"
)


@rule(rf"(.+?){MANA}((?:\. .+)?)")
def with_any_mana(t: Text, m: re.Match[str]) -> list[str]:
    """The rest is read without it, and it is about the same cards. [CR 609.4b]"""
    if not re.search(r"\bmay (?:play|cast|look at and play)\b", m[1]) or "mana" in m[1] + m[5]:
        raise Refused(m[0])
    found = t.effects(f"{m[1]}{m[5]}.")
    said = [i for i, f in enumerate(found) if "MayPlay(" in f]
    if len(said) != 1 or found[said[0]].count("MayPlay(") != 1:
        raise Refused(m[0])
    one = found[said[0]]
    may = whole(one, "MayPlay(")
    # `what` is the first of its parts.
    head = re.match(r"MayPlay\(what: ", may)
    if not head or "Except" in may:
        raise Refused(m[0])
    what = first_part(may[head.end() : -1]).removeprefix("Those(")
    what = first_part(what)
    colors = ", colors_only: true" if "color" in (m[2], m[4]) else ""
    mana = f"AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now({what}))])){colors})"
    found[said[0]] = one.replace(may, f"{may}, {mana}", 1)
    return found


def first_part(text: str) -> str:
    """Up to the first comma that is in no brackets."""
    depth = 0
    for i, c in enumerate(text):
        depth += (c in "([") - (c in ")]")
        if c == "," and not depth:
            return text[:i]
    return text


# ---- For each of the players ----


@more("value", r"the greatest number of (.+?) (an opponent|a player) controls")
def most_controlled(t: Text, m: re.Match[str]) -> str:
    who = "Opponents" if m[2] == "an opponent" else "Players"
    f = [*t.filters(m[1]), 'ControlledBy(Slot("it"))']
    return f"Most(of: {who}, each: Count(All({listing(f)})))"


@more("value", r"the greatest number of cards (an opponent|a player) has drawn this turn")
def most_drawn(t: Text, m: re.Match[str]) -> str:
    who = "Opponents" if m[1] == "an opponent" else "Players"
    return f'Most(of: {who}, each: HowOften(when: Draws(who: Slot("it"))))'


@more("value", r"the greatest number of creatures you control that have a creature type in common")
def most_of_a_type(t: Text, m: re.Match[str]) -> str:
    return "MostOfOneType(All([Type(Creature), ControlledBy(You)]))"


@more(
    "value",
    r"the total (?:amount of )?life (?:lost by your opponents|your opponents (?:have )?lost) this turn",
)
def their_losses(t: Text, m: re.Match[str]) -> str:
    return "LifeLost(Opponents)"


@more("value", r"the (?:total )?(?:amount of )?damage dealt to your opponents this turn")
def their_damage(t: Text, m: re.Match[str]) -> str:
    return "DamageTaken(Opponents)"
