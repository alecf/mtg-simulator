"""What "it" is after a cost, numbers compared, and things that have something in common
(`mtg_cards.rules.costs_*`), from Oracle text and in play."""

import pytest
from test_library import Table
from test_rules_costs import PARSER, Poor, card, meaning, new

from mtg_cards import Refused
from mtg_sim import types as T


def test_that_creature_after_a_cost() -> None:
    """The one that was sacrificed, as it last was. [CR 608.2h]"""
    text = "Sacrifice another creature: You gain X life, where X is that creature's power."
    name = new("Test Butcher", text)
    t = Table([name, "Centaur Courser"])
    t.activate(name)
    assert t.life() == (23, 20)


def test_even_and_odd() -> None:
    text = "When this creature enters, if its power is even, draw a card."
    for power, n in ((2, 1), (3, 0), (0, 1)):
        name = new(f"Test Even{power}", text, mana_cost="{G}", power=str(power), toughness="4")
        t = Table([], [name])
        t.cast(name)
        assert t.drawn() == n


def test_all_of_a_color() -> None:
    text = "When this creature enters, if all creatures are green, draw a card."
    name = new("Test Purist", text, mana_cost="{G}")
    for theirs, n in ((["Grizzly Bears"], 1), (["Grizzly Bears", "Juggernaut"], 0), ([], 1)):
        t = Table([], [name], theirs)
        t.cast(name)
        assert t.drawn() == n


def test_two_numbers() -> None:
    text = (
        "When this creature enters, if the number of creatures you control is greater than the "
        "number of lands you control, draw a card."
    )
    name = new("Test Crowd", text, mana_cost="{G}")
    for more, n in (([], 0), (["Grizzly Bears"], 1)):
        t = Poor(["Forest", *more], [name])
        t.cast(name)
        assert t.drawn() == n


def test_cards_in_all_graveyards() -> None:
    text = "{T}: Draw a card. Activate only if there are three or more land cards total in all graveyards."
    name = new("Test Digger", text, "Artifact")
    for n, enough in ((2, False), (3, True)):
        t = Poor([name], graveyard=["Forest"] * n)
        assert bool(t.options(T.Activate, name)) == enough


def test_radiance() -> None:
    text = (
        "Target creature and each other creature that shares a color with it get +1/+1 until end "
        "of turn."
    )
    name = new("Test Radiance", text, "Instant", mana_cost="{G}")
    t = Table(["Grizzly Bears", "Juggernaut"], [name], ["Centaur Courser"])
    t.cast(name, "Grizzly Bears")
    assert t.the("Grizzly Bears").power == 3 and t.the("Juggernaut").power == 5
    assert t.the("Centaur Courser").power == 4
    # What has no color shares none, not even with others that have none. [CR 105.2c]
    t = Table(["Grizzly Bears", "Juggernaut", "Mind Stone"], [name])
    t.cast(name, "Juggernaut")
    assert t.the("Juggernaut").power == 6 and t.the("Grizzly Bears").power == 2


def test_a_spell_that_will_enter_with_more() -> None:
    text = (
        "Whenever you cast a creature spell, that creature enters with an additional +1/+1 counter "
        "on it."
    )
    name = new("Test Mentor", text, "Enchantment")
    t = Table([name], ["Grizzly Bears", "Centaur Courser"])
    t.cast("Grizzly Bears")
    assert t.the("Grizzly Bears").power == 3


def test_each_has_its_own_number() -> None:
    """ "Its" in what a static ability gives is each of those that it is about."""
    text = "Each creature you control gets +0/+X, where X is its mana value."
    name = new("Test Bulwark", text, "Enchantment")
    t = Table([name, "Grizzly Bears", "Juggernaut"])
    assert t.the("Grizzly Bears").toughness == 4 and t.the("Juggernaut").toughness == 7


@pytest.mark.parametrize(
    "text",
    [
        # Which of the two is meant?
        "Sacrifice a creature and an artifact: You gain X life, where X is that creature's power.",
        "Whenever you cast a creature spell, target creature enters with a +1/+1 counter on it.",
        "When this creature enters, if all creatures are strange, draw a card.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


def test_overload() -> None:
    """ "Each" in the place of "target". [CR 702.96a]"""
    text = "Return target nonland permanent you don't control to its owner's hand.\nOverload {6}{U}"
    ron = meaning(text, "Instant")
    assert "Named(word: Overload" in ron and "Move(what: Target(0), to: Hand)" in ron


def test_mana_for_what_enters_with_more() -> None:
    text = (
        "{T}: Add {G}. If this mana is spent to cast a creature spell, that creature enters with "
        "an additional +1/+1 counter on it."
    )
    name = new("Test Nursery", text, "Land")
    t = Poor([name, "Forest", "Forest"], ["Grizzly Bears"])
    t.activate(name)
    t.cast("Grizzly Bears")
    assert t.the("Grizzly Bears").power == 3
    t = Poor([name, "Forest", "Forest"], ["Grizzly Bears"])
    t.cast("Grizzly Bears")  # With other mana, or with this.
    assert t.the("Grizzly Bears").power in (2, 3)


def test_other_than_the_enchanted_creature() -> None:
    text = "Enchant creature\nEnchanted creature gets +1/+1 for each other creature you control."
    name = new("Test Pack", text, "Enchantment — Aura")
    t = Table(["Grizzly Bears", "Centaur Courser", "Juggernaut"], [name])
    t.cast(name, "Grizzly Bears")
    assert t.size("Grizzly Bears") == (4, 4)


def test_for_each_other_of_a_group() -> None:
    text = "Each creature you control gets +1/+0 for each other creature you control."
    name = new("Test Chorus", text, "Enchantment")
    t = Table([name, "Grizzly Bears", "Centaur Courser"], theirs=["Juggernaut"])
    assert t.size("Grizzly Bears") == (3, 2) and t.size("Centaur Courser") == (4, 3)


def test_one_of_two_for_each() -> None:
    name = new("Test Twin", "{T}: Add {R} or {G} for each creature you control.", "Artifact")
    assert "count: Count(All(" in meaning("{T}: Add {R} or {G} for each creature you control.")
    for mine, enough in ((["Juggernaut", "Grizzly Bears"], True), (["Juggernaut"], False)):
        t = Poor([name, *mine], ["Grizzly Bears"])
        t.activate(name)
        assert t.can_cast("Grizzly Bears") == enough
