"""Numbers that are each player's own: "each opponent loses life equal to the number of cards in
their hand"."""

from __future__ import annotations

import re

from ..parse import Refused, Text, last_rule, rule
from .each_player_does import GROUP, GROUPS, one_by_one


@last_rule(
    rf"((?i:{GROUP})) ((?:loses|gains|draws|creates|mills) [^.\"]*\b(?:they|their|that player)\b[^.\"]*)"
)
def own_numbers(t: Text, m: re.Match[str]) -> list[str]:
    return [one_by_one(t, GROUPS[m[1].lower()], m[2])]


@last_rule(r"([^.\"]*\b)the (creature|token|permanent|artifact)((?: at the beginning of [^.\"]+)?)")
def that_very(t: Text, m: re.Match[str]) -> list[str]:
    """ "Sacrifice the creature at the beginning of the next end step": the one before."""
    if re.search(r"\b(?:target|that|an?|each|all|other|if)\b", m[1]):
        raise Refused(m[0])
    return t.effects(f"{m[1]}that {m[2]}{m[3]}.")


@rule(r"creatures you control can't attack thou this turn")
def not_me(t: Text, m: re.Match[str]) -> list[str]:
    """ "Creatures they control can't attack you", as it is once what they do is said of "you"."""
    creatures = "[Type(Creature), ControlledBy(You)]"
    return [f"Rules(rules: [Cant(what: Attack(what: {creatures}, whom: Some(Me)))])"]
