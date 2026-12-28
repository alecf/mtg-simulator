"""Searching libraries, and other zones along with them."""

from __future__ import annotations

import json
import re
from itertools import combinations

from ..parse import NUM, Refused, Text, as_a_whole, listing, more, rule
from ..words import POSS
from .library import (
    ANY_NUMBER,
    DID_SEARCH,
    SEARCHED,
    WHO,
    Cards,
    by_whom,
    kind_of,
    remember,
    seen,
    whose,
)

ZONES = (
    r"(?:library|library and graveyard|graveyard and library|graveyard, hand, and library|"
    r"library, hand, and graveyard|hand and library|graveyard and hand|"
    r"library, hand,? and/or graveyard|graveyard, hand,? and/or library|library and/or graveyard|graveyard and/or library|hand and/or library)"
)


def found_like(t: Text, p: str) -> list[tuple[str, list[str], bool, list[str]]]:
    """What is searched for: how many at most, what each is like, whether they are several, and
    what is said of all of them together.
    "A Forest card and a Plains card" are two parts of one search."""
    # "An Aura card and/or an Equipment card": nobody has to find what is hidden. [CR 701.23b]
    parts = re.split(
        r",? and(?:/or)? (?=(?:an?|up to one) .*\bcard)|, (?=(?:an?|up to one) .*\bcard)", p
    )
    if re.search(r", or an? ", p):
        parts = [p]  # One card that is like any of these.
    if len(parts) > 1:
        if not all(re.match(r"(?:an?|up to one) .*\bcard\b", x) for x in parts):
            raise Refused(p)
        return [one for x in parts for one in found_like(t, x)]
    p, whole = as_a_whole(t, p)
    m = re.fullmatch(
        rf"(?:(up to |exactly )?({NUM})|(any number of)|(all)|(that many)|up to (that many)) (.*\bcards?\b.*)",
        p,
    )
    if not m:
        raise Refused(f"search for {p!r}")
    f = kind_of(t, m[7])
    if m[3] or m[4]:
        if not f:
            raise Refused(p)
        if m[4] and whole:
            raise Refused(p)
        return [(ANY_NUMBER, f, True, whole)]
    word = m[2] or m[5] or m[6]
    n = t.amount(word)
    if whole and n == "N(1)":
        raise Refused(p)
    if (m[1] or m[6]) and not f and not whole and n != "N(1)":
        # Without a quality as many as possible have to be found.
        if m[1] == "exactly ":
            raise Refused(p)
        # Any card is like this, and so they may find fewer. [CR 701.23d]
        f = ["Not(Token)"]
    return [(n, f, n != "N(1)", whole)]


def may_find_fewer(p: str) -> bool:
    """ "Any number of" and "up to four": also in a graveyard, where everybody sees what there is and
    a card that is asked for has to be found otherwise. [CR 701.23b]"""
    return p.startswith(("any number of ", "up to "))


@rule(rf"(?:({WHO}) )?(may )?search(?:es)? ({POSS}) ({ZONES}) for (.+)")
def search(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    of = whose(t, m[3], who)
    if of in ("Players", "Opponents") and of != who:
        raise Refused(m[0])
    zones = [z.title() for z in ("library", "graveyard", "hand") if z in m[4]]
    if "and/or" in m[4]:
        return search_some(t, m, who, of, zones)
    # "And reveal it" and "and exile them" are read by themselves.
    if re.search(r"\b(?:reveal|put|exile)s?\b", m[5]):
        raise Refused(m[0])
    parts = found_like(t, m[5])
    out: list[str] = []
    slots: list[str] = []
    searched = ""
    for i, (most, what, _, whole) in enumerate(parts):
        slot = t.new_slot()
        bits = []
        if who != "You":
            bits.append(f"who: {who}")
        if of != who:
            bits.append(f"of: {of}")
        if m[2] and i == 0:
            searched = t.new_slot()
            bits.append(f'optional: "{searched}"')
        if zones != ["Library"]:
            bits.append(f"zones: {listing(zones)}")
        if what:
            bits.append(f"what: {listing(what)}")
        if most != "N(1)":
            bits.append(f"max: {most}")
        if "Graveyard" in zones and may_find_fewer(m[5]):
            bits.append("up_to: true")
        if whole:
            bits.append(f"together: {listing(whole)}")
        if i:
            bits.append("again: true")
        out.append(f"Search({', '.join([*bits, f'slot: {chr(34)}{slot}{chr(34)}'])})")
        slots.append(slot)
    many = len(parts) > 1 or parts[0][2] or who in ("Players", "Opponents")
    refs = [f'Slot("{x}")' for x in slots]
    ref = refs[0] if len(refs) == 1 else f"Each({listing(refs)})"
    zone = "Library" if zones == ["Library"] else ""
    each = who in ("Players", "Opponents") and len(parts) == 1 and not parts[0][2]
    cards = Cards(ref, many, zone, of, "found", each)
    if of.startswith(("Controller(", "Owner(")) and True not in t.players:
        t.that_player = of
    mine = who == of == "You" and "Library" in zones
    remember(t, pile=cards, taken=(), one=cards, chosen=False, searched=mine)
    # "Then shuffles": only whoever did search.
    t.subject = f'Slot("{searched}")' if searched else who
    if searched:
        t.notes[t.subject] = who
    return out


def search_some(t: Text, m: re.Match[str], who: str, of: str, zones: list[str]) -> list[str]:
    """ "Search your library and/or graveyard": you say which first, and only those are searched."""
    if who != "You" or of != "You" or m[2] or re.search(r"\b(?:reveal|put|exile)s?\b", m[5]):
        raise Refused(m[0])
    parts = found_like(t, m[5])
    if len(parts) > 1:
        raise Refused(m[0])
    most, f, many, whole = parts[0]
    slot, which = t.new_slot(), t.new_slot()
    some = [c for n in range(1, len(zones) + 1) for c in combinations(zones, n)]
    words = [" and ".join(c).lower() for c in some]
    choose = [f"ChooseWord(from: Named({json.dumps(words)}), slot: {json.dumps(which)})"]
    out = choose
    if "Library" in zones:
        # Nobody chooses what they can't do. [CR 608.2d]
        others = [w for w in words if "library" not in w]
        rest = [f"ChooseWord(from: Named({json.dumps(others)}), slot: {json.dumps(which)})"]
        out = [f"If(cond: CanSearchLibrary, then: {listing(choose)}, or_else: {listing(rest)})"]
    for word, these in zip(words, some, strict=True):
        bits = [] if these == ("Library",) else [f"zones: {listing(these)}"]
        bits += [f"what: {listing(f)}"] if f else []
        bits += [f"max: {most}"] if most != "N(1)" else []
        bits += ["up_to: true"] if "Graveyard" in these and may_find_fewer(m[5]) else []
        bits += [f"together: {listing(whole)}"] if whole else []
        does = [f"Search({', '.join([*bits, f'slot: {json.dumps(slot)}'])})"]
        if "Library" in these:
            does.insert(0, DID_SEARCH)
        out.append(
            f"If(cond: Chose({json.dumps(which)}, {json.dumps(word)}), then: {listing(does)})"
        )
    cards = Cards(f"Slot({json.dumps(slot)})", many, "", of, "found")
    remember(t, pile=cards, taken=(), one=cards, chosen=False, searched=True)
    t.subject = who
    return out


@more("condition", r"you search(?:ed)? your library this way")
def did_search(t: Text, m: re.Match[str]) -> str:
    if not seen(t).searched:
        raise Refused(m[0])
    return f"Compare({SEARCHED}, Ge, N(1))"


@rule(rf"(?:{WHO} )?(?:reveals?) (?:it|them|that card|those cards|the card|the cards)")
def reveal_found(t: Text, m: re.Match[str]) -> list[str]:
    s = seen(t)
    if not s.one or s.one.how != "found" or not s.fresh:
        raise Refused(m[0])
    remember(t, one=s.one)
    return [f"Reveal(what: {s.one.ref})"]
