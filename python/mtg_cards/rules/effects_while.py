"""What is so for as long as there is a counter on something, and colors and numbers of counters
that are chosen."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, listing, more, rule

HAS_IT = 'until: While(Is(Slot("#those"), [HasCounter("{}")]))'
BEING = r"creature|land|permanent|artifact"

# ---- "For as long as it has a flood counter on it" ----


def for_as_long(t: Text, about: str, said: str, kind: str) -> list[str]:
    """What the counter was put on is, has, or can't do this until the counter is gone."""
    if not re.match(r"(?:has|loses|gains|gets|is|can't|doesn't)\b", said) or " and can't" in said:
        raise Refused(said)
    said = re.sub(r"^has (?!base )", "gains ", said)
    said = re.sub(r" and has (?=\"|[a-z]+(?:$| until))", " and gains ", said)
    found = t.clause(f"{about} {said} until end of turn")
    out = []
    for f in found:
        if not f.startswith(("Lasting(", "Rules(")) or "until: " in f or "ChooseWord" in f:
            raise Refused(said)
        out.append(f"{f[:-1]}, {HAS_IT.format(kind)})")
    if any(f.startswith("Rules(") for f in out):
        raise Refused(said)
    return out


@rule(
    rf"for as long as (it|that (?:{BEING})) has an? ({COUNTERS}) counter on it, (?:it|that (?:{BEING}))(?: (?=has|loses|gains|gets|is)|(?='s ))(.+)"
)
def while_counter_first(t: Text, m: re.Match[str]) -> list[str]:
    return for_as_long(
        t, m[1], m[3].replace("'s ", "is ", 1) if m[3].startswith("'s ") else m[3], m[2]
    )


@rule(
    rf"(it|that (?:{BEING}))(?: (?=has|loses|gains|gets|is)|(?='s ))(.+) for as long as (?:it|that (?:{BEING})) has an? ({COUNTERS}) counter on it"
)
def while_counter_last(t: Text, m: re.Match[str]) -> list[str]:
    return for_as_long(
        t, m[1], m[2].replace("'s ", "is ", 1) if m[2].startswith("'s ") else m[2], m[3]
    )


@rule(
    r"(gain control of target creature) for as long as (?:that creature|it) (?:is|remains) enchanted"
)
def while_enchanted(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(f"{m[1]} until end of turn")
    if len(found) != 1 or "until" in found[0]:
        raise Refused(m[0])
    enchanted = 'Exists([Subtype("Aura"), AttachedTo([Among(Slot("#those"))])])'
    return [f"{found[0][:-1]}, until: While({enchanted}))"]


# ---- Colors ----


@rule(r"(.+) becomes the color or colors of your choice( until end of turn)?")
def any_colors(t: Text, m: re.Match[str]) -> list[str]:
    """One color, and then perhaps others. [CR 105.3]"""
    what = t.thing(m[1])
    if what.startswith("All("):
        raise Refused(m[0])
    end = "" if m[2] else ", until: Forever"
    more_ = ""
    for n in range(5, 1, -1):
        slot = f"color {n}"
        more_ = (
            f'May(then: [ChooseWord(from: Any(Color), slot: "{slot}"), Lasting(what: {what}, '
            f'does: [ChosenColor(slot: "{slot}", keep: true)]{end}){", " if more_ else ""}{more_}])'
        )
    return [
        'ChooseWord(from: Any(Color), slot: "color 1")',
        f'Lasting(what: {what}, does: [ChosenColor(slot: "color 1")]{end})',
        more_,
    ]


@rule(r"one or more (target [^.]+)")
def one_or_more_targets(t: Text, m: re.Match[str]) -> list[str]:
    before = len(t.targets)
    found = t.clause(f"any number of {m[1]}")
    if len(t.targets) != before + 1 or "min: N(0)" not in t.targets[-1]:
        raise Refused(m[0])
    t.targets[-1] = t.targets[-1].replace("min: N(0)", "min: N(1)")
    return found


# ---- More of the same ----


@rule(r"((?:it|that creature|~) gets) an additional ([+-].+)")
def and_more(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} {m[2]}")


# ---- Counters ----


@rule(
    rf"put up to X ({COUNTERS}) counters on ~\. This ability can't cause the total number of \1 counters on ~ to "
    rf"be greater than ({NUM})"
)
def up_to_a_total(t: Text, m: re.Match[str]) -> list[str]:
    x, slot = t.x(), t.new_slot()
    there = f'Counters("{m[1]}", This)'
    left = f"Sum([{t.amount(m[2])}, Times(-1, {there})])"
    choose = 'ChooseNumber(max: {}, slot: "{}")'
    put = f'PutCounters(kind: "{m[1]}", count: Stored("{slot}"), on: This)'
    return [
        f"If(cond: Compare({there}, Lt, {t.amount(m[2])}), then: ["
        f"If(cond: Compare({x}, Le, {left}), then: [{choose.format(x, slot)}], "
        f"or_else: [{choose.format(left, slot)}]), {put}])"
    ]


@rule(
    rf"put (an? (?:{COUNTERS}) counter) on ~ or remove (an? (?:{COUNTERS}) counter) from (?:it|~)"
)
def put_or_remove(t: Text, m: re.Match[str]) -> list[str]:
    """Which one is chosen as it resolves. [CR 608.2d]"""
    if m[1] != m[2]:
        raise Refused(m[0])
    one, two = t.clause(f"put {m[1]} on ~"), t.clause(f"remove {m[2]} from ~")
    slot = t.new_slot()
    return [
        f'ChooseWord(from: Named(["put", "remove"]), slot: "{slot}")',
        f'If(cond: Chose("{slot}", "put"), then: {listing(one)}, or_else: {listing(two)})',
    ]


# ---- Descriptions ----


@more("filters", r"(.+?) that entered the battlefield( under your control)? this turn")
def entered_now(t: Text, m: re.Match[str]) -> list[str]:
    if not m[2]:
        return [*t.filters(m[1]), "EnteredNow"]
    # Somebody else may control it by now.
    return [*t.filters(m[1]), "Happened(when: Moves(what: [ControlledBy(You)], to: Battlefield))"]
