"""What is done instead of something said before, where only a part of that is another: a number,
or how much."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import Refused, Text, listing
from .library import first_rule

#: "Two creature cards", "up to three basic Forest cards".
MORE = re.compile(r"((?:up to )?(?:two|three|four)) ((?:[\w/-]+ )*?)(card|spell|creature)s\b")


@first_rule(r"((?s:.+))\. If ([^.,]+), ([^.\"]+) instead of (one|two|three)")
def more_of_them(t: Text, m: re.Match[str]) -> list[str]:
    """ "Search your library for a basic land card, ... If this spell was kicked, search your library
    for two basic land cards instead of one": all that is said before with that number."""
    n = MORE.search(m[3])
    if not n:
        raise Refused(m[0])
    if m[4] == "one":
        usual = rf"\ban? {re.escape(n[2] + n[3])}\b(?!s)"
    else:
        usual = rf"\b(?:up to )?{m[4]} {re.escape(n[2] + n[3])}s\b"
    found = [*re.finditer(usual, m[1])]
    if len(found) != 1:
        raise Refused(f"which of them are more: {m[0]!r}")
    at = found[0]
    if not re.fullmatch(MORE_SAID.format(re.escape(n[0])), m[3], re.I):
        raise Refused(m[3])
    after = m[1][at.end() :]
    if m[4] == "one":
        # Until the end of the sentence "it" is what was found.
        this, dot, rest = after.partition(". ")
        this = re.sub(r"\b(reveal|put|exile) (?:it|that card)\b", r"\1 them", this)
        this = this.replace("without paying its mana cost", "without paying their mana costs")
        after = this + dot + rest
    # They may still have only one: that they may have two instead is up to them, too.
    few = "up to " if re.match(r"(?i)you may ", m[3]) and not n[0].startswith("up to ") else ""
    text = m[1][: at.start()] + few + n[0] + after
    if t.targets:
        raise Refused(m[0])
    other = deepcopy(t)
    does = t.effects(m[1] + ".")
    more = other.effects(text + ".")
    if t.targets != other.targets:
        raise Refused("other targets")
    cond = deepcopy(t).condition(m[2])
    t.slots, t.used_x = max(t.slots, other.slots), t.used_x or other.used_x
    return [f"If(cond: {cond}, then: {listing(more)}, or_else: {listing(does)})"]


#: How it is said once more, as far as it may differ: nothing in it is new but the number.
MORE_SAID = (
    r"(?:you may )?(?:search your library for|put|cast) {}"
    r"(?: from among (?:them|those cards|the revealed cards))?"
    r"(?: into your hand| onto the battlefield)?"
)
