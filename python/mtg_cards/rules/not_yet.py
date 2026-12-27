"""What the rules can say already and the engine can't yet: such a card is refused until it can."""

from __future__ import annotations

import re

from ..parse import OF_FACE, Parser, Refused

NOT_YET = re.compile(
    r"\b(?:OnTop|OnBottom|Max|Min)\(|\b(?:count|amount|value|power|max): If\(|"
    r"\bTopUntil\([^\n]{0,200}?\], count: |ControlledBy\(You\), Not\(WasCast\("
)


def readable(parser: Parser, abilities: list[str]) -> list[str]:
    if m := NOT_YET.search(str(abilities)):
        raise Refused(f"the engine has no words for it yet: {m[0]!r}")
    return abilities


OF_FACE.append(readable)
