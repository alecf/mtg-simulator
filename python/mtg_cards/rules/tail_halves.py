"""Half of what a player controls or has in their hand, and cards that do something while they are
suspended."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, more, rule


def half(of: str, way: str) -> str:
    return f"Half(of: {of}{', up: true' if way == 'up' else ''})"


@rule(r"sacrifice half the (.+ you control)(?: of (?:your|their) choice)?, rounded (up|down)")
def half_goes(t: Text, m: re.Match[str]) -> list[str]:
    """How many it is is counted before the first one goes."""
    f = t.filters(m[1])
    if "ControlledBy(You)" not in f:
        raise Refused(m[0])
    what = [x for x in f if x != "ControlledBy(You)"]
    n = half(f"Count(All({listing(f)}))", m[2])
    return [f"Sacrifice(who: You, what: {listing(what)}, count: {n})"]


@rule(r"discard half the cards in your hand, rounded (up|down)")
def half_a_hand(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Discard(who: You, count: {half('HandSize(You)', m[1])})"]


@rule(r"mill half your library, rounded (up|down)")
def half_a_library(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Mill(who: You, count: {half('CardsIn(Library, You)', m[1])})"]


@rule(r"discard a number of cards equal to (.+)")
def discard_so_many(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Discard(who: You, count: {t.value(m[1])})"]


# ---- One of those that did something at the same time ----


def any_of(t: Text, it: str, those: str = "Triggering") -> str:
    """One of them to copy. One that has left since can be chosen as well, as it was. [CR 608.2h]"""
    this, last = t.new_slot(), t.new_slot()
    noted = f'Note(what: Slot("{this}"), slot: "{it}")'
    none = f'Compare(Count(Slot("{it}")), Eq, N(0))'
    # `Those` would find what has left, too.
    there = f"Compare(Count(All([In(Battlefield), Among({those})])), Eq, Count({those}))"
    several = f"Compare(Count({those}), Gt, N(1))"
    return (
        f'If(cond: {there}, then: [Choose(from: [Among({those})], slot: "{it}")], or_else: ['
        f'ForEach(what: {those}, slot: "{this}", do: [Note(what: Slot("{this}"), slot: "{last}"), '
        f"If(cond: AllOf([{none}, {several}]), then: [May(then: [{noted}])])]), "
        f'If(cond: {none}, then: [Note(what: Slot("{last}"), slot: "{it}")])])'
    )


ONE = r"one of (?:them|those (?:creatures|permanents|[A-Z][a-z]+s))"


@rule(
    rf"(return|exile|tap|untap|put an? \S+ counter on|create an? (?:tapped )?token that's a copy of) "
    rf"{ONE}( [^.]+)?"
)
def one_at_once(t: Text, m: re.Match[str]) -> list[str]:
    """ "Whenever one or more creatures you control die, return one of them": you choose it as it is
    done, without a target."""
    if t.group not in ("Triggering", "Now(Triggering)") or t.targets or t.unclear:
        raise Refused(m[0])
    where = ["In(Graveyard)"] if t.group.startswith("Now") else []
    slot, those = t.new_slot(), t.group
    t.it, t.group, t.gone, t.moved = f'Slot("{slot}")', None, False, False
    does = t.effects(f"{m[1]} it{m[2] or ''}.")
    if "a copy of" in m[1] and not where:
        return [any_of(t, slot), *does]
    return [f'Choose(from: {listing([*where, f"Among({those})"])}, slot: "{slot}")', *does]


@more("cost", rf"Sacrifice {ONE}")
def pay_with_one(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    if t.group != "Triggering":
        raise Refused(m[0])
    return ["Sacrifice(what: [Among(Triggering)])"], "Battlefield"


# ---- Suspended ----


@more("thing", r"this card")
def itself_in_exile(t: Text, m: re.Match[str]) -> str:
    if t.works_in != "Exile":
        raise Refused(m[0])
    return "This"


@more("cost", r"Sacrifice (an? \w+, \w+, or \w+)")
def one_of_three_kinds(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [f"Sacrifice(what: {listing(t.filters(re.sub(r'^an? ', '', m[1])))})"], "Battlefield"
