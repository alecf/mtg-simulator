"""Other targets for a spell or ability. [CR 115.7]"""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, rule
from .combat_counter import on_stack

CHANGES = (
    r"(?P<may>you may )?(?:change (?P<all>the targets?|the target or targets)|change (?P<one>a target)|"
    r"choose (?P<new>new targets)) (?:of|for) (?P<what>(?:up to one )?target [^.]*?(?:spell|ability)\b[^.]*?|"
    r"that spell|that ability|that spell or ability)"
    r"(?P<this> to (?:~|this creature))?"
    r"(?:\. The new target must be (?P<must>a player|a creature))?"
)


@rule(CHANGES)
def change_targets(t: Text, m: re.Match[str]) -> list[str]:
    p = m["what"]
    if p.startswith("that "):
        here = [i for i, x in enumerate(t.targets) if "In(Stack)" in x]
        if len(here) != 1 or "max" in t.targets[here[0]]:
            raise Refused(f"which one is {p!r}")
        what = f"Target({here[0]})"
    else:
        few = p.startswith("up to one ")
        those = on_stack(t, p.removeprefix("up to one ").removeprefix("target "))
        t.targets.append(f"(what: {listing(those)}{', min: N(0)' if few else ''})")
        t.players.append(False)
        what = f"Target({len(t.targets) - 1})"
    if m["this"] and (m["new"] or m["must"]):
        raise Refused(m[0])
    to = "This" if m["this"] else ""
    if m["must"]:
        to = "Players" if m["must"] == "a player" else "All([Type(Creature)])"
    how = "All" if m["all"] else "One" if m["one"] else "New"
    out = f"ChangeTargets(what: {what}, how: {how}{f', to: Some({to})' if to else ''})"
    # Whoever chooses new targets may leave all as they are. [CR 115.7d]
    return [f"May(then: [{out}])" if m["may"] and not m["new"] else out]
