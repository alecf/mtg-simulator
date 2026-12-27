"""What is compared with something that isn't named: "a creature card with lesser mana value"."""

from __future__ import annotations

import re

from ..parse import Refused, Text, more

STATS = {"mana value": "ManaValue", "power": "Power", "toughness": "Toughness"}


def compared_with(t: Text) -> str:
    """The only object that has been mentioned: the target, or else what the ability is about."""
    objects = [i for i, player in enumerate(t.players) if not player]
    if t.unclear or t.players and not objects or len(objects) > 1:
        raise Refused("than which")
    if objects:
        if t.it is not None or "ax: " in t.targets[objects[0]] or "In(Stack)" in str(t.targets):
            raise Refused("than which")
        return f"Target({objects[0]})"
    if t.it is None or t.it == "Triggering" and not t.when:
        raise Refused("than what")  # While an event is matched, it isn't known what it is about.
    return t.it


@more(
    "filters",
    r"(.+?) with (?:(equal or )?(lesser|greater)|(the same)) (mana value|power|toughness)( .+)?",
)
def than_that(t: Text, m: re.Match[str], zone: str | None = None) -> list[str]:
    if re.match(r" (?:as|than|among|and|or)\b", m[6] or ""):
        raise Refused(m[0])
    cmp = "Eq" if m[4] else {"lesser": "L", "greater": "G"}[m[3]] + ("e" if m[2] else "t")
    stat = STATS[m[5]]
    return [*t.filters(m[1] + (m[6] or ""), zone), f"{stat}({cmp}, {stat}({compared_with(t)}))"]
