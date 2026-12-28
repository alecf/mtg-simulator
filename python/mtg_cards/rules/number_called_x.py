"""A number that a sentence calls X, for the sentences after it too."""

from __future__ import annotations

import re

from ..parse import Refused, Text, more, rule

AN_X = r'(?<![\w"{])X(?![\w"}])'


@rule(r"([^.\"]*\bX\b[^.\"]*), where X is ([^.\"]+)\. ([^\"]*\bX\b[^\"]*)")
def one_x_for_all(t: Text, m: re.Match[str]) -> list[str]:
    """What X was at first holds until the end. [CR 608.2i]"""
    if t.has_x or "where X" in m[3] or "{X}" in m[0]:
        raise Refused(m[0])
    value, before = t.value(m[2]), len(t.targets)
    t.has_x = True
    found = t.effects(f"{m[1]}. {m[3]}.")
    t.has_x = t.used_x = False
    if (
        any(re.search(AN_X, x) for x in t.targets[before:])
        or before != len(t.targets)
        and "Target(" in value
    ):
        raise Refused("how many targets")
    # What waits or lasts would look for the number when it is gone.
    if any(
        re.search(r"Reflexive\(|Delayed\(|Rules\(|Lasting\(", s) and re.search(AN_X, s)
        for s in found
    ):
        raise Refused(m[0])
    slot = t.new_slot()
    return [
        f'Remember(slot: "{slot}", value: {value})',
        *(re.sub(AN_X, f'Stored("{slot}")', s) for s in found),
    ]


@more("value", r"the amount of (?:combat )?damage dealt")
def damage_dealt(t: Text, m: re.Match[str]) -> str:
    if not t.when.startswith("Damage("):
        raise Refused(m[0])
    return "TriggeringAmount"
