"""Creatures that are chosen by their total power, and what goes around the table."""

import re

from ..parse import Text, rule

CHOSEN = 'Slot("chosen")'


@rule(
    r"each player chooses any number of creatures they control with total power (\d+) or less, then "
    r"sacrifices all other creatures they control"
)
def keeps_the_light(t: Text, m: re.Match[str]) -> list[str]:
    choose = (
        'Choose(who: Slot("p"), from: [Type(Creature), ControlledBy(Slot("p"))], min: N(0), max: N(1000), '
        f'together: [Total(Power, Le, N({m[1]}))], slot: "one")'
    )
    return [
        f'ForEach(what: Players, slot: "p", do: [{choose}, '
        f'Note(what: Each([{CHOSEN}, Slot("one")]), slot: "chosen")])',
        f"Sacrifice(who: Players, what: [Type(Creature), Not(Among({CHOSEN}))], count: N(1000))",
    ]


@rule(r"tap ~ and (all [^,]+), then an opponent gains control of them")
def all_given_away(t: Text, m: re.Match[str]) -> list[str]:
    """You choose which opponent: that isn't a target."""
    them = f"Each([This, {t.thing(m[1])}])"
    return [
        f"Tap({them})",
        'Choose(from: [Opponent], slot: "player")',
        f'Lasting(what: {them}, does: [Control(Slot("player"))], until: Forever)',
    ]


@rule(r"the player to your (left|right) gains control of ~")
def goes_around(t: Text, m: re.Match[str]) -> list[str]:
    return [f"Lasting(what: This, does: [Control({m[1].title()}Of(You))], until: Forever)"]
