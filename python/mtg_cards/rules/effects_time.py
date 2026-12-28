"""Time counters, suspended cards, what paid for something, and several things that depend on what
something is.
"""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, listing, more, rule
from .effects_counters import kind_of
from .effects_values import one

# ---- Suspended cards ----

SUSPENDED = 'In(Exile), Has(Suspend), HasCounter("time")'


GAINS = (
    r"(?:(?:,? and|\.) [Ii]t gains suspend|"
    r"\. If (?:it|that card|the exiled card) doesn't have suspend, it gains suspend)"
)


# ---- What paid for it ----


OLD = {"modular": "Modular", "level up": "LevelUp", "fading": "Fading", "vanishing": "Vanishing"}


@more("filters", rf"(.+?) with ({'|'.join(OLD)})(?P<rest> you control)?")
def with_old(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1] + (m["rest"] or "")), f"Has({OLD[m[2]]})"]


# ---- If it is that ----


@rule(
    rf"((?:put (?:{NUM}) (?:additional )?(?:{COUNTERS}) counters? on|[^.\"]*?) ?"
    r"(?:target [^.\"]+?|it|that creature|that permanent)(?: gets [^.\"]+? until end of turn)?) "
    rf"if (it's|its|it has|it doesn't have) ([^.\",]+?)"
    rf"(?:(?: and|\. Put) an? ({COUNTERS}) counter on it if it's an? ([a-z]+))?"
)
def if_it_is(t: Text, m: re.Match[str]) -> list[str]:
    """ "Put a +1/+1 counter on it if it's a creature and a loyalty counter on it if it's ..."."""
    if re.search(r"\binstead\b|\band\b|\bunless\b", m[0].partition(" and a")[0]):
        raise Refused(m[0])
    n = len(t.targets)
    does = t.clause(m[1])
    if len(t.targets) > n:
        if len(t.targets) != n + 1 or t.players[n] or "max" in t.targets[n]:
            raise Refused(m[0])
        it = f"Target({n})"
    else:
        it = one(t, "it")
    if len(does) != 1 or it not in does[0]:
        raise Refused(m[0])
    return [when_it_is(t, it, m[2], m[3], does[0])] + (
        [when_it_is(t, it, "it's", f"a {m[5]}", f'PutCounters(kind: "{kind_of(m[4])}", on: {it})')]
        if m[4]
        else []
    )


def when_it_is(t: Text, it: str, word: str, what: str, does: str) -> str:
    state = Text(t.cards, targets=list(t.targets), players=list(t.players), it=it, spell=t.spell)
    if word == "it's":
        kinds = state.filters(re.sub(r"^an? ", "", what)) if re.match("an? ", what) else None
        if kinds is None:
            f = state.adjective(what)
            if not f or ";" in f:
                raise Refused(what)
            kinds = [f]
        cond = f"Is({it}, {listing(kinds)})"
    else:
        cond = state.condition(f"{word} {what}")
        if it not in cond:
            raise Refused(what)
    return f"If(cond: {cond}, then: [{does}])"


# ---- Counters of two kinds ----


@rule(r"mill (a card|two cards) for each ([^.\"]+)")
def mill_each(t: Text, m: re.Match[str]) -> list[str]:
    n = t.each(m[2])
    return [f"Mill(who: You, count: {n if m[1] == 'a card' else f'Times(2, {n})'})"]


@more("thing", r"enchanted planeswalker")
def the_host(t: Text, m: re.Match[str]) -> str:
    return "Host(This)"
