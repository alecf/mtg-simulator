"""What is paid with an X that is said, costs that name several things, and what has the name of a
spell (`mtg_cards.rules.costs_pay_x`, `costs_any_mana`), from Oracle text and in play."""

import pytest
from test_library import OPPONENT
from test_rules_costs import Poor, meaning, new

from mtg_cards import Refused
from mtg_playtest import script
from mtg_sim import types as T


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- X is said ----


def test_life_for_as_many_cards() -> None:
    """[CR 107.3i] Every X in it is the same number."""
    text = (
        "{T}: You may pay X life, where X is the number of Swamps you control. If you do, draw X "
        "cards."
    )
    name = new("Test Mask", text, "Artifact")
    for yes, life, drawn in ((True, 18, 2), (False, 20, 0)):
        t = Poor([name, "Swamp", "Swamp"])
        t.activate(name, yes=yes)
        assert t.life() == (life, 20) and t.drawn() == drawn


def test_what_x_can_be_at_most() -> None:
    text = (
        "At the beginning of your end step, you may pay {X}. If you do, draw X cards. X can't be "
        "greater than the amount of life you gained this turn."
    )
    assert "max_x: HowMuch(when: GainsLife(who: You))" in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        # X isn't used, or nobody gained life.
        "{T}: You may pay X life, where X is the number of Swamps you control. If you do, scry 1.",
        "When this creature enters, you may pay {X}, where X is less than or equal to the amount "
        "of life you gained. If you do, draw X cards.",
        "When this creature enters, draw a card for each card with the same name as that spell in "
        "your graveyard.",
        "{1}, Remove a time counter from a permanent you control or suspended card you own: Scry 1.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


# ---- Several things ----


def test_another_or_a_treasure() -> None:
    """ "Another" is only about the first of the two."""
    text = "Sacrifice another creature or a Treasure: You gain 1 life."
    name = new("Test Merchant", text)
    trove = new("Test Trove", "{T}: Add {C}.", "Artifact — Treasure")
    t = Poor([name])
    assert not t.options(T.Activate, name)
    for other in ("Hill Giant", trove):
        t = Poor([name, other])
        t.activate(name)
        assert t.names() == [name] and t.life() == (21, 20)


def test_a_counter_from_another() -> None:
    text = (
        "Remove a counter from another creature you control: You gain 1 life.\n"
        "{T}: Put a +1/+1 counter on target creature."
    )
    name = new("Test Hexavus", text)
    t = Poor([name, "Hill Giant"])
    t.activate(name, name, nth=0)
    assert t.size(name) == (3, 3) and not t.options(T.Activate, name)
    t = Poor([name, "Hill Giant"])
    t.activate(name, "Hill Giant", nth=0)
    assert t.size("Hill Giant") == (4, 4)
    t.activate(name)
    assert t.size("Hill Giant") == (3, 3) and t.life() == (21, 20)


def test_one_of_two_kinds_of_cards() -> None:
    text = "Discard a land card or Goblin card: You gain 1 life."
    name = new("Test Sanctum", text, "Artifact")
    for card, can in (("Forest", True), ("Raging Goblin", True), ("Hill Giant", False)):
        assert bool(Poor([name], [card]).options(T.Activate, name)) is can


# ---- The same name ----


def test_cards_with_the_name_of_a_spell() -> None:
    """[CR 201.2a]"""
    text = (
        "Whenever a player casts a spell, that player gains X life, where X is the number of cards "
        "in all graveyards with the same name as that spell."
    )
    name = new("Test Shrine", text, "Enchantment")
    for there, life in ((["Lightning Bolt", "Shock"], 21), (["Shock"], 20)):
        t = Poor([name, "Mountain"], ["Lightning Bolt"], graveyard=there)
        t.cast("Lightning Bolt", OPPONENT)
        assert t.life() == (life, 17)


# ---- Mana of any type for what is exiled ----


def test_any_mana_for_those_cards() -> None:
    """[CR 609.4b]"""
    text = (
        "Exile the top card of your library. Until end of turn, you may play that card. If you "
        "cast a spell this way, mana of any type can be spent to cast it."
    )
    found = meaning(text, "Sorcery")
    assert "MayPlay(what: Slot(" in found
    assert "AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now(Slot(" in found


def test_any_mana_once_the_card_is_a_spell() -> None:
    """[CR 400.7] A spell is another object than the card was, which is still what is paid for."""
    mana = " If you cast a spell this way, mana of any type can be spent to cast it."
    text = "Exile the top card of your library. Until end of turn, you may play that card."
    for number, (ending, castable) in enumerate(((mana, True), ("", False))):
        name = new(f"Test Vision {number}", text + ending, "Sorcery")
        board = f"""
          me hand: {name}
          me lands: 6 Forest
          me library: Hill Giant
          cast {name}
        """
        if castable:
            play(board + "cast Hill Giant\n = me board Hill Giant")
        else:
            with pytest.raises(AssertionError):
                play(board + "cast Hill Giant")


def test_any_amount_of_life() -> None:
    """[CR 118.12] Paying nothing isn't paying."""
    text = "{T}: You may pay any amount of life. If you do, draw that many cards."
    name = new("Test Necromancy", text, "Artifact")
    t = Poor([name])
    t.activate(name, yes=False)
    assert t.life() == (20, 20) and t.drawn() == 0
    t = Poor([name])
    t.activate(name, yes=True)
    you, _ = t.life()
    assert you < 20 and t.drawn() == 20 - you
