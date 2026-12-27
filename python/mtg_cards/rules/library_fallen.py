"""What was put into a graveyard this way, whatever put it there: "for each creature card put into a
graveyard this way", "return a creature card put into your graveyard this way".

It is noted as it is destroyed, sacrificed, milled or moved, and asked for where it went. With
something that exiles it instead, it wasn't put there.
"""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import NAMED_LATER, NUM, Refused, Text, listing, more
from .library import (
    FALLEN,
    Cards,
    closing,
    fallen_from,
    first_rule,
    innermost,
    kind_of,
    remember,
)

THIS_WAY = r"(?:that (?:was|were) )?put into (a|your|their|its owner's|their owners?'s?) graveyards? this way"
MADE = 'slot: "fallen"'


def name_fallen(found: list[str], more_: list[str]) -> list[str]:
    """What the last effect that can put something there did it to."""
    text = str(more_)
    if 'Slot("fallen")' not in text or MADE in str(found) + text:
        return found
    for i, x in enumerate(more_):
        # What happens later has as many as there are now.
        at = x.find(f"Count(Those({FALLEN}") if x.startswith("Delayed(") else -1
        if at >= 0:
            to = closing(x, at + len("Count(")) + 1
            more_[i] = f'{x[:at]}Stored("fell"){x[to:]}'
            more_[:0] = [f'Remember(slot: "fell", value: {x[at:to]})', 'Link("fell")']
            break
    for i in reversed(range(len(found))):
        inner, end = innermost(found[i])
        if m := re.fullmatch(r"(?:Destroy|DestroyForGood)\((.+)\)", inner):
            return [*found[:i], f"Note(what: {m[1]}, {MADE})", *found[i:]]
        if re.match(r"(?:Sacrifice|Mill|Discard)\(", inner) or re.match(
            r"Move\(what: .+, to: Graveyard\b", inner
        ):
            whole = found[i][: len(found[i]) - len(end)]
            if m := re.search(r', slot: ("[^"]+")\)$', whole):
                note = f"Note(what: Slot({m[1]}), {MADE})"
                return [*found[:i], f"{whole}{end}", note, *found[i + 1 :]]
            return [*found[:i], f"{whole[:-1]}, {MADE}){end}", *found[i + 1 :]]
        if re.search(r"Destroy|Sacrifice\(|Mill\(|to: Graveyard|Discard\(", found[i]):
            raise Refused("what was put into a graveyard")
    return found


NAMED_LATER.append(name_fallen)


def fallen(t: Text, kind: str, whose_: str) -> str:
    kind = re.sub(r"\bcards\b", "card", kind)
    if kind.endswith("card"):
        f = ["Not(Token)", *kind_of(t, kind)]
    else:
        # A token was put there as well, for as long as this resolves.
        f = [] if kind.rstrip("s") == "permanent" else Text(t.cards).filters(kind)
        if any(re.search(r"Controlled|Other|In\(|Tapped|Attack|Block|Token", x) for x in f):
            raise Refused(f"what it was like: {kind!r}")
    return f"Those({FALLEN}, {listing([*fallen_from(t, whose_), *f])})"


@more("value", rf"(?:the number of )?(.+?s) {THIS_WAY}")
@more("each", rf"(.+?) {THIS_WAY}")
def how_many_fell(t: Text, m: re.Match[str]) -> str:
    return f"Count({fallen(t, m[1], m[2])})"


@more("value", rf"the (greatest|total) (power|mana value|toughness) (?:among|of) (.+?s) {THIS_WAY}")
def how_big_they_are(t: Text, m: re.Match[str]) -> str:
    stat = {"power": "Power", "mana value": "ManaValue", "toughness": "Toughness"}[m[2]]
    those = fallen(t, m[3], m[4])
    return f"Highest({stat}, {those})" if m[1] == "greatest" else f"{stat}({those})"


@more(
    "condition",
    rf"(an?|{NUM} or more|no|that) ([^.,]+?) (?:is|are|was|were) put into (a|your|their|that) graveyards? this way",
)
def did_fall(t: Text, m: re.Match[str]) -> str:
    n, kind = m[1], m[2]
    if n == "that":
        # The one that this was done to.
        if len(t.targets) != 1 or any(t.players) or "max" in t.targets[0]:
            raise Refused(m[0])
        return f"Is(Those(Now(Target(0)), [In(Graveyard)]), {listing([] if kind != 'creature card' else ['Not(Token)', 'Type(Creature)'])})"
    those = fallen(t, kind, m[3])
    last = len(t.targets) - 1
    objects = [i for i, x in enumerate(t.players) if not x]
    if n in ("a", "an") and objects == [last] and "max" not in t.targets[last]:
        card = Cards(f"Now(Target({last}))", False, "Graveyard", "", "moved")
        remember(t, pile=None, taken=(), one=card, fresh=True)
    if n in ("a", "an", "no"):
        return f"Not(Is({those}, []))" if n == "no" else f"Is({those}, [])"
    cmp, value = t.how_many(n)
    return f"Compare(Count({those}), {cmp}, {value})"


@first_rule(rf"for each ([^,]+?) {THIS_WAY}, (?:its|that \w+'s) (controller|owner) ([^.]+)")
def each_that_fell(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever controlled it as it left is its controller here. [CR 608.2h]"""
    slot = t.new_slot()
    one = f'Slot("{slot}")'
    f = ["In(Graveyard)", *fallen_from(t, m[2])]
    if m[1].endswith("card"):
        f += ["Not(Token)", *kind_of(t, m[1])]
    elif m[1] != "permanent":
        f += Text(t.cards).filters(m[1])
    u = deepcopy(t)
    who = "Controller" if m[3] == "controller" else "Owner"
    u.that_player, u.subject = f"{who}({one})", None
    done = u.clause(f"that player {m[4]}")
    if len(u.targets) != len(t.targets):
        raise Refused(m[0])
    t.slots, t.used_x = u.slots, u.used_x
    return [
        f'ForEach(what: Slot("fallen"), slot: "{slot}", do: '
        f"[If(cond: Is(Now({one}), {listing(f)}), then: {listing(done)})])"
    ]


@more("thing", rf"(?:each|all|the) (.+?) {THIS_WAY}")
def all_that_fell(t: Text, m: re.Match[str]) -> str:
    return fallen(t, m[1], m[2])
