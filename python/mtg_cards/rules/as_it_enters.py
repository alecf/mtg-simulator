"""What a permanent has as it is put onto the battlefield: "it has base power and toughness 4/4"."""

import re

from ..parse import Refused, Text
from .library import first_rule


@first_rule(
    r"([^.\"]+? (?:to|onto) the battlefield[^.\"]*)\. (?:It|That (?:creature|artifact|permanent)) "
    r"(has [^.\"]+)"
)
def put_there_having(t: Text, m: re.Match[str]) -> list[str]:
    """It has that as it enters, unlike what it gains. [CR 611.2e]"""
    if re.search(r"\b(?:as long as|until|if|gains?|becomes?|where)\b", m[2]):
        raise Refused(m[0])
    found = t.effects(f"{m[1]}.")
    at = [i for i, f in enumerate(found) if "to: Battlefield" in f]
    whole = found[at[0]] if len(at) == 1 else ""
    if whole.count("Move(") != 1 or whole.count("to: Battlefield") != 1 or "being:" in whole:
        raise Refused(m[0])
    said = Text(t.cards, it="This").effects(f"it {m[2]}.")
    does = re.fullmatch(r"Lasting\(what: This, does: (\[.+\]), until: Forever\)", said[0])
    if len(said) != 1 or not does or re.search(r"\bThis\b", does[1]):
        raise Refused(m[0])
    found[at[0]] = whole.replace("to: Battlefield", f"to: Battlefield, being: {does[1]}")
    return found
