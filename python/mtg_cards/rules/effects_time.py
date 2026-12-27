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


@more(
    "target", r"(.*\b)?target (nonland )?permanent( with a time counter on it)? or suspended card"
)
def permanent_or_suspended(t: Text, m: re.Match[str]) -> str:
    """[CR 702.62b]"""
    if m[1]:
        raise Refused(m[0])
    here = ["In(Battlefield)"]
    if m[2]:
        here.append("Not(Type(Land))")
    if m[3]:
        here.append('HasCounter("time")')
    t.targets.append(f"(what: [OneOf([AllOf({listing(here)}), AllOf([{SUSPENDED}])])])")
    t.players.append(False)
    return f"Target({len(t.targets) - 1})"


GAINS = (
    r"(?:(?:,? and|\.) [Ii]t gains suspend|"
    r"\. If (?:it|that card|the exiled card) doesn't have suspend, it gains suspend)"
)


@rule(rf"exile (.+?) (?:with|and put) ({NUM}) time counters on it{GAINS}")
def suspends(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.62a]"""
    what, slot = t.moving(m[1]), t.new_slot()
    if what.startswith(("All(", "Each(")) or "max" in "".join(t.targets):
        raise Refused(m[0])
    return [
        f'Move(what: {what}, to: Exile, counters: [("time", {t.amount(m[2])})], slot: "{slot}")',
        f'Lasting(what: Those(Slot("{slot}"), [Not(Has(Suspend))]), '
        "does: [Gain([Keyword(SuspendOnly)])], until: Forever)",
    ]


# ---- What paid for it ----


@more("thing", r"each creature that convoked (?:it|~)")
def that_convoked(t: Text, m: re.Match[str]) -> str:
    return 'PaidWith("Convoke")'


@more("value", r"the number of creatures that convoked (?:it|~)")
def how_many_convoked(t: Text, m: re.Match[str]) -> str:
    """Also those that have left since."""
    return 'Count(PaidWith("Convoke"))'


@more("filters", r"(.+?) that (crewed|saddled) (?:it|~) this turn")
def that_crewed(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 702.122c, 702.171c]"""
    return [*t.filters(m[1]), f"TappedFor({'Crew' if m[2] == 'crewed' else 'Saddle'}, This)"]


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


@rule(
    rf"return (target [^.\"]+? card from your graveyard) to the battlefield with an? ({COUNTERS}) counter "
    rf"and an? ({COUNTERS}) counter on it"
)
def with_two_kinds(t: Text, m: re.Match[str]) -> list[str]:
    what = t.target(m[1])
    kinds = ", ".join(f'("{kind_of(k)}", N(1))' for k in (m[2], m[3]))
    return [f"Move(what: {what}, to: Battlefield, counters: [{kinds}])"]


@rule(rf"put its (?:({COUNTERS}) )?counters on (~|target [^.\"]+|that creature)")
def its_counters(t: Text, m: re.Match[str]) -> list[str]:
    """As many as it had. [CR 122.8]"""
    kind = f'kind: "{kind_of(m[1])}", ' if m[1] else ""
    of = one(t, "it")
    return [f"SameCounters({kind}of: {of}, on: {t.thing(m[2])})"]


@rule(r"mill (a card|two cards) for each ([^.\"]+)")
def mill_each(t: Text, m: re.Match[str]) -> list[str]:
    n = t.each(m[2])
    return [f"Mill(who: You, count: {n if m[1] == 'a card' else f'Times(2, {n})'})"]


@more("thing", r"enchanted planeswalker")
def the_host(t: Text, m: re.Match[str]) -> str:
    return "Host(This)"
