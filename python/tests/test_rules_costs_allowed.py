"""What costs at least so much, what can be done as though something had haste, and what else
abilities cost (`mtg_cards.rules.costs_allowed`), from Oracle text and in play."""

from typing import Any

import pytest
from test_library import OPPONENT
from test_rules_costs import Poor, meaning, new

from mtg_cards import Refused
from mtg_sim import types as T


def tapped(t: Any, name: str) -> int:
    return sum(c.tapped for c in t.cards() if c.name == name)


def test_at_least_three() -> None:
    """[CR 601.2f] Only while it's untapped, and what costs more stays as it is."""
    text = (
        "As long as this artifact is untapped, each spell that would cost less than three mana to "
        "cast costs three mana to cast.\n{T}: You gain 1 life."
    )
    name = new("Test Sphere", text, "Artifact")
    lands = ["Mountain"] * 5
    t = Poor([name, *lands], ["Lightning Bolt", "Hill Giant"])
    t.cast("Lightning Bolt", OPPONENT)
    assert tapped(t, "Mountain") == 3
    t = Poor([name, *lands], ["Hill Giant"])
    t.cast("Hill Giant")
    assert tapped(t, "Mountain") == 4
    t = Poor([name, *lands], ["Lightning Bolt"])
    t.activate(name)
    t.cast("Lightning Bolt", OPPONENT)
    assert tapped(t, "Mountain") == 1


def test_activating_as_though_with_haste() -> None:
    """[CR 302.6] It is not haste: they still can't attack."""
    text = (
        "You may activate abilities of creatures you control as though those creatures had haste."
    )
    name = new("Test Elixir", text, "Artifact")
    pinger = new("Test Pinger", "{T}: You gain 1 life.", mana_cost="{R}")
    for mine, can in (([name], True), ([], False)):
        t = Poor([*mine, "Mountain"], [pinger])
        t.cast(pinger)
        assert bool(t.options(T.Activate, pinger)) is can


def test_an_additional_loyalty() -> None:
    """[CR 606.5] The two are paid as one."""
    text = "Planeswalkers' loyalty abilities you activate cost an additional [+1] to activate."
    name = new("Test Lion", text)
    walker = new("Test Walker", "−2: You gain 1 life.", "Legendary Planeswalker", loyalty="4")
    for mine, left in (([name], 3), ([], 2)):
        t = Poor([*mine, "Forest", "Forest"], [walker])
        t.cast(walker)
        t.activate(walker)
        assert t.the(walker).counters["loyalty"] == left


def test_an_additional_sacrifice() -> None:
    text = (
        'Activated abilities of nontoken Bears cost an additional "Sacrifice a land" to activate.'
    )
    name = new("Test Suppression", text, "Enchantment")
    bear = new("Test Active Bear", "Pay 1 life: You gain 2 life.")
    t = Poor([name, bear])
    assert not t.options(T.Activate, bear)
    t = Poor([name, bear, "Forest"])
    t.activate(bear)
    assert t.life() == (21, 20) and "Forest" not in t.names()


@pytest.mark.parametrize(
    "text",
    [
        "Activated abilities of Bears cost an additional [+1] to activate.",
        "Activated abilities of Bears cost an additional sacrifice to activate.",
        "Creatures you control can attack as though they had haste and flying.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text, "Enchantment")


def test_only_from_the_graveyard() -> None:
    text = "You may cast this card from your graveyard, but not from anywhere else."
    name = new("Test Haakon", text, mana_cost="{B}")
    t = Poor(["Swamp"], [name])
    assert not t.can_cast(name)
    t = Poor(["Swamp"], graveyard=[name])
    t.cast(name)
    assert name in t.names()


def test_any_mana_for_its_abilities() -> None:
    """[CR 609.4b] Of this, not of another."""
    text = (
        "You may spend mana as though it were mana of any color to pay the activation costs of "
        "this artifact's abilities.\n{U}: You gain 1 life."
    )
    name = new("Test Refractor", text, "Artifact")
    other = new("Test Fountain", "{U}: You gain 2 life.", "Artifact")
    t = Poor([name, other, "Mountain"])
    assert t.options(T.Activate, name) and not t.options(T.Activate, other)


def test_not_blocked_by_the_monarchs() -> None:
    found = meaning("This creature can't be blocked by creatures the monarch controls.")
    assert "ControlledBy(All([Player, Holds(Monarch)]))" in found


def test_paying_that_to_cast_it() -> None:
    """[CR 118.9]"""
    text = "As long as you control a Bear, you may pay {R} to cast this spell."
    name = new("Test Hazard", text, mana_cost="{5}{R}")
    assert Poor(["Mountain", "Grizzly Bears"], [name]).can_cast(name)
    assert not Poor(["Mountain", "Hill Giant"], [name]).can_cast(name)
