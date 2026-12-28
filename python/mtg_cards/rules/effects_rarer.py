"""Copies of each of several things, numbers of what was there before it died, tokens as large as a
number that follows, and other sentences that a few cards have.
"""

from __future__ import annotations

import re

from ..parse import MADE, Refused, Text, about_it, exceptions, listing, more, rule
from ..words import STATS
from .effects_values import one

# ---- Copies of each ----


@rule(
    r"for each ([^,.\"]+), create (a|X) (tapped and attacking |tapped )?tokens? (?:that's a copy|that are copies) of "
    r"(?:it|that \w+)(?:, except ([^\".]+?))?"
    r"(?:\. At the beginning of the next end step, (sacrifice|exile) (?:those tokens|them))?"
)
def copy_of_each(t: Text, m: re.Match[str]) -> list[str]:
    """All at once. [CR 707.2]"""
    if n := re.fullmatch(r"of (X target [^,.\"]+)", m[1]):
        what = t.target(n[1])
        if t.players != [False]:
            raise Refused(m[0])
    elif m[1] == "of them":
        if t.targets or t.unclear or t.group != "Triggering":
            raise Refused(m[0])
        what = "Triggering"
    elif m[1].startswith("of ") or "target" in m[1]:
        raise Refused(m[0])
    else:
        what = t.all_these(m[1])
    count = f"count: {t.x()}, " if m[2] == "X" else ""
    but = f", except: {exceptions(t, m[4])}" if m[4] else ""
    how = ", tapped: true" if m[3] else ""
    if m[3] and "attacking" in m[3]:
        how += ", combat: Attacking()"
    t.unclear = True
    t.known_as = {**t.known_as, "those tokens": MADE}
    out = [f'Create({count}token: CopyOf(of: {what}{but}){how}, slot: "made")']
    if m[5]:
        out.append(
            about_it(t, f"{m[5]} those tokens at the beginning of the next end step", "made")
        )
    return out


# ---- As large as that ----


@rule(
    r"(create (?:a|a tapped|two|three)) ([^\".]+? tokens?)( with [a-z, ]+?)? (?:with|and) base power and toughness "
    r"(?:each )?equal to ([^\".]+)"
)
def as_large(t: Text, m: re.Match[str]) -> list[str]:
    """ "A green Fungus Dinosaur creature token with base power and toughness each equal to ..."."""
    if re.search(r"\d/\d|\bX\b", m[2]):
        raise Refused(m[0])
    return t.clause(f"{re.sub(' a$', ' an', m[1])} X/X {m[2]}{m[3] or ''}, where X is {m[4]}")


@rule(
    r"((?:target [^,.\"]+?|it|~) becomes? [^,.\"]+?) (?:and has|with) base power and (?:base )?toughness (?:each )?"
    r"equal to its mana value"
)
def as_large_as_its_cost(t: Text, m: re.Match[str]) -> list[str]:
    """Settled as this resolves. [CR 611.2d]"""
    [said] = t.clause(m[1])
    who = re.match(r"Lasting\(what: (This|Target\(\d+\)|Triggering), does: \[", said)
    if not who or "Base(" in said:
        raise Refused(m[0])
    n = f"ManaValue({who[1]})"
    return [f"{who[0]}Base(power: {n}, toughness: {n}), {said[who.end() :]}"]


# ---- What it had ----


@more("value", r"the number of (?:([^ ]+) )?counters (?:it|that creature|that permanent) had on it")
def counters_it_had(t: Text, m: re.Match[str]) -> str:
    """As it last was on the battlefield. [CR 608.2h]"""
    if (
        t.targets
        or t.unclear
        or t.it not in ("This", "Triggering")
        or "from: Battlefield" not in t.when
    ):
        raise Refused(m[0])
    return f'Counters("{m[1]}", {t.it})' if m[1] else f"AllCounters({t.it})"


# ---- Tokens that block ----


@rule(
    r"(create an? [^\"]+? token(?: with [a-z, ]+?)?) that's blocking (that creature|that attacker|it)"
)
def blocking_token(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 509.4]"""
    if (
        t.targets
        or t.unclear
        or not re.match(r"Blocks\(what: \[This\], whom: \[[^\]]+\], each: true", t.when)
    ):
        raise Refused(m[0])
    [made] = t.clause(m[1])
    if not made.startswith("Create(token: "):
        raise Refused(m[0])
    return [f"{made[:-1]}, combat: Blocking(what: TriggeringOther))"]


# ---- Several at once ----


@rule(
    r"([^\".]+? gains? )([^\".]+? until end of turn) and (can't be blocked [^\".]*?this turn[^\".]*)"
)
def and_unblocked(t: Text, m: re.Match[str]) -> list[str]:
    who = m[1].rsplit(" ", 2)[0]
    if "target" in who.lower() or who.lower() in ("it", "they"):
        raise Refused(m[0])
    return [*t.clause(m[1] + m[2]), *t.clause(f"{who} {m[3]}")]


# ---- What was sacrificed ----


@more("thing", r"the sacrificed creature")
def if_a_creature(t: Text, m: re.Match[str]) -> str:
    """ "Sacrifice another Zombie", which needn't be a creature. [CR 308.2]"""
    cost = t.paid_for.get("sacrificed", "")
    if "Subtype(" not in cost or "count: " in cost or "OneOf(" in cost or "Type(Creature)" in cost:
        raise Refused(m[0])
    return 'Those(Slot("sacrificed"), [Type(Creature)])'


# ---- As many of yours as you like ----


@more("filters", r"([a-z]+)s, ([a-z]+)s,? and/or ([a-z]+)s((?: you control)?)")
def three_kinds(t: Text, m: re.Match[str]) -> list[str]:
    """ "Artifacts, enchantments, and/or tokens"."""
    kinds = []
    for w in m.group(1, 2, 3):
        found = ["Token"] if w == "token" else t.filters(w)
        if len(found) != 1:
            raise Refused(m[0])
        kinds += found
    return [f"OneOf({listing(kinds)})", *(["ControlledBy(You)"] if m[4] else [])]


# ---- By how much ----


@more("value", r"the difference")
def the_difference(t: Text, m: re.Match[str]) -> str:
    if "difference" not in t.notes:
        raise Refused(m[0])
    return t.notes["difference"]


@more("condition", r"that creature has (greater|less) (power) than ~")
def beside_this(t: Text, m: re.Match[str]) -> str:
    stat, how = (m[1], m[2]) if m[1] in STATS else (m[2], m[1])
    who = one(t, "it" if m[0].startswith("it") else "that creature")
    if who == "This" or m[0].count(stat) != (2 if m[0].startswith("it") else 1):
        raise Refused(m[0])
    n = STATS[stat]
    a, b = f"{n}({who})", f"{n}(This)"
    more_, less = (a, b) if how == "greater" else (b, a)
    t.notes["difference"] = f"Sum([{more_}, Times(-1, {less})])"
    return f"Compare({a}, {'Gt' if how == 'greater' else 'Lt'}, {b})"


# ---- Whose it is ----


@more("condition", r"you (don't )?control (it|that (?:creature|permanent|artifact|land))")
def is_yours(t: Text, m: re.Match[str]) -> str:
    found = f"Is({one(t, m[2])}, [ControlledBy(You)])"
    return f"Not({found})" if m[1] else found


@more("condition", r"you control neither (creature|permanent)")
def neither_is_yours(t: Text, m: re.Match[str]) -> str:
    if len(t.targets) != 1 or t.players != [False] or "max: N(2)" not in t.targets[0]:
        raise Refused(m[0])
    return "Not(Exists([Among(Target(0)), ControlledBy(You)]))"


@rule(
    r"((?:target opponent|that player|target player) gains control of ([^.\"]+?))\. If they do, "
    r"([^\"]+)"
)
def if_they_gain_it(t: Text, m: re.Match[str]) -> list[str]:
    if " until " in m[1]:
        raise Refused(m[0])
    *before, gain = t.clause(m[1])
    what = re.fullmatch(
        r"Lasting\(what: (This|Target\(\d+\)), does: \[Control\((.+)\)\], until: Forever\)", gain
    )
    if before or not what:
        raise Refused(gain)
    state = t.copy()
    state.known_as = {"they": what[2], "it": what[1]} if what[1] != "This" else {"they": what[2]}
    then = state.effects(m[3].removesuffix(".") + ".")
    t.targets, t.players, t.slots, t.unclear = state.targets, state.players, state.slots, True
    return [gain, f"If(cond: Is({what[1]}, [ControlledBy({what[2]})]), then: {listing(then)})"]


# ---- What may become a creature ----


@rule(
    r"you may have (target [^\".]+?|it|~) become ([^\".]+? until end of turn)\. It's still a land"
)
def may_become(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: {listing(t.clause(f"{m[1]} becomes {m[2]}. It's still a land"))})"]
