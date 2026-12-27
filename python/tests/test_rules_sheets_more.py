"""What cards with several faces and battles say that few others do, from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_sheets import add, card, refused, two

from mtg_sim import types


def alone(name: str, text: str, types: str = "Creature — Bear") -> Table:
    add(card(name, text, types))
    return Table([name])


def test_trailing_if() -> None:
    text = "{1}: Draw a card if you control an artifact."
    t = alone("Tinker Bear", text)
    t.activate("Tinker Bear")
    assert t.drawn() == 0
    t = Table(["Tinker Bear", "Sol Ring"])
    t.activate("Tinker Bear")
    assert t.drawn() == 1


@pytest.mark.parametrize(
    "text",
    [
        # Is that about both?
        "{1}: You gain 2 life and draw a card if you control an artifact.",
        "{1}: Draw a card if you control an artifact and you gain 2 life.",
        # What happens with an opponent's control isn't known.
        "{1}: Put target creature card from your graveyard onto the battlefield under an "
        "opponent's control.",
    ],
)
def test_refused(text: str) -> None:
    assert refused(card("Odd Bear", text))


def test_if_you_cant() -> None:
    text = (
        "{1}: Sacrifice an artifact. If you can't, tap this creature and it deals 3 damage to you."
    )
    t = alone("Greedy Bear", text)
    t.activate("Greedy Bear")
    assert t.the("Greedy Bear").tapped
    assert t.life() == (17, 20)
    t = Table(["Greedy Bear", "Sol Ring"])
    t.activate("Greedy Bear")
    assert not t.the("Greedy Bear").tapped
    assert t.life() == (20, 20)
    assert t.names() == ["Greedy Bear"]


def test_as_much_as_possible() -> None:
    # [CR 609.3]
    add(card("Grave Bear", "{1}: Exile two cards from your graveyard. If you can't, draw a card."))
    t = Table(["Grave Bear"], graveyard=["Shock"])
    t.activate("Grave Bear")
    assert (t.names("graveyard"), t.names("exile"), t.drawn()) == ([], ["Shock"], 1)
    t = Table(["Grave Bear"], graveyard=["Shock", "Opt", "Divination"])
    t.activate("Grave Bear")
    assert (len(t.names("graveyard")), t.drawn()) == (1, 0)


def test_neither() -> None:
    text = (
        "{1}: Exile target card from a graveyard. If it was a creature card, draw a card. If it was a "
        "land card, draw two cards. Otherwise, you gain 3 life."
    )
    add(card("Fortune Bear", text))
    for what, drawn, life in (
        ("Runeclaw Bear", 1, 20),
        ("Cephalid Coliseum", 2, 20),
        ("Shock", 0, 23),
    ):
        t = Table(["Fortune Bear"], graveyard=[what])
        t.activate("Fortune Bear")
        assert (t.drawn(), t.life()[0]) == (drawn, life)


def test_what_has_entered_counts_wherever_it_is() -> None:
    text = "{1}: You gain 1 life for each creature that entered the battlefield under your control this turn."
    add(card("Census Bear", text), card("Brief Bear", "Sacrifice this creature: Draw a card."))
    t = Table(["Census Bear"], hand=["Brief Bear"])
    t.activate("Census Bear")
    assert t.life()[0] == 20
    t.cast("Brief Bear")
    t.activate("Brief Bear")
    assert t.names() == ["Census Bear"]
    t.activate("Census Bear")
    assert t.life()[0] == 21


def test_tokens_for_each_opponent_and_three_times() -> None:
    text = (
        "If one or more creature tokens would be created under your control, three times that many of "
        "those tokens are created instead.\n{1}: For each opponent, you create a 1/1 white Human "
        "creature token.\n{2}: Create a Treasure token."
    )
    t = alone("Crowd Bear", text)
    t.activate("Crowd Bear")
    assert t.names() == ["Crowd Bear", *["Human Token"] * 3]


@pytest.mark.xfail(
    reason="the engine looks at the front face to see whether it is an Aura", strict=True
)
def test_attached_to_an_opponent() -> None:
    front = card(
        "Spite Bear",
        "Sacrifice this creature: Draw a card.\nWhen this creature dies, return it to the battlefield "
        "transformed under your control attached to target opponent.",
    )
    back = card(
        "Spite Curse",
        "Enchant player\nAt the beginning of enchanted player's upkeep, that player loses 1 life and "
        "you gain 1 life.",
        "Enchantment — Aura",
    )
    add(two("transform", front, back))
    t = Table(["Spite Bear"])
    t.activate("Spite Bear")
    assert t.names() == ["Spite Curse"]
    t.to("Upkeep")
    assert t.life() == (21, 19)


def test_noncombat_damage() -> None:
    text = "{1}: Draw a card if an opponent was dealt noncombat damage this turn."
    add(card("Burning Bear", text))
    t = Table(["Burning Bear"], hand=["Shock"])
    t.activate("Burning Bear")
    assert t.drawn() == 0
    t.cast("Shock", OPPONENT)
    t.activate("Burning Bear")
    assert (t.life()[1], t.drawn()) == (18, 1)


def test_pay_x_when_you_do() -> None:
    text = (
        "Whenever another creature you control enters, you may pay {X}. When you do, put X +1/+1 "
        "counters on this creature."
    )
    add(card("Payday Bear", text))
    t = Table(["Payday Bear"], hand=["Runeclaw Bear"])
    t.cast("Runeclaw Bear", yes=False)
    assert not t.the("Payday Bear").counters


def test_graveyards_are_safe() -> None:
    add(
        card("Guard Bear", "Cards in graveyards can't be the targets of spells or abilities."),
        card("Digger Bear", "{1}: Exile target card from a graveyard."),
    )
    t = Table(["Digger Bear"], graveyard=["Shock"])
    t.activate("Digger Bear")
    assert t.names("exile") == ["Shock"]
    t = Table(["Digger Bear", "Guard Bear"], graveyard=["Shock"])
    assert not t.options(types.Activate, "Digger Bear")
