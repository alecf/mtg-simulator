"""Wordings that a few cards of every layout have, from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_sheets import add, card, refused

THIRD = "Draw a card if you control two or more creatures. Otherwise, you gain 3 life."


def test_one_or_the_other() -> None:
    add(card("Fork Bear", THIRD, "Sorcery"), card("Small Bear", ""))
    for mine, drawn, life in ((["Small Bear"] * 2, 1, 20), (["Small Bear"], 0, 23)):
        t = Table(mine, hand=["Fork Bear"])
        t.cast("Fork Bear")
        assert (t.drawn(), t.life()[0]) == (drawn, life)


def test_how_often_it_resolved() -> None:
    add(
        card(
            "Path Bear",
            "Whenever a land you control enters, you gain 4 life if this is the first time this "
            "ability has resolved this turn. If it's the second time, draw a card.",
        )
    )
    t = Table(["Path Bear"], hand=["Forest", "Rampant Growth", "Rampant Growth"])
    t.land("Forest")
    assert (t.life()[0], t.drawn()) == (24, 0)
    t.cast("Rampant Growth", "Forest")  # The land, and a card.
    assert (t.life()[0], t.drawn()) == (24, 2)
    t.cast("Rampant Growth", "Forest")
    assert (t.life()[0], t.drawn()) == (24, 3)


def test_who_cannot_sacrifice() -> None:
    add(
        card(
            "Toll Bear",
            "Each player sacrifices a creature of their choice. Each player who can't loses 3 life.",
            "Sorcery",
        )
    )
    t = Table([], hand=["Toll Bear"], theirs=["Small Bear"])
    t.cast("Toll Bear")
    assert t.names("battlefield", 1) == []
    assert t.life() == (17, 20)


@pytest.mark.parametrize(("yes", "life"), [(True, 20), (False, 17)])
def test_who_does_not_want_to(yes: bool, life: int) -> None:
    text = "Each player may discard a card. Each player who doesn't loses 3 life."
    add(card("Choosing Bear", text, "Sorcery"))
    t = Table([], hand=["Choosing Bear", "Shock"], their_hand=["Shock"])
    t.cast("Choosing Bear", yes=yes)
    assert t.life() == (life, life)
    assert len(t.names("graveyard")) == 1 + yes


def test_without_any_of_these() -> None:
    add(
        card(
            "Dust Bear",
            "Dust Bear deals 2 damage to each creature that doesn't have flying, haste, or reach.",
            "Sorcery",
        )
    )
    add(card("Winged Bear", "Flying"), card("Late Bear", ""))
    t = Table(["Winged Bear", "Late Bear"], hand=["Dust Bear"])
    t.cast("Dust Bear")
    assert t.names() == ["Winged Bear"]


def test_only_the_creature_has_to_be_tapped() -> None:
    add(
        card(
            "Clean Bear",
            "Exile target artifact, enchantment, or tapped creature an opponent controls.",
            "Sorcery",
        )
    )
    t = Table([], hand=["Clean Bear"], theirs=["Small Bear"])
    assert t.options(object, "Clean Bear") == []
    t = Table([], hand=["Clean Bear"], theirs=["Small Bear", "Sol Ring"])
    t.cast("Clean Bear")
    assert t.names("exile", 1) == ["Sol Ring"]


def test_an_odd_mana_value() -> None:
    add(
        card("Odd Bear", "Whenever you cast a spell with an odd mana value, you gain 1 life."),
    )
    t = Table(["Odd Bear"], hand=["Shock", "Small Bear"])
    t.cast("Small Bear")
    assert t.life()[0] == 20
    t.cast("Shock", OPPONENT)
    assert t.life() == (21, 18)


def test_any_color_of_a_list() -> None:
    add(
        card(
            "Dyed Bear",
            "Whenever you cast a spell that's white, blue, black, or red, put a +1/+1 counter on "
            "this creature.",
        )
    )
    t = Table(["Dyed Bear"], hand=["Shock", "Small Bear"])
    t.cast("Small Bear")
    assert t.size("Dyed Bear") == (2, 2)
    t.cast("Shock", OPPONENT)
    assert t.size("Dyed Bear") == (3, 3)


def test_damage_to_itself() -> None:
    add(
        card("Mirror Bear", "Each creature deals damage to itself equal to its power.", "Sorcery"),
        card("Stout Bear", "", power="1", toughness="4"),
    )
    t = Table(["Stout Bear"], hand=["Mirror Bear"], theirs=["Small Bear"])
    t.cast("Mirror Bear")
    assert t.names() == ["Stout Bear"]
    assert t.names("battlefield", 1) == []
    assert t.the("Stout Bear").damage == 1


@pytest.mark.parametrize("x", [0, 1, 3])
def test_investigating_so_often(x: int) -> None:
    """However few cards the library has."""
    add(
        card(
            "Search Bear",
            "Investigate X times, where X is the number of creatures you control.",
            "Sorcery",
        )
    )
    t = Table(["Small Bear"] * x, hand=["Search Bear"], library={"Forest": 1})
    t.cast("Search Bear")
    assert t.names().count("Clue Token") == x


def test_a_copy_of_what_was_exiled() -> None:
    add(
        card(
            "God Bear",
            "{1}: Exile target creature card from a graveyard. Create a token that's a copy of it, "
            "except it's a 4/4 black Spirit.",
        )
    )
    t = Table(["God Bear"], graveyard=["Stout Bear", "Shock"])
    t.activate("God Bear")
    assert t.names("exile") == ["Stout Bear"]
    assert t.names() == ["God Bear", "Stout Bear"]
    assert t.size("Stout Bear") == (4, 4)


def test_the_copy_does_not_stay() -> None:
    add(
        card(
            "Brief Bear",
            "Exile a creature card from your graveyard. Create a token that's a copy of it. It gains "
            "haste until end of turn. Exile it at the beginning of the next end step.",
            "Sorcery",
        )
    )
    t = Table([], hand=["Brief Bear"], graveyard=["Late Bear"])
    t.cast("Brief Bear")
    assert t.names() == ["Late Bear"]
    assert t.keywords("Late Bear") == {"Haste"}
    t.to("End")
    assert t.names() == []
    t = Table([], hand=["Brief Bear"], graveyard=["Shock"])
    t.cast("Brief Bear")
    assert t.names() == []


def test_out_of_several_graveyards() -> None:
    add(
        card(
            "Earth Bear",
            "Choose up to three target cards in graveyards. The owners of those cards shuffle them "
            "into their libraries. You gain 2 life.",
            "Sorcery",
        )
    )
    t = Table([], hand=["Earth Bear"], graveyard=["Shock", "Small Bear"])
    before = t.game.observe(0).players[0].library_size
    t.cast("Earth Bear", "Shock")
    assert t.names("graveyard") == ["Earth Bear", "Small Bear"]
    assert t.game.observe(0).players[0].library_size == before + 1
    assert t.life()[0] == 22


def test_shown_or_not() -> None:
    add(
        card(
            "Study Bear",
            "{1}: Look at the top card of your library. You may reveal that card. If an instant or "
            "sorcery card is revealed this way, you gain 2 life.",
        )
    )
    for top, yes, life in (("Shock", True, 22), ("Shock", False, 20), ("Forest", True, 20)):
        t = Table(["Study Bear"], library={top: 5})
        t.activate("Study Bear", yes=yes)
        assert t.life()[0] == life


def test_what_stays_refused() -> None:
    for text in (
        # Whether life is gained in either case isn't clear enough for these rules.
        "Draw a card if you control a creature, then target player discards a card. Otherwise, you "
        "gain 3 life.",
        "Each player sacrifices a creature. Each opponent who can't loses 3 life.",
        "You gain 1 life. Each player who doesn't loses 3 life.",
        "Exile target creature. Create a token that's a copy of it.",
        "Exile up to two target cards from a single graveyard.",
        "The next creature spell you cast this turn has convoke.",
    ):
        assert refused(card("Unclear Bear", text, "Sorcery")), text
    # It triggers once for all that the spell deals at the same time. [CR 603.2c]
    assert refused(card("Torch Bear", "Whenever a spell you control deals damage, draw a card."))
