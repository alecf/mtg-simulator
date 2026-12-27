"""What is paid while something resolves, where the text says how much, or how often.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_keywords_given import card
from test_library import Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(["Bear", "Goblin"])


def new(name: str, text: str, types: str = "Creature — Bear", **more: str) -> str:
    if name not in mtg_sim.card_names():
        if "Creature" in types:
            more = {"power": "2", "toughness": "2"} | more
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


class Asked(Table):
    """Says how much, and keeps what could have been said."""

    number = 0
    asked: tuple[int, int] | None = None

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        assert d
        if isinstance(d.kind, T.AskNumber):
            self.asked = d.kind.min, d.kind.max
            self.game.submit(T.Number(self.number))
        else:
            super().answer(picks, yes, kicked)


def test_as_much_life() -> None:
    name = new(
        "Test Reader",
        "When this creature enters, you may pay X life, where X is the number of cards in your "
        "hand. If you do, draw X cards.",
    )
    for wants, drawn in (True, 2), (False, 0):
        t = Table([], [name, "Runeclaw Bear", "Giant Growth"])
        t.cast(name, yes=wants)
        assert (t.life(), t.drawn()) == ((20 - drawn, 20), drawn)


def test_at_most_what_was_gained() -> None:
    gain = new("Test Gain", "You gain 3 life.", "Sorcery")
    name = new(
        "Test Well",
        "Whenever you gain life, you may pay {X}, where X is less than or equal to the amount of "
        "life you gained. If you do, draw X cards.",
        "Artifact",
    )
    for number in (0, 2, 3):
        t = Asked([name], [gain])
        t.number = number
        t.cast(gain)
        assert t.asked == (0, 3) and t.drawn() == number
    t = Asked([name], [gain])
    t.cast(gain, yes=False)
    assert t.drawn() == 0


def test_as_often_as_you_like() -> None:
    name = new(
        "Test Adversary",
        "When this creature enters, you may pay {1}{G} any number of times. When you pay this cost "
        "one or more times, put that many +1/+1 counters on this creature.",
    )
    for number in (0, 1, 3):
        t = Asked([], [name])
        t.number = number
        t.cast(name)
        assert t.size(name) == (2 + number, 2 + number)


def test_both_until_end_of_turn() -> None:
    name = new(
        "Test Rally",
        "Target creature gets +2/+1 and creatures you control gain haste until end of turn.",
        "Sorcery",
    )
    t = Table(["Runeclaw Bear", "Centaur Courser"], [name])
    t.cast(name, "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (4, 3) and t.size("Centaur Courser") == (3, 3)
    assert t.keywords("Runeclaw Bear") == t.keywords("Centaur Courser") == {"Haste"}
    t.to("Upkeep")
    assert t.size("Runeclaw Bear") == (2, 2)
    assert t.keywords("Runeclaw Bear") == t.keywords("Centaur Courser") == set()


def test_when_you_do_it_is_still_known() -> None:
    """ "It" is what the event was about, if that is still where it was."""
    name = new(
        "Test Mentor",
        "Whenever a creature you control enters, you may pay {1}. When you do, put a +1/+1 counter "
        "on that creature.",
        "Enchantment",
    )
    for wants, size in (True, 3), (False, 2):
        t = Table([name], ["Runeclaw Bear"])
        t.cast("Runeclaw Bear", yes=wants)
        assert t.size("Runeclaw Bear") == (size, size)


@pytest.mark.parametrize(
    "text",
    [
        # What X is for isn't said.
        "When this creature enters, you may pay X life, where X is the number of cards in your "
        "hand. If you do, draw a card.",
        "When this creature enters, you may pay {1}{G} any number of times. When you pay this cost "
        "one or more times, draw a card.",
        # Asked for later, when it could be something else.
        "When this creature enters, you may pay X life, where X is the number of cards in your "
        "hand. If you do, draw X cards at the beginning of the next end step.",
        # Two different limits.
        "When this creature enters, you may pay {X}, where X is less than or equal to its power. If "
        "you do, draw X cards. X can't be greater than 3.",
        # Not where it was any more.
        "Whenever a creature you control dies, you may pay {1}. When you do, put a +1/+1 counter on "
        "that creature.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Creature — Bear", power="2", toughness="2"))
