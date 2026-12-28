"""What planeswalkers do until your next turn, and loyalty abilities of others."""

from __future__ import annotations

import re

from ..parse import COUNTERS, Parser, Refused, Text, line_rule, listing, more

# ---- Loyalty abilities ----


def those(t: Text, what: str) -> str:
    """Which permanents an ability is about, as filters. Everything there is can't be meant."""
    if what == "~":
        return "[This]"
    if (of := listing(t.filters(what))) == "[]":
        raise Refused(what)
    return of


@line_rule(r"Each other planeswalker you control has the loyalty abilities of ~\.")
def others_have_loyalty(p: Parser, m: re.Match[str]) -> list[str]:
    others = "Type(Planeswalker), ControlledBy(You), Other"
    return [f"Static(what: [{others}], does: [GainLoyalty(This)])"]


@more("event", rf"(one or more|an?) ({COUNTERS}) counters? (?:is|are) removed from (.+)")
def counters_removed(t: Text, m: re.Match[str]) -> str:
    each = "" if m[1] == "one or more" else ", each: true"
    if not each:
        t.much = "TriggeringAmount"
    return f'CountersRemoved(kind: "{m[2]}", what: {those(t, m[3])}{each})'
