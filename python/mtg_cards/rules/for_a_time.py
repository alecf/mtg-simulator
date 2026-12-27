"""The time in front: "until end of turn, ..." before anything that lasts, be it said about several
things, or a rule that a permanent could have as well."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from copy import copy, deepcopy

from ..parse import (
    DURATIONS,
    LASTS,
    PLAIN,
    VERB,
    Refused,
    Said,
    Text,
    hide,
    last_rule,
    lasting,
    listing,
    more,
    one_thing,
    show,
    split_verb,
)
from ..ron import Node, read, write

#: What rules can say for a time. Of what changes objects it would have to be known which ones it
#: found as it began. [CR 611.2c]
RULES = {
    "Cant", "Must", "Replace", "PlayersHave", "HandSize", "MoreLands", "CostChange", "AttackCost",
    "BlockCost", "AsThoughFlash", "AnyMana", "MayPlayFrom", "Shows", "UsesToughness", "AttackAsThough",
    "BlockAsThough", "DamageAsThough", "TargetAsThough", "MoreBlocks", "AssignsAsUnblocked",
    "LoyaltyTwice", "AsThoughUnused",
}  # fmt: skip
#: Words for something that only the effect knows, so that no permanent could say them.
KNOWN_HERE = re.compile(
    r"\btarget\b|\bthis way\b|\bthis turn\b|\bchosen\b|\b(?:that|those) (?:player|creature|card|spell|"
    r"permanent|opponent|artifact|land)s?\b|\benters?\b.*\btapped\b"
)
#: Where one thing said may end and the next begin.
JOINS = re.compile(r", and |, | and ")
SUBJECT = re.compile(rf"(?:you|[^,]+?) (?:each )?(?:{VERB}|gain control)\b")


@last_rule(rf"({LASTS}), ((?s:.+))")
def for_a_time(t: Text, m: re.Match[str]) -> list[str]:
    """What one sentence says will be so for a time, all of it for the same time."""
    until, body = m[1].lower(), m[2]
    for way in (as_a_rule, one_by_one):
        state = deepcopy(t)
        try:
            found = way(state, body, until)
        except Refused:
            continue
        t.__dict__.update(state.__dict__)
        return found
    raise Refused(f"for a time {body!r}")


def as_a_rule(t: Text, body: str, until: str) -> list[str]:
    """ "Your opponents can't cast spells", as a permanent might say. [CR 611.2c, 613.11]"""
    if KNOWN_HERE.search(body):
        raise Refused(body)
    line = body[:1].upper() + body[1:] + "."
    try:
        found = t.cards.static(line)
    except Refused:
        cards = copy(t.cards)
        cards.holes = None
        found = cards.abilities(line, False, False)
    if any("{X}" in r for r in found):
        # What is paid is asked much later, but X is what was announced for this.
        found = [
            r[:-1].replace('cost: [Mana("{X}")]', 'cost: [Mana("{1}")]') + f", times: {t.x()})"
            if r.startswith(("AttackCost(", "BlockCost(")) and "times:" not in r
            else r
            for r in found
        ]
        if any("{X}" in r for r in found):
            raise Refused(f"which X {body!r}")
    for r in found:
        node = read(r)
        if not isinstance(node, Node) or node.name not in RULES:
            raise Refused(f"for a time {r}")
        if node.name == "Replace" and "Enter(" in r and "Enter(what:" not in r:
            raise Refused("this permanent entering")
    end = "" if DURATIONS[until] == "EndOfTurn" else f", until: {DURATIONS[until]}"
    return [f"Rules(rules: {listing(found)}{end})"]


def one_by_one(t: Text, body: str, until: str) -> list[str]:
    """ "Target creature gets +2/+2 and other creatures you control get +1/+1"."""
    shown, quotes = hide(body)
    value = ""
    if m := re.fullmatch(r"(.+), (where X is [^.]+)", shown):
        shown, value = m[1], m[2]
    for parts in ways(shown):
        state, left = deepcopy(t), list(quotes)
        out: list[str] = []
        try:
            for part in parts:
                part = show(part, left)
                if value and re.search(r"\bX\b", part):
                    part += f", {value}"
                found = one_of(state, part, until)
                for f in found:
                    lasts(f, DURATIONS[until])
                out += found
        except Refused:
            continue
        t.__dict__.update(state.__dict__)
        return out
    raise Refused(f"for a time {body!r}")


def one_of(t: Text, part: str, until: str) -> list[str]:
    if (m := re.match(r"(?:each |all )?other (?=[a-z])", part)) and (what := t.same):
        # Other than what the sentence was about before.
        if not re.fullmatch(r"Target\(\d\)|This", what):
            raise Refused(f"other than which {part!r}")
        for who, said in split_verb(part[m.end() :]):
            state = deepcopy(t)
            try:
                those = [*Text(t.cards).filters(who), f"Not(Among({what}))"]
                found = lasting(state, "\0", said, DURATIONS[until], what=f"All({listing(those)})")
            except Refused:
                continue
            t.__dict__.update(state.__dict__)
            return found
        raise Refused(f"other {part!r}")
    part = part.removeprefix("you ") if part.startswith("you gain control of ") else part
    return t.effects(f"{until[:1].upper()}{until[1:]}, {part}.")


def ways(text: str) -> Iterable[list[str]]:
    """Each way to cut this into several, everything with something that it is about."""
    cuts = [
        c
        for c in JOINS.finditer(text)
        if SUBJECT.match(text[c.end() :]) and not re.match(rf"(?:{VERB})\b", text[c.end() :])
    ]
    for c in cuts:
        yield [text[: c.start()], text[c.end() :]]
        for rest in ways(text[c.end() :]):
            yield [text[: c.start()], *rest]


def lasts(effect: str, until: str) -> None:
    """Refuses anything but what is so for just that time."""
    node = read(effect)
    if not isinstance(node, Node) or node.name not in ("Lasting", "Rules", "BecomeCopy"):
        raise Refused(f"for a time {effect}")
    end = node.get("until")
    if (write(end) if end is not None else "EndOfTurn") != until:
        raise Refused(f"until when {effect}")


# ---- What is said for a time ----


@more(
    "says",
    r"(.+?),? and its activated abilities can't be activated( unless they're mana abilities)?",
)
def not_even_activated(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    one_thing(t, m[1], out, own, None)
    mana = "" if m[2] else ", mana: true"
    out.rules.append(f"Cant(what: Use(Abilities(of: WHAT{mana})))")


@more("says", r"can't have ([a-z ,]+)")
def cant_have(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    """ "Lose hexproof and can't have or gain hexproof". [CR 113.11]"""
    words = re.split(r",? or |, ", m[1].removeprefix("or gain "))
    if not all(w in PLAIN for w in words):
        raise Refused(m[0])
    out.does.append(f"CantHave({listing(PLAIN[w] for w in words)})")


@more(
    "says",
    r"(?:isn't|aren't|is no longer|are no longer) (?:an? )?(artifact|creature|enchantment)s?",
)
def no_longer(
    t: Text, m: re.Match[str], out: Said, own: bool, number_of: Callable[[str], str]
) -> None:
    out.does.append(f"LoseCardTypes([{m[1].title()}])")
