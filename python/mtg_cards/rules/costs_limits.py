"""Who can activate an ability, and when; and conditions about what a spell or ability targets."""

from __future__ import annotations

import re

from ..parse import TIMES, Parser, Refused, Text, line_rule, listing, more, number

#: More times at which something can be activated.
TIMES |= {
    "before combat": "Combat(before: Some(BeginCombat))",
    "before the combat damage step": "Combat(before: Some(CombatDamage))",
    "before the end of combat step": "Combat(before: Some(EndCombat))",
    "during an opponent's upkeep": "AllOf([TurnOf(Opponents), During(Upkeep)])",
    "during an opponent's turn, before attackers are declared": (
        "AllOf([TurnOf(Opponents), Combat(before: Some(DeclareAttackers))])"
    ),
}

#: What is said of whoever activates it, who is "you" while that is found out. [CR 602.2]
THEIRS = {
    "during their turn": "during your turn",
    "during their draw step": "during your draw step",
    "during their upkeep": "during your upkeep",
    "during any upkeep step": "during any upkeep step",
    "as a sorcery": "as a sorcery",
}


@line_rule(
    rf"([^\n]+?: [^\n]+[.\"]) Any player may activate this ability but only ({'|'.join(THEIRS)})\."
)
def anybody_but_only(p: Parser, m: re.Match[str]) -> list[str]:
    return p.activated(
        f"{m[1]} Activate only {THEIRS[m[2]]}. Any player may activate this ability."
    )


#: The controller of what has the ability is an opponent of whoever activates it.
AGAINST_YOU = "Exists([This, ControlledBy(Opponents)])"


@line_rule(
    r"([^\n]+?: [^\n]+[.\"]) Only your opponents may activate this ability( and only as a sorcery)?\."
)
def only_opponents(p: Parser, m: re.Match[str]) -> list[str]:
    if re.search(r"\b(?:[Yy]ou|[Yy]our|opponents?) ", m[1]):
        raise Refused("whose opponents")
    also = " Activate only as a sorcery." if m[2] else ""
    [found] = p.activated(f"{m[1]}{also} Any player may activate this ability.")
    if found.count("anybody: true, ") != 1 or "only_if: " in found:
        raise Refused(m[0])
    return [found.replace("anybody: true, ", f"anybody: true, only_if: {AGAINST_YOU}, ")]


# ---- What is targeted, and what shares a type ----


@more("filters", r"([^,]+?) whose controller ((?:has|controls) [^,]+)")
def whose_controller(t: Text, m: re.Match[str], zone: str | None) -> list[str]:
    from .triggers import who_is

    return [*t.filters(m[1], zone), f"ControlledBy(All([Player, {who_is(t, m[2])}]))"]


@more(
    "condition",
    r"you control (?:at least )?(\w+)(?: or more)? creatures that share a creature type",
)
def of_one_type(t: Text, m: re.Match[str]) -> str:
    """[CR 205.3m]"""
    mine = "All([Type(Creature), ControlledBy(You)])"
    return f"Compare(MostOfOneType({mine}), Ge, {number(m[1])})"


@line_rule(r"~'s equip ability costs \{(\d)\} less to activate if it targets an? (.+)\.")
def own_equip(p: Parser, m: re.Match[str]) -> list[str]:
    what = listing(Text(p).filters(m[2]))
    return [
        f"CostChange(of: Abilities(of: [This], word: Equip, targets: {what}), "
        f'by: Less(mana: "{{{m[1]}}}"))'
    ]
