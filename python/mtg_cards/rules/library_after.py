"""What a sentence adds about something that was just moved, chosen, or paid."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, line_rule, listing, more, rule
from .library import (
    WHO,
    by_whom,
    first_rule,
    kind_of,
    remember,
    seen,
    several,
)

# ---- It can't come back ----

AWAY = r"would leave the battlefield, exile it instead of putting it anywhere else"


@rule(rf"if (it|that creature|the creature|that permanent|that card) {AWAY}")
def never_back(t: Text, m: re.Match[str]) -> list[str]:
    """Whatever abilities it has or loses. [CR 614.6]"""
    ref = t.thing("it" if m[1] == "the creature" else m[1])
    if not ref.startswith("Slot("):
        raise Refused(m[0])
    return [
        f"Rules(rules: [Replace(would: Move(what: [Among({ref})], from: Battlefield), "
        "does: [To(zone: Exile)])], until: Forever)"
    ]


@line_rule(rf"If ~ {AWAY}\.?")
def leaves_for_good(p: object, m: re.Match[str]) -> list[str]:
    return ["Replace(would: Move(what: [This], from: Battlefield), does: [To(zone: Exile)])"]


@rule(r"it's an? (artifact|enchantment|artifact creature|enchantment creature)")
def is_only(t: Text, m: re.Match[str]) -> list[str]:
    """What has just been put onto the battlefield is that, and none of its other card types.
    [CR 205.1a]"""
    s = seen(t)
    if not s.one or s.one.many or s.one.zone != "Battlefield" or not s.fresh:
        raise Refused(m[0])
    types = [f"{x.title()}" for x in m[1].split()]
    return [
        f"Lasting(what: {s.one.ref}, does: [CardTypes(types: {listing(types)})], until: Forever)"
    ]


# ---- One case and the other ----


def first_the_condition(what: str, cond: str) -> str:
    """ "Put a counter on ~ if its power is 3 or less": the "if" comes first, and what the text has
    not mentioned yet then can't be what it is about."""
    said = what.replace("until end of turn", "")
    if (
        re.search(r"\b(?:if|until|unless|instead|when|whenever|at|for as long as)\b", said, re.I)
        or re.match(r"able\b|you (?:do|don't|can)\b", cond)
        # "Gains trample if it's red, and gains vigilance if it's white".
        or re.search(r", | if ", cond)
    ):
        raise Refused(f"if {cond}")
    if re.search(r"\b(?:it|its|it's|they|their|them|that|those)\b", cond):
        if re.search(r"\b(?:target|token|counter on (?!~|that|it))", what):
            raise Refused(f"what it is, if {cond!r} is asked first")
        if "~" in what and not re.search(r"\b(?:that|it|those)\b", what):
            cond = re.sub(r"\bits\b", "~'s", re.sub(r"\bit\b(?!')", "~", cond))
    return f"If {cond}, {what[:1].lower()}{what[1:]}."


@rule(
    r"([^.]+?) if ([^.]+)\. (?:Otherwise|If (?:it|you|they) (?:doesn't|don't|isn't|aren't)[^.,]*), ([^.]+)"
)
def turned_round(t: Text, m: re.Match[str]) -> list[str]:
    """ "Put it onto the battlefield if it's a land card. Otherwise, put it into your hand." """
    if not (other := re.search(r"\. (Otherwise|If .+?), ", m[0])) or not opposite(m[2], other[1]):
        raise Refused(m[0])
    if may := re.match(r"(?i)you may (?!have )", m[1]):
        # What they may do and don't is another case in which it isn't done.
        said, cond = m[1][may.end() :], t.condition(m[2])
        if other[1] != "Otherwise" or re.search(r"\b(?:may|target)\b", said + m[3]):
            raise Refused(m[0])
        first, second = t.copy(), t.copy()
        does = listing(first.effects(f"{said}."))
        instead = listing(second.effects(f"{m[3]}."))
        t.slots = max(first.slots, second.slots)
        remember(t, pile=seen(t).pile, one=None)
        return [
            f"If(cond: {cond}, then: [May(then: {does}, or_else: {instead})], or_else: {instead})"
        ]
    if re.search(r"\bmay\b", m[1]):
        raise Refused("what happens if they may and don't")
    return t.effects(f"{first_the_condition(m[1], m[2])} Otherwise, {m[3]}.")


def opposite(cond: str, other: str) -> bool:
    if other == "Otherwise":
        return True
    said = other.removeprefix("If ").replace("don't ", "").replace("doesn't ", "")
    return re.sub(r"\bit\b", "that creature", said) == re.sub(r"\bit\b", "that creature", cond)


@first_rule(r"(you may [^.]+?) if ([^.]+)")
@rule(r"([^.]+?) if ([^.]+)")
def only_if_so(t: Text, m: re.Match[str]) -> list[str]:
    """Who knows whether "gain 2 life and draw a card if ..." is about both?"""
    at = t.cards.about.lower().find(m[0].lower())
    before, then = t.cards.about[: max(at, 0)], t.cards.about[at + len(m[0]) :]
    if (
        " and " in m[1]
        or ", then " in m[1]
        or re.search(r"[^,] and $", before)
        or then.startswith(" and ")
    ):
        raise Refused(m[0])
    return t.effects(first_the_condition(m[1], m[2]))


@rule(r"([^.]+?), then ([^.,]+?) if ([^.,]+)")
def more_if_so(t: Text, m: re.Match[str]) -> list[str]:
    """ "Draw two cards, then draw another card if ...": the first happens anyway. [CR 608.2c]"""
    if " and " in m[2] or not t.cards.about.lower().endswith(f"{m[0]}.".lower()):
        raise Refused(m[0])
    return [*t.clause(m[1]), *t.effects(first_the_condition(m[2], m[3]))]


@more("condition", r"you put (an?) ([^.,]+?) onto the battlefield this way")
def was_put_there(t: Text, m: re.Match[str]) -> str:
    s = seen(t)
    if not s.one or s.one.many or s.one.zone != "Battlefield":
        raise Refused(m[0])
    kind = m[2] if m[2].endswith("card") else f"{m[2]} card"
    return f"Is({s.did or s.one.ref}, {listing(kind_of(t, kind))})"


# ---- Milled and cast ----


@rule(rf"({WHO}) mills? ({NUM}) cards?")
def mills_some(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    return [f"Mill(who: {who}, count: {t.amount(m[2])})"]


@rule(rf"(?:({WHO}) )?mills? cards equal to ([^.]+)")
def mills_as_many(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    if several(who) and re.search(r"\btheir\b", m[2]):
        # Each of them as many as they have themselves.
        slot = t.new_slot()
        before, t.that_player = t.that_player, f'Slot("{slot}")'
        n = t.value(m[2])
        t.that_player, t.subject = before, who
        remember(t, pile=None, one=None, taken=())
        return [
            f'ForEach(what: {who}, slot: "{slot}", do: [Mill(who: Slot("{slot}"), count: {n})])'
        ]
    n = t.value(m[2])
    t.subject = who
    return [f"Mill(who: {who}, count: {n})"]


@rule(
    r"choose (target [^.]*?cards?[^.]*? in (?:your|a|an opponent's) graveyard)\. You may (cast|play) (?:that card|it) this turn"
)
def play_target(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target(m[1])
    slot = t.new_slot()
    card = f'Slot("{slot}")'
    what = card if m[2] == "play" else f"Those({card}, [Not(Type(Land))])"
    remember(t, pile=None, one=None, taken=())
    return [f'Note(what: {ref}, slot: "{slot}")', f"Rules(rules: [MayPlay(what: {what})])"]
