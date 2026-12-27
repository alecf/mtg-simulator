""" "The difference", and what is done so many times.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import Table
from test_rules_named_again import new

from mtg_cards import Refused


@pytest.mark.parametrize(("hand", "drawn"), [(0, 3), (2, 1), (3, 0), (4, 0)])
def test_up_to_three(hand: int, drawn: int) -> None:
    name = new(
        "Test Refill",
        "{0}: If you have fewer than three cards in hand, draw cards equal to the difference.",
        "Artifact",
    )
    t = Table([name], ["Forest"] * hand)
    t.activate(name)
    assert t.drawn() == drawn


@pytest.mark.parametrize(("hand", "drawn"), [(0, 2), (1, 1), (2, 0), (3, 0)])
def test_fewer_discarded(hand: int, drawn: int) -> None:
    """Skull Raid."""
    name = new(
        "Test Raid",
        "Target opponent discards two cards. If fewer than two cards were discarded this way, you "
        "draw cards equal to the difference.",
    )
    t = Table([], [name], their_hand=["Forest"] * hand)
    t.cast(name)
    assert t.drawn() == drawn


def test_greater_power() -> None:
    """Drizzt Do'Urden."""
    name = new(
        "Test Dual",
        "Whenever a creature dies, if it had power greater than Test Dual's power, put a number of "
        "+1/+1 counters on Test Dual equal to the difference.",
        "Creature — Goblin",
    )
    t = Table([name, "Air Elemental", "Runeclaw Bear"], ["Terminate", "Terminate"])
    t.cast("Terminate", "Runeclaw Bear")
    assert t.size(name) == (2, 2)
    t.cast("Terminate", "Air Elemental")
    assert t.size(name) == (4, 4)


def test_until_end_of_turn_in_a_row() -> None:
    """Eldrazi Obligator."""
    name = new(
        "Test Obligation",
        "Gain control of target creature until end of turn, untap that creature, and it gains haste "
        "until end of turn.",
    )
    t = Table([], [name], ["Hill Giant"])
    t.cast(name)
    t.attack("Hill Giant")
    assert t.life() == (20, 17)
    t.to("Upkeep")
    assert t.names(player=1) == ["Hill Giant"]


@pytest.mark.parametrize("rings", [0, 1, 3])
def test_so_many_times(rings: int) -> None:
    name = new(
        "Test Search",
        "Investigate a number of times equal to the number of artifacts you control.",
    )
    t = Table(["Sol Ring"] * rings, [name])
    t.cast(name)
    assert t.names().count("Clue Token") == rings


@pytest.mark.parametrize(
    "text",
    [
        # Between what?
        "Draw cards equal to the difference.",
        "If you control a creature, draw cards equal to the difference.",
        "If you have exactly three cards in hand, draw cards equal to the difference.",
        "If you control an artifact or have fewer than three cards in hand, draw cards equal to the "
        "difference.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        new(f"Test {text}", text)
