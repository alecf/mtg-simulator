"""Wordings of a few cards each that the engine had no words for until lately: strength for crewing,
one kind of landwalk, "X can't be 0", flashback costs, how often something mutated.
"""

import re

from ..parse import Parser, Refused, Text, line_rule, listing, more, number, rule

NOT_ZERO = "XIs(Ge, N(1))"
LANDS = r"(?:plains|island|swamp|mountain|forest)"


def walk(kind: str) -> str:
    return f'Landwalk([Subtype("{kind.title()}")])'


# ---- "As though" ----


@line_rule(r"~ (saddles Mounts and )?crews Vehicles as though its power were (\d+) greater\.")
def stronger(p: Parser, m: re.Match[str]) -> list[str]:
    to = "Crew, Saddle" if m[1] else "Crew"
    return [f"StrongerFor(to: [{to}], by: N({m[2]}))"]


@line_rule(rf"Creatures with ({LANDS})walk can be blocked as though they didn't have \1walk\.")
@line_rule(r"Creatures with landwalk abilities can be blocked as though they didn't have those abilities\.")  # fmt: skip
def walk_ignored(p: Parser, m: re.Match[str]) -> list[str]:
    """Other landwalk that they have goes on working. [CR 702.14c]"""
    kind = f', land: [Subtype("{m[1].title()}")]' if m.re.groups else ""
    return [f"BlockAsThough(whom: [], keyword: Landwalk, has: false{kind})"]


# ---- Losing one kind of landwalk ----


@line_rule(rf"All creatures lose (flying and )?({LANDS})walk\.")
def all_lose_walk(p: Parser, m: re.Match[str]) -> list[str]:
    flying = "Lose([Flying]), " if m[1] else ""
    return [f"Static(what: [Type(Creature)], does: [{flying}LoseThese([{walk(m[2])}])])"]


@rule(rf"(target creature.*?) loses ({LANDS})walk until end of turn")
def loses_walk(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Lasting(what: {t.target(m[1])}, does: [LoseThese([{walk(m[2])}])])"]


# ---- X that can't be 0 ----


@line_rule(r"(Kicker[ —].*\{X\}.*)\. X can't be 0\.")
def keyword_not_zero(p: Parser, m: re.Match[str]) -> list[str]:
    found = p.keywords(m[1])
    if len(found) != 1 or not found[0].endswith("])"):
        raise Refused(m[0])
    return [f"{found[0][:-2]}, {NOT_ZERO}])"]


# ---- Numbers ----


@more("value", r"the number of times ~ has mutated")
def mutated(t: Text, m: re.Match[str]) -> str:
    return "TimesMutated(This)"


# ---- Flashback costs ----


@line_rule(r"Flashback costs (you|your opponents) pay cost (\{\d+\}) (less|more)\.(?: (.+))?")
def flashback_costs(p: Parser, m: re.Match[str]) -> list[str]:
    if m[3] == "less":
        raise Refused(m[0])  # See `named_costs`.
    who = "You" if m[1] == "you" else "Opponents"
    by = f'More([Mana("{m[2]}")])'
    found = [f'CostChange(of: Spells(cast_by: {who}, paid: "Flashback"), by: {by})']
    if not m[4]:
        return found
    if (rest := p.special(m[4])) is None:
        raise Refused(m[4])
    return found + rest


# ---- Mana ----


@rule(r"add (\w+) mana in any combination of ((?:\{[WUBRGC]\}(?:, | and/or |, and/or )?)+)")
def add_some_of(t: Text, m: re.Match[str]) -> list[str]:
    kinds = re.findall(r"\{(.)\}", m[2])
    if len(kinds) < 2 or len({*kinds}) != len(kinds):
        raise Refused(m[0])
    names = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green", "C": "Colorless"}
    n = t.amount(m[1]) if m[1] == "X" else number(m[1])
    return [f"AddManaOf(choices: These({listing(names[k] for k in kinds)}), count: {n})"]


# ---- Suspend for X ----


@line_rule(r"Suspend X—((?:\{[^}]+\})+)\. X can't be 0\.")
def suspend_x(p: Parser, m: re.Match[str]) -> list[str]:
    """X is chosen as it is suspended. [CR 107.3a, 702.62a]"""
    if "{X}" not in m[1]:
        raise Refused(m[0])
    return [f'Named(word: Suspend, n: X, cost: [Mana("{m[1]}"), {NOT_ZERO}])']


@line_rule(r"Whenever a time counter is removed from this card while it's exiled, (.+)")
def when_time_passes(p: Parser, m: re.Match[str]) -> list[str]:
    """Nearly always a single one. Each of several is an event of its own. [CR 603.2c]"""
    body = Text(p).body(m[1][:1].upper() + m[1][1:])
    when = 'CountersRemoved(kind: "time", what: [This], each: true)'
    return [f"Triggered(when: {when}, zone: Exile, body: {body})"]
