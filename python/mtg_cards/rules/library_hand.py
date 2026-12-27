"""Discarding and drawing."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import NUM, Refused, Text, listing, rule
from .library import (
    ANY_NUMBER,
    COUNTED,
    WHO,
    Cards,
    by_whom,
    chooses,
    kind_of,
    known,
    remember,
    seen,
    several,
)

NEXT_UPKEEP = "when: Step(step: Upkeep, whose: Players), "


def by(who: str) -> str:
    return "" if who == "You" else f"who: {who}, "


def times_each(t: Text, n: str, each: str) -> str:
    """How many "two cards for each creature you control" are."""
    times = re.fullmatch(r"N\((\d+)\)", t.amount(n))
    if not times:
        raise Refused(f"{n} for each {each}")
    c = t.each(each)
    return c if times[1] == "1" else f"Times({times[1]}, {c})"


@rule(rf"(?:({WHO}) )?(may )?discards? (.+)")
def discards(t: Text, m: re.Match[str]) -> list[str]:
    who, p = by_whom(t, m[1], m[0]), m[3]
    if "unless" in p or " and " in p.replace(" and/or ", " "):
        raise Refused(m[0])
    hand = ["In(Hand)", *([] if who == "Players" else [f"OwnedBy({who})"])]
    out: list[str] = []
    slot = t.new_slot()
    many, much = True, f'Count(Slot("{slot}"))'
    if found := known(t, p):
        if found.zone != "Hand":
            raise Refused(m[0])
        out = [f'Discard(who: {who}, these: {found.ref}, slot: "{slot}")']
        many = found.many
    elif re.fullmatch(r"(?:your|their) hand|all (?:the )?cards in (?:your|their) hand", p):
        out = [f'Discard(who: {who}, these: All({listing(hand)}), slot: "{slot}")']
    elif n := re.fullmatch(r"all (.+)", p):
        f = kind_of(t, n[1])
        if not f:
            raise Refused(m[0])
        out = [f'Discard(who: {who}, these: All({listing([*hand, *f])}), slot: "{slot}")']
    elif n := re.fullmatch(rf"(any number of|up to {NUM}) (.+)", p):
        if who in ("Players", "Opponents"):
            raise Refused(m[0])
        most = ANY_NUMBER if n[1].startswith("any") else t.amount(n[1].removeprefix("up to "))
        picked = t.new_slot()
        out = [
            chooses(who, [*hand, *kind_of(t, n[2])], "N(0)", most, picked, False, False),
            f'Discard(who: {who}, these: Slot("{picked}"), slot: "{slot}")',
        ]
    elif n := re.fullmatch(r"(?:cards equal to|a number of cards equal to) (.+)", p):
        out = [f'Discard(who: {who}, count: {t.value(n[1])}, slot: "{slot}")']
    elif n := re.fullmatch(rf"({NUM}) cards? for each (.+)", p):
        out = [f'Discard(who: {who}, count: {times_each(t, n[1], n[2])}, slot: "{slot}")']
    elif n := re.fullmatch(rf"({NUM}) (.+?)( at random)?", p):
        count_ = t.amount(n[1])
        f = kind_of(t, n[2])
        many = count_ != "N(1)" or who in ("Players", "Opponents")
        c = f", count: {count_}" if count_ != "N(1)" else ""
        w = f", what: {listing(f)}" if f else ""
        out = [f'Discard(who: {who}{c}{w}{", random: true" if n[3] else ""}, slot: "{slot}")']
        if re.fullmatch(r"N\(\d+\)", count_):
            much = ""
        elif n[1] == "that many":
            # "Draw that many cards, then discard that many cards. You gain that much life."
            much = count_
    else:
        raise Refused(m[0])
    cards = Cards(f'Slot("{slot}")', many, "Graveyard", who, "discarded")
    remember(t, pile=cards, taken=(), one=cards, chosen=bool(m[2]))
    t.much = None if several(who) else much or None
    if m[2]:
        return [f"May({by(who)}then: {listing(out)})"]
    return out


MOST = r"cards equal to the greatest number of cards a player discarded this way"


@rule(rf"(?:({WHO}) )?(may )?draws? (.+)")
def draws(t: Text, m: re.Match[str]) -> list[str]:
    who, p = by_whom(t, m[1], m[0]), m[3]
    before: list[str] = []
    did = seen(t).one
    if did and several(who) and did.of == who and did.how in COUNTED and did.many and seen(t).fresh:
        t.much = f"Count({did.ref})"
    if n := re.fullmatch(rf"({NUM}) (?:additional |more )?cards?", p):
        c = t.amount(n[1])
    elif re.fullmatch(r"an additional card", p):
        c = "N(1)"
    elif n := re.fullmatch(rf"(that many) cards (plus|minus) ({NUM})", p):
        if n[2] == "minus":
            raise Refused(m[0])
        c = f"Sum([{t.amount(n[1])}, {t.amount(n[3])}])"
    elif n := re.fullmatch(rf"up to ({NUM}) cards", p):
        if who in ("Players", "Opponents"):
            raise Refused(m[0])
        slot = t.new_slot()
        before = [f'ChooseNumber({by(who)}max: {t.amount(n[1])}, slot: "{slot}")']
        c = f'Stored("{slot}")'
    elif re.fullmatch(MOST, p):
        if not did or did.how != "discarded" or not several(did.of):
            raise Refused(m[0])
        most, one = t.new_slot(), t.new_slot()
        theirs = f'Count(Those({did.ref}, [OwnedBy(Slot("{one}"))]))'
        more = f'Compare({theirs}, Gt, Stored("{most}"))'
        keep = f'If(cond: {more}, then: [Remember(slot: "{most}", value: {theirs})])'
        before = [
            f'Remember(slot: "{most}", value: N(0))',
            f'ForEach(what: {did.of}, slot: "{one}", do: [{keep}])',
        ]
        c = f'Stored("{most}")'
    elif n := re.fullmatch(r"(?:cards equal to|a number of cards equal to) (.+)", p):
        c = t.value(n[1])
    elif n := re.fullmatch(rf"({NUM}) cards? for each (.+)", p):
        c = times_each(t, n[1], n[2])
    else:
        raise Refused(m[0])
    if several(who) and re.search(r"Slot\(", c):
        # As many as each of them did it to.
        ref = re.search(r"Count\((Slot\(\"[^\"]+\"\))\)", c)
        if not ref or m[2]:
            raise Refused(m[0])
        slot = t.new_slot()
        c = c.replace(ref[1], f'Those({ref[1]}, [OwnedBy(Slot("{slot}"))])')
        return [
            f'ForEach(what: {who}, slot: "{slot}", do: [Draw(who: Slot("{slot}"), count: {c})])'
        ]
    out = [*before, f"Draw(who: {who}{'' if c == 'N(1)' else f', count: {c}'})"]
    if m[2]:
        return [f"May({by(who)}then: {listing(out)})"]
    return out


@rule(rf"((?:{WHO} )?(?:may )?draws? [^.]*?cards?) at the beginning of the next turn's upkeep")
def draw_later(t: Text, m: re.Match[str]) -> list[str]:
    """The oldest way to draw a card."""
    if re.search(r"\bthat (?:many|much)\b", m[1]):
        raise Refused(m[0])
    u = deepcopy(t)
    found = u.clause(m[1])
    if len(u.targets) != len(t.targets) or re.search(r"\bX\b", str(found)):
        raise Refused(m[0])
    t.slots = u.slots
    return [f"Delayed(ability: ({NEXT_UPKEEP}body: (effects: {listing(found)})))"]
