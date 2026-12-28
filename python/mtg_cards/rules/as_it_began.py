"""What is said of how things were as the turn began, whatever has happened since. [CR 608.2i]"""

import re

from ..parse import Parser, Text, line_rule, more

BEGAN = r"(?:at the beginning of this turn|as the turn began)"


@more("value", rf"the number of untapped lands (they|that player|you) controlled {BEGAN}")
def untapped_lands(t: Text, m: re.Match[str]) -> str:
    return f"AsTurnBegan(UntappedLands, {t.player(m[1])})"


@more("value", rf"(that player|its controller|your opponent)'s life total {BEGAN}")
def life_total(t: Text, m: re.Match[str]) -> str:
    return f"AsTurnBegan(Life, {t.player(m[1])})"


@more("condition", r"~ started the turn untapped")
def untapped(t: Text, m: re.Match[str]) -> str:
    return "Is(This, [BeganTurnUntapped])"


@line_rule(
    r"At the beginning of your upkeep, draw a card if you had no cards in hand at the beginning of this turn\. "
    r"If you had a card in hand, ~ deals 1 damage to you\."
)
def a_card_or_damage(p: Parser, m: re.Match[str]) -> list[str]:
    """One trigger, which asks about the hand only as it resolves."""
    empty = "Compare(AsTurnBegan(Hand, You), Eq, N(0))"
    return [
        "Triggered(when: Step(step: Upkeep, whose: You), body: (effects: [If("
        f"cond: {empty}, then: [Draw(who: You)], or_else: [Damage(to: You, amount: N(1))])]))"
    ]
