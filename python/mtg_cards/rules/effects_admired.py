"""Copies of cards in exile, what happens at each combat of a turn, numbers that are filled up, and more sentences
of few cards that are played a lot."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, number, rule

ONE = 'Slot("one")'


# ---- Cards that are exiled ----


def about_one(t: Text, p: str, then: str) -> list[str]:
    """One of these is chosen, and "it" in what follows is that card."""
    cards = t.filters(p, "Exile")
    if "In(Exile)" not in cards or t.targets or t.made:
        raise Refused(p)
    was, t.it = t.it, ONE
    found = t.clause(then)
    t.it = was
    return [f'Choose(from: {listing(cards)}, slot: "one")', *found]


@rule(r"create a token that's a copy of an? ((?:[a-z]+ )?card exiled with ~)(, except [^\"]+)?")
def token_of_exiled(t: Text, m: re.Match[str]) -> list[str]:
    return about_one(t, m[1], f"create a token that's a copy of it{m[2] or ''}")


@rule(
    r"you may have ~ become a copy of an? ((?:[a-z]+ )?card exiled with )(?:~|it)( until end of turn)?"
)
def become_exiled(t: Text, m: re.Match[str]) -> list[str]:
    does = [f"BecomeCopy(of: {ONE}{', until: EndOfTurn' if m[2] else ''})"]
    cards = t.filters(m[1] + "~", "Exile")
    if "In(Exile)" not in cards:
        raise Refused(m[0])
    pick = f'Choose(from: {listing(cards)}, slot: "one")'
    return [f"If(cond: Exists({listing(cards)}), then: [May(then: {listing([pick, *does])})])"]


# ---- Each combat ----


@rule(r"at the beginning of each combat this turn, ([^.\"]+)")
def each_combat_this_turn(t: Text, m: re.Match[str]) -> list[str]:
    if t.targets or t.it not in (None, "This"):
        raise Refused(m[0])
    found = Text(t.cards).trigger(f"At the beginning of each combat, {m[1]}.")
    return [f"Delayed(this_turn: true, ability: {found.removeprefix('Triggered')})"]


# ---- Numbers ----


@rule(
    rf"if (target player) has fewer than ({NUM}) poison counters, they get a number of poison counters equal to the difference"
)
def filled_up(t: Text, m: re.Match[str]) -> list[str]:
    who, n = t.target(m[1]), number(m[2])
    has = f'Counters("poison", {who})'
    return [
        f"If(cond: Compare({has}, Lt, {n}), then: "
        f'[PutCounters(kind: "poison", count: Sum([{n}, Times(-1, {has})]), on: {who})])'
    ]
