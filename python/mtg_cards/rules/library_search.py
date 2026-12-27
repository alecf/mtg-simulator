"""Searching libraries, and other zones along with them."""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, listing, rule
from .library import (
    ANY_NUMBER,
    POSS,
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
    r"library, hand, and graveyard|hand and library|graveyard and hand)"
)


def found_like(t: Text, p: str) -> list[tuple[str, list[str], bool]]:
    """What is searched for: how many at most, what each is like, and whether they are several.
    "A Forest card and a Plains card" are two parts of one search."""
    parts = re.split(r" and (?=an? .*\bcard)", p)
    if len(parts) > 1:
        if not all(re.match(r"an? .*\bcard\b", x) for x in parts):
            raise Refused(p)
        return [one for x in parts for one in found_like(t, x)]
    m = re.fullmatch(
        rf"(?:(up to )?({NUM})|(any number of)|(all)|(that many)|up to (that many)) (.*\bcards?\b.*)",
        p,
    )
    if not m:
        raise Refused(f"search for {p!r}")
    few = re.search(r" with (different names)$", m[7])
    f = kind_of(t, m[7].removesuffix(" with different names"))
    if m[3] or m[4]:
        if not f:
            raise Refused(p)
        return [(ANY_NUMBER, f, True)]
    word = m[2] or m[5] or m[6]
    n = t.amount(word)
    if few:
        # One after the other, each with another name than those found before.
        times = re.fullmatch(r"N\((\d)\)", n)
        if not times or int(times[1]) > 5:
            raise Refused(p)
        return [("N(1)", [*f, "OtherNameThan(#)"], False)] * int(times[1])
    if (m[1] or m[6]) and not f and n != "N(1)":
        # Without a quality as many as possible have to be found.
        raise Refused(p)
    return [(n, f, n != "N(1)")]


@rule(rf"(?:({WHO}) )?(may )?search(?:es)? ({POSS}) ({ZONES}) for (.+)")
def search(t: Text, m: re.Match[str]) -> list[str]:
    who = by_whom(t, m[1], m[0])
    of = whose(t, m[3], who)
    if of in ("Players", "Opponents") and of != who:
        raise Refused(m[0])
    zones = [z.title() for z in ("library", "graveyard", "hand") if z in m[4]]
    # "And reveal it" and "and exile them" are read by themselves.
    if re.search(r"\b(?:reveal|put|exile)s?\b", m[5]):
        raise Refused(m[0])
    parts = found_like(t, m[5])
    out: list[str] = []
    slots: list[str] = []
    searched = ""
    for i, (most, f, _) in enumerate(parts):
        slot = t.new_slot()
        before = f"Each({listing(f'Slot({chr(34)}{x}{chr(34)})' for x in slots)})" if slots else ""
        what = [x.replace("#", before) for x in f if before or "#" not in x]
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
        if i:
            bits.append("again: true")
        out.append(f"Search({', '.join([*bits, f'slot: {chr(34)}{slot}{chr(34)}'])})")
        slots.append(slot)
    many = len(parts) > 1 or parts[0][2] or who in ("Players", "Opponents")
    refs = [f'Slot("{x}")' for x in slots]
    ref = refs[0] if len(refs) == 1 else f"Each({listing(refs)})"
    zone = "Library" if zones == ["Library"] else ""
    cards = Cards(ref, many, zone, of, "found")
    remember(t, pile=cards, taken=(), one=cards, chosen=False)
    # "Then shuffles": only whoever did search.
    t.subject = f'Slot("{searched}")' if searched else who
    return out


@rule(rf"(?:{WHO} )?(?:reveals?) (?:it|them|that card|those cards|the card|the cards)")
def reveal_found(t: Text, m: re.Match[str]) -> list[str]:
    s = seen(t)
    if not s.one or s.one.how != "found" or not s.fresh:
        raise Refused(m[0])
    remember(t, one=s.one)
    return [f"Reveal(what: {s.one.ref})"]
