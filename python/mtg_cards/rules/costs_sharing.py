"""Things that have something in common: "target creature and each other creature that shares a color
with it"."""

import re

from ..parse import Refused, Text, listing, more

SHARES = {"color": "SharesColor", "creature type": "SharesCreatureType"}


@more(
    "thing",
    r"(target [^,]+?|enchanted creature|equipped creature|that creature) and (?:each |all )?other ([a-z]+)"
    r"( you control)? that shares? a (color|creature type) with it",
)
def and_those_like_it(t: Text, m: re.Match[str]) -> str:
    """All of them at once, and nothing if the one that the others are like isn't legal any more.
    [CR 608.2b]"""
    one = t.thing(m[1])
    if t.unclear or t.group:
        raise Refused(m[0])
    kind = t.filters(m[2] + (m[3] or ""))
    # What isn't legal any more has nothing in common with anything. [CR 608.2b]
    others = listing([*kind, f"Not(Among({one}))", f"{SHARES[m[4]]}({one})"])
    t.unclear = True  # Whatever "it" is after this.
    return f"Each([{one}, All({others})])"


@more(
    "condition",
    r"(it|that card|that creature) shares a (color|creature type) with (~|that creature|that spell)",
)
def is_like(t: Text, m: re.Match[str]) -> str:
    one, other = t.thing(m[1]), t.thing(m[3])
    if one == other:
        raise Refused(m[0])
    return f"Is({one}, [{SHARES[m[2]]}({other})])"
