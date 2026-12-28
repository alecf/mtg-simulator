"""One thing instead of another, from Oracle text. What is expected here was written from the text and
the rules."""

import pytest
from test_rules_choices import Chooser, Mode, meaning, new, refused

from mtg_sim import types as T

BEAR, GIANT, ELF = "Runeclaw Bear", "Hill Giant", "Llanowar Elves"
THEM = T.Player(1)
SEVEN = ["Shock"] * 7


def test_the_damage_alone_changes() -> None:
    """The target is that of the usual effect."""
    name = new(
        "Test Bolt",
        "Test Bolt deals 2 damage to any target.\nThreshold — Test Bolt deals 5 damage instead if "
        "there are seven or more cards in your graveyard.",
        "Instant",
    )
    for graveyard, life in ((SEVEN[1:], 18), (SEVEN, 15)):
        t = Chooser([], [name], graveyard=graveyard)
        t.cast(name, THEM)
        assert t.life() == (20, life)


def test_instead_at_the_start() -> None:
    name = new(
        "Test Rally",
        "Create a 1/1 white Soldier creature token. If you control three or more creatures, instead "
        "create three of those tokens.",
        "Sorcery",
    )
    t = Chooser([BEAR, ELF], [name])
    t.cast(name)
    assert t.names() == [ELF, BEAR, "Soldier Token"]
    t = Chooser([BEAR, BEAR, ELF], [name])
    t.cast(name)
    assert t.names().count("Soldier Token") == 3


def test_what_comes_after_is_done_with_either() -> None:
    name = new(
        "Test Search",
        "Search your library for a basic land card. If you control a Dragon, instead search your "
        "library for a card. Reveal that card, put it into your hand, then shuffle.",
        "Sorcery",
    )
    for mine in ([], ["Shivan Dragon"]):
        t = Chooser(mine, [name])
        t.cast(name, "Forest")
        assert [c.name for c in t.cards("hand")] == ["Forest"]


def test_the_rest_of_the_cards() -> None:
    name = new(
        "Test Insight",
        "Look at the top three cards of your library. Put one of those cards into your hand and the "
        "rest on the bottom of your library in any order. If this spell was cast from anywhere other "
        "than your hand, put each of those cards into your hand instead.",
        "Sorcery",
    )
    t = Chooser([], [name])
    t.cast(name)
    assert len(t.cards("hand")) == 1 and t.drawn() == 1


def test_main_phase() -> None:
    """[CR 505.1a]"""
    name = new(
        "Test Rush",
        "Target creature gets +1/+1 until end of turn. If you cast this spell during your main phase, "
        "that creature gets +4/+4 until end of turn instead.",
        "Instant",
    )
    for step, size in (("PrecombatMain", 6), ("Upkeep", 3)):
        t = Chooser([BEAR], [name], step=step)
        t.cast(name, BEAR)
        assert t.size(BEAR) == (size, size)


def test_an_optional_cost_by_name() -> None:
    name = new(
        "Test Strike",
        "As an additional cost to cast this spell, you may sacrifice a creature.\nTest Strike deals 2 "
        "damage to any target. If this spell's additional cost was paid, Test Strike deals 5 damage "
        "instead.",
        "Instant",
    )
    t = Chooser([ELF], [name, name])
    t.cast(name, THEM)
    assert t.life() == (20, 18) and t.names() == [ELF]
    t.cast(name, THEM, kicked=True)
    assert t.life() == (20, 13) and t.names() == []


def test_beheld() -> None:
    name = new(
        "Test Roar",
        "As an additional cost to cast this spell, you may behold a Dragon.\nDraw a card. If a Dragon "
        "was beheld, you gain 3 life.",
        "Sorcery",
    )
    t = Chooser(["Shivan Dragon"], [name, name])
    t.cast(name)
    assert t.life() == (20, 20) and t.drawn() == 1
    t.cast(name, kicked=True)
    assert t.life() == (23, 20) and t.drawn() == 2


def test_pawprints() -> None:
    """Modes that cost two and three are five together."""
    name = new(
        "Test Season",
        "Choose up to five {P} worth of modes. You may choose the same mode more than once.\n"
        "{P} — You gain 1 life.\n{P}{P} — Draw a card.\n{P}{P}{P} — Each opponent loses 3 life.",
        "Sorcery",
    )
    t = Chooser([], [name, name, name])
    t.cast(name, Mode(1), Mode(2))
    assert t.life() == (20, 17) and t.drawn() == 1
    t.cast(name, Mode(0), Mode(0), Mode(0), Mode(0), Mode(0))
    assert t.life() == (25, 17) and t.drawn() == 1
    t.cast(name)
    assert t.life() == (25, 17) and t.drawn() == 1


def test_both_branches_find_the_same() -> None:
    """What is said of "it" later is about the card that was found, whichever way it was."""
    ron = meaning(
        "Reveal the top card of your library. If you control a Dragon, instead reveal the top two "
        "cards of your library. Put all creature cards revealed this way into your hand and the rest "
        "into your graveyard.",
        "Sorcery",
    )
    assert ron.count("to: Graveyard") == 2


@pytest.mark.parametrize(
    "text",
    [
        "Test Card deals 4 damage divided as you choose among any number of target creatures. If you "
        "control a Dragon, it deals 7 damage divided as you choose among them instead. If you do, scry 1.",
        "Draw a card. If the weather is good, draw two cards instead.",
        "Draw a card. If you control a Dragon, put it on the battlefield instead.",
        "Destroy target creature. If you control a Dragon, tap two of those creatures instead.",
    ],
)
def test_what_is_not_understood(text: str) -> None:
    refused(text, "Sorcery")
