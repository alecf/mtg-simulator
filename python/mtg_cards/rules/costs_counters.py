"""Counters that are removed as a cost: several of any kind, or from among several permanents, or as
many as somebody likes. And beholding something that is then exiled."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Parser, Refused, Text, count, line_rule, listing, more
from .costs import HERE, Costs

SOME = r"any number of|one or more"


def from_what(t: Text, p: str) -> list[str]:
    """ "~", "a creature you control", "among creatures you control"."""
    if p == "~":
        return []
    p = re.sub(r"^(?:among|an?) ", "", p)
    if not re.search(r" you control$", p):
        raise Refused(f"from {p!r}")
    return [f"from: {listing(t.filters(p))}"]


@more("cost", rf"Remove ({NUM}) (?:({COUNTERS}) )?counters? from (~|among .+|an? .+ you control)")
def remove_several(t: Text, m: re.Match[str]) -> Costs:
    """Those of no kind that is named can be different ones."""
    n = count(m[1]).removeprefix(", ")
    if "X" in n:
        t.has_x = True
    kinds = [f'kinds: ["{m[2]}"]'] if m[2] else []
    parts = [*kinds, *([n] if n else []), *from_what(t, m[3])]
    if n and (not m[2] or m[3] != "~"):
        if m[2] and not m[3].startswith("among"):
            raise Refused(m[0])  # All from one of them, which is said elsewhere.
        if not m[2] and not (m[3] == "~" or m[3].startswith("among")):
            raise Refused(m[0])  # Of different kinds, but all from the same one.
        parts.append("among: true")
    return [f"RemoveCounters({', '.join(parts)})"], HERE


@more("cost", rf"Remove ({SOME}) (?:({COUNTERS}) )?counters from (~|among .+ you control)")
def remove_some(t: Text, m: re.Match[str]) -> Costs:
    """How many it will be is chosen like any X. [CR 107.1c, 601.2b]"""
    if t.removed or t.has_x or not m[2]:
        raise Refused(m[0])
    t.removed = m[2]
    among = ["among: true"] if m[3] != "~" else []
    parts = [f'kinds: ["{m[2]}"]', "count: X", *from_what(t, m[3]), *among]
    least = ["XIs(Ge, N(1))"] if m[1].startswith("one") else []
    return [f"RemoveCounters({', '.join(parts)})", *least], HERE


@line_rule(
    r"You may cast this card from your graveyard using its (bestow|blitz|dash|mutate) ability\."
)
def again_with(p: Parser, m: re.Match[str]) -> list[str]:
    """Not with warp: the engine lets that be used only from the hand."""
    return [f"MayCastFrom(zones: [Graveyard], word: {m[1].title()})"]


@line_rule(r"Spend only (white|blue|black|red|green) mana on X\.")
def one_color_on_x(p: Parser, m: re.Match[str]) -> list[str]:
    if not p.card_x:
        raise Refused(m[0])
    return [f"XOnly({m[1].title()})"]
