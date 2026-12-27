"""What the rules can say already and the engine can't yet: such a card is refused until it can."""

from __future__ import annotations

from ..parse import NOT_YET, OF_FACE, Parser, Refused


def readable(parser: Parser, abilities: list[str]) -> list[str]:
    if m := NOT_YET.search(str(abilities)):
        raise Refused(f"the engine has no words for it yet: {m[0]!r}")
    return abilities


OF_FACE.append(readable)
