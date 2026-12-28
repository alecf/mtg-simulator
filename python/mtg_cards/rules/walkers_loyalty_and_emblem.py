"""What single planeswalkers say in words of their own: loyalty counters in the results of a die, and
an emblem that one has from the start."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, listing, more, rule

TIMES = {"one": 1, "two": 2, "three": 3}


@rule(r"\[([+−])(\d+)\]")
def loyalty_as_an_effect(t: Text, m: re.Match[str]) -> list[str]:
    """As the result of a roll it isn't a cost."""
    if m[1] == "+":
        return [f'PutCounters(kind: "loyalty", count: N({m[2]}), on: This)']
    return [f'RemoveCounters(kind: "loyalty", count: N({m[2]}), from: This)']


@rule(rf"you may activate ~'s loyalty ability ({'|'.join(TIMES)}) more times? this turn")
def more_loyalty(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 606.3]"""
    return [f"Rules(rules: [LoyaltyMore(what: [This], n: {TIMES[m[1]]})])"]


@rule(
    r"~ deals damage equal to (the number of loyalty counters on )(?:him|her|it|~) to a creature or player"
)
def damage_to_one(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing is a target: it is chosen as this resolves."""
    slot = t.new_slot()
    return [
        f'Choose(from: [OneOf([Type(Creature), Player])], slot: "{slot}")',
        f'Damage(to: Slot("{slot}"), amount: Counters("loyalty", This))',
    ]


@more("static", r"As ~ enters, (you get an emblem with \".+\")\.?")
def emblem_from_the_start(p: Parser, m: re.Match[str]) -> list[str]:
    """What such an emblem says about this card by its name isn't about the emblem."""
    said = m[1]
    named = re.escape(p.name)
    if re.search(rf"(?<!exiled with ){named}", said):
        raise Refused(m[0])
    does = Text(p).effects(re.sub(named, "~", said))
    return [f"Replace(would: Enter(), does: [Also({listing(does)})])"]
