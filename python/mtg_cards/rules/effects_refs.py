"""Things that a text has brought up before: "the creature exiled this way", and numbers that are
about what they change: "gets +X/+X, where X is its power"."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import (
    AFTER,
    COUNTERS,
    MANY,
    PT,
    Refused,
    Text,
    boost,
    listing,
    more,
    other_kind,
    rule,
)
from .effects_counters import HOW_MANY, held, kind_of, not_one, on_what, put
from .effects_values import STAT, STATS, one

KINDS = r"creature|permanent|card|artifact|enchantment|land|planeswalker|spell"
DONE = r"exiled|returned"
#: One that something was done to, or that did something.
THAT = (
    rf"the (?:(?:{DONE}) (?:{KINDS})|(?:{KINDS})(?: card)? (?:{DONE}) this way|card you exiled|"
    rf"(?:{KINDS}) that died)"
)


def was_done(t: Text, clause: str, found: list[str]) -> None:
    """Notes which target was exiled or returned."""
    for f in found:
        m = re.match(r"Move\(what: (Target\((\d+)\)|This|Triggering|\w+\()", f)
        to = re.search(r"\bto: (Exile|Hand|Battlefield)\b", f)
        if not m or not to:
            continue
        done = "exiled" if to[1] == "Exile" else "returned"
        single = bool(m[2]) and "max" not in t.targets[int(m[2])]
        # With two of them, nobody knows which one is meant.
        t.acted[done] = m[1] if single and done not in t.acted else ""


AFTER.append(was_done)


def the_one(t: Text, p: str) -> str:
    kind = next(k for k in re.findall(r"\w+", p) if re.fullmatch(KINDS, k))
    if p.endswith("that died"):
        if t.it != "Triggering" or t.together or not re.match(
            r"Moves\(.*from: Battlefield, to: Graveyard\)$", t.when
        ):  # fmt: skip
            raise Refused(p)
        return "Triggering"
    done = "returned" if "returned" in p else "exiled"
    ref = t.acted.get(done)
    if not ref:
        raise Refused(p)
    target = t.targets[int(ref[7:-1])]
    if kind in ("card", "permanent"):
        if (kind == "card") != ("In(Graveyard)" in target) and kind == "permanent":
            raise Refused(p)
    elif f"Type({kind.title()})" not in target or f"Not(Type({kind.title()}))" in target:
        raise Refused(p)
    return ref


@more("thing", rf"({THAT})")
def the_thing(t: Text, m: re.Match[str]) -> str:
    return the_one(t, m[1])


@more("value", rf"({THAT})'s {STAT}")
def its_stat(t: Text, m: re.Match[str]) -> str:
    return f"{STATS[m[2]]}({the_one(t, m[1])})"


@more("value", rf"the {STAT} of ({THAT})")
def stat_of_it(t: Text, m: re.Match[str]) -> str:
    return f"{STATS[m[1]]}({the_one(t, m[2])})"


@more("condition", rf"({THAT}) (?:was|is) (not )?(.+)")
def it_was(t: Text, m: re.Match[str]) -> str:
    found = f"Is({the_one(t, m[1])}, {listing(t.is_like(m[3], 'it'))})"
    return f"Not({found})" if m[2] else found


# ---- What X is ----


@more("condition", rf"X is ({MANY})")
def x_is(t: Text, m: re.Match[str]) -> str:
    x = t.x()
    cmp, n = t.how_many(m[1])
    return f"Compare({x}, {cmp}, {n})"


X = re.compile(r'(?<![\w"{])X(?![\w"}])')


@rule(r"((?:[^.]|\.\")+?), where X is ([^.]+?)(?:\. (.*\bX\b.*))?")
def where_x_of_it(t: Text, m: re.Match[str]) -> list[str]:
    """X is known before anything is done, also if it is about what is changed. [CR 608.2h]"""
    if t.has_x or not re.search(r"\bX\b", m[1]) or "{X}" in m[1] + (m[3] or ""):
        raise Refused(m[0])
    if re.search(r"\bother\b", m[2]) or re.search(r"\b(?:each|all) .*\bcontrols?\b", m[1]):
        raise Refused(m[0])
    before, t.has_x = len(t.targets), True
    state = deepcopy(t)
    first = state.effects(m[1] + ".")
    if any(X.search(s) for s in state.targets[before:]) or not X.search(first[0]):
        raise Refused(m[0])
    if len(state.targets) == before and state.it is None and re.search(r"(?<!\w)~", m[1]):
        state.it = "This"
    value = state.value(m[2])
    if "made" in value or "Slot(" in value and "Slot(" in str(first):
        raise Refused(m[0])  # It isn't there yet.
    found = t.effects(f"{m[1]}. {m[3]}" if m[3] else m[1] + ".")
    if any(X.search(s) for s in t.targets[before:]):
        raise Refused(m[0])
    slot, t.has_x, t.used_x = t.new_slot(), False, False
    return [
        f'Remember(slot: "{slot}", value: {value})',
        *(X.sub(f'Stored("{slot}")', f) for f in found),
    ]


# ---- For each other one ----


@rule(
    rf"(it|that creature|target creature(?: you control)?) gets? {PT} until end of turn for each other ([^.]+)"
)
def for_each_other(t: Text, m: re.Match[str]) -> list[str]:
    what = t.thing(m[1])
    if "X" in (m[3], m[5]):
        raise Refused("X for each")
    if what.startswith("Target(") and not t.spell:
        raise Refused("other than which")  # Than the target, or than this?
    per = t.each(m[6])
    if not re.fullmatch(r"Count\(All\(\[.*\]\)\)", per):
        raise Refused(m[0])
    others = "Other" if what == "This" else f"Not(Among({what}))"
    return [f"Lasting(what: {what}, does: [{boost(m, 2, f'{per[:-3]}, {others}]))')}])"]


@more("each", r"of (its|that spell's|that creature's|that permanent's|that card's) colors")
def of_its_colors(t: Text, m: re.Match[str]) -> str:
    return f"ColorCount({one(t, m[1].removesuffix("'s").replace('its', 'it'))})"


@more("each", r"creature blocking (it|that \w+|~)")
def that_blocks(t: Text, m: re.Match[str]) -> str:
    who = "that creature" if m[1].startswith("that ") else m[1]
    return f"Count(All([Type(Creature), BlockingWhat({one(t, who)})]))"


@rule(
    rf"put (?:a number of|X) ({COUNTERS}) counters on each ([^.]+?)(?: equal to|, where X is) "
    rf"(?:its|that creature's) {STAT}"
)
def each_its_own(t: Text, m: re.Match[str]) -> list[str]:
    what, slot = t.all_these(m[2]), t.new_slot()
    puts = put([(kind_of(m[1]), f'{STATS[m[3]]}(Slot("{slot}"))')], f'Slot("{slot}")')
    return [f'ForEach(what: {what}, slot: "{slot}", do: {listing(puts)})']


# ---- One of two kinds of counters ----

ONE = rf"(?:{HOW_MANY}) (?:{COUNTERS}) counters?"


@rule(rf"put (?:your choice of )?({ONE}) or ({ONE}) on ([^.]+)")
def one_of_two_kinds(t: Text, m: re.Match[str]) -> list[str]:
    kinds = held(t, m[1]) + held(t, m[2])
    first, on = on_what(t, m[3])
    if not_one(on) or "max" in str(t.targets) or len({k for k, _ in kinds}) != 2:
        raise Refused(m[0])  # The same for all of them?
    slot = t.new_slot()
    names = listing(f'"{k}"' for k, _ in kinds)
    return [
        *first,
        f'ChooseWord(from: Named({names}), slot: "{slot}")',
        *(
            f'If(cond: Chose("{slot}", "{k}"), then: {listing(put([(k, n)], on))})'
            for k, n in kinds
        ),
    ]


@rule(rf"put an? ({COUNTERS}) counter on ([^.]+?) or remove one from it")
def put_or_remove(t: Text, m: re.Match[str]) -> list[str]:
    first, on = on_what(t, m[2])
    if not_one(on) or "max" in str(t.targets):
        raise Refused(m[0])
    slot, kind = t.new_slot(), kind_of(m[1])
    return [
        *first,
        f'ChooseWord(from: Named(["put", "remove"]), slot: "{slot}")',
        f'If(cond: Chose("{slot}", "put"), then: {listing(put([(kind, "N(1)")], on))}, '
        f'or_else: [RemoveCounters(kind: "{kind}", count: N(1), from: {on})])',
    ]


# ---- "Choose target ..." ----


@rule(r"choose (target (?:player|opponent)|any target|up to one (?:other )?target [^.]+|"
      r"(?:one or two|up to (?:two|three|four|five|X)|two|three|X) target [^.]+)")  # fmt: skip
def choose_first(t: Text, m: re.Match[str]) -> list[str]:
    """What is done with it comes later."""
    if t.targets or t.begun and t.spell or re.search(r"\band (?:up to|target)\b", m[1]):
        raise Refused(m[0])
    t.target(m[1])
    return []


@more(
    "thing",
    r"the chosen (creature|permanent|card|land|artifact|creatures|permanents|cards|lands|artifacts)",
)
def the_chosen(t: Text, m: re.Match[str]) -> str:
    if len(t.targets) != 1 or t.players[0] or t.gone:
        raise Refused(m[0])
    if ("max" in t.targets[0]) != m[1].endswith("s") or "choose" not in t.cards.about.lower():
        raise Refused(m[0])
    if other_kind(m[1].removesuffix("s"), t.targets[0]):
        raise Refused(m[0])
    return "Target(0)"
