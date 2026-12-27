"""What planeswalkers do until your next turn, and loyalty abilities of others."""

from __future__ import annotations

import re

from ..parse import (
    COUNTERS,
    Parser,
    Refused,
    Text,
    delayed,
    line_rule,
    listing,
    more,
    rule,
)

# ---- Until your next turn ----


@rule(r"until your next turn, whenever ([^.]+?), (.+)")
def whenever_until_then(t: Text, m: re.Match[str]) -> list[str]:
    return delayed(t, "Whenever", m[1], m[2].rstrip("."), "until: NextTurn(You)")


# ---- Loyalty abilities ----


def those(t: Text, what: str) -> str:
    """Which permanents an ability is about, as filters. Everything there is can't be meant."""
    if what == "~":
        return "[This]"
    if (of := listing(t.filters(what))) == "[]":
        raise Refused(what)
    return of


@line_rule(r"~ has all loyalty abilities of all other planeswalkers on the battlefield\.")
def has_loyalty_of_others(p: Parser, m: re.Match[str]) -> list[str]:
    return ["Static(what: [This], does: [GainLoyalty(All([Type(Planeswalker), Other]))])"]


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
