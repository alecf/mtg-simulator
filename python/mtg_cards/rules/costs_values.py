"""Numbers of different things: "the number of basic land types among lands you control"."""

import re

from ..parse import Refused, Text, listing, more

STATS = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}


@more("value", r"the number of basic land types among (.+)")
@more("each", r"basic land type among (.+)")
def land_types(t: Text, m: re.Match[str]) -> str:
    """[CR 305.6]"""
    return f"BasicLandTypes({those(t, m[1])})"


@more("value", r"the number of different (power|mana value)s? among (.+)")
@more("value", r"the number of different (toughness)(?:es)? among (.+)")
@more("each", r"different (power|toughness|mana value) among (.+)")
def different(t: Text, m: re.Match[str]) -> str:
    return f"Different({STATS[m[1]]}, {those(t, m[2])})"


def those(t: Text, p: str) -> str:
    if re.match(r"(?:the|those|them|cards (?:discarded|exiled|revealed))\b", p):
        raise Refused(f"among {p!r}")
    return f"All({listing(t.filters(p))})"


@more("value", r"the greatest (power|toughness|mana value) among your commanders")
def of_commanders(t: Text, m: re.Match[str]) -> str:
    return f"Highest({STATS[m[1]]}, Commanders)"
