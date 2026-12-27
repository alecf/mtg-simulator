"""What abilities say about their own cost, spells about what they are paid with, and abilities
that only some targets make cheaper (`mtg_cards.rules.costs_abilities`), from Oracle text."""

import pytest
from test_library import Table
from test_rules_costs import PARSER, Poor, card, meaning, new

from mtg_cards import Refused
from mtg_sim import types as T

HERO = "Legendary Creature — Human"


def hero(name: str) -> str:
    return new(name, f"{name} enters tapped.", HERO)


def test_an_ability_of_a_card_in_hand_that_costs_less() -> None:
    text = (
        "{3}{R}, Discard this card: Draw a card. This ability costs {1} less to activate for each "
        "legendary creature you control."
    )
    name = new("Test Crucible", text, "Legendary Land")
    heroes = [hero("Test Hero"), hero("Test Heroine"), "Grizzly Bears"]
    for mine, enough in ((heroes[1:], False), (heroes, True)):
        t = Poor(["Mountain", "Mountain", *mine], [name])
        assert bool(t.options(T.Activate, name)) == enough


def test_equipping_a_strong_creature() -> None:
    """[CR 602.2b, 601.2f]"""
    text = "Equip {5}. This ability costs {X} less to activate, where X is the power of the creature it targets."
    name = new("Test Belt", text, "Artifact — Equipment")
    t = Poor([name, "Forest", "Forest", "Grizzly Bears", "Centaur Courser"])
    t.activate(name, "Centaur Courser")
    assert t.the(name).attached == t.the("Centaur Courser").id


def test_equip_abilities_that_target_this() -> None:
    text = "Equip abilities you activate that target Test Knight cost {2} less to activate."
    knight = new("Test Knight", text, "Creature — Human")
    sword = new("Test Sword", "Equip {2}", "Artifact — Equipment")
    assert Poor([sword, knight]).options(T.Activate, sword)
    t = Poor([sword, knight, "Grizzly Bears"])
    t.activate(sword)
    assert t.the(sword).attached == t.the(knight).id


def test_exiling_cards_for_a_cheaper_spell() -> None:
    text = (
        "As an additional cost to cast this spell, you may exile any number of blue cards from your "
        "hand. This spell costs {2} less to cast for each card exiled this way.\nDraw a card."
    )
    name = new("Test March", text, "Instant", mana_cost="{4}{G}")
    t = Poor(["Forest"], [name, "Counterspell", "Counterspell", "Doom Blade"])
    t.cast(name, "Counterspell", "Counterspell")
    assert t.names("exile") == ["Counterspell"] * 2 and t.drawn() == 1
    assert not Poor(["Forest"], [name, "Counterspell", "Doom Blade"]).can_cast(name)
    t = Poor(["Forest"] * 5, [name, "Counterspell"])
    t.cast(name)
    assert t.names("exile") == [] and t.drawn() == 1


def test_a_copy_for_each_sacrificed_creature() -> None:
    text = (
        "As an additional cost to cast this spell, you may sacrifice one or more creatures. When "
        "you do, copy this spell for each creature sacrificed this way.\nDraw a card."
    )
    name = new("Test Plumb", text, "Instant", mana_cost="{G}")
    for given in ([], ["Grizzly Bears"], ["Grizzly Bears", "Juggernaut"]):
        t = Table(["Grizzly Bears", "Juggernaut", "Centaur Courser"], [name])
        t.cast(name, *given)
        assert t.drawn() == 1 + len(given) and "Centaur Courser" in t.names()


def test_less_if_an_optional_cost_is_paid() -> None:
    text = (
        "As an additional cost to cast this spell, you may collect evidence 4. This spell costs "
        "{3} less to cast if evidence was collected.\nDraw a card."
    )
    name = new("Test Crime", text, "Instant", mana_cost="{3}{G}")
    t = Poor(["Forest"], [name], graveyard=["Juggernaut"])
    t.cast(name, kicked=True)
    assert t.drawn() == 1 and t.names("exile") == ["Juggernaut"]


def test_life_for_mana_of_a_color() -> None:
    name = new(
        "Test Priest", "For each {B} in a cost, you may pay 2 life rather than pay that mana."
    )
    assert Poor([name, "Forest"], ["Doom Blade"], ["Grizzly Bears"]).can_cast("Doom Blade")
    assert not Poor(["Forest"], ["Doom Blade"], ["Grizzly Bears"]).can_cast("Doom Blade")


def test_basic_land_types_and_different_numbers() -> None:
    """[CR 305.6]"""
    text = "You gain 1 life for each basic land type among lands you control."
    name = new("Test Stream", text, "Sorcery", mana_cost="{G}")
    t = Poor(["Forest", "Forest", "Island", "Mountain"], [name])
    t.cast(name)
    assert t.life() == (23, 20)
    text = "You gain 1 life for each different power among creatures you control."
    name = new("Test Ratio", text, "Sorcery", mana_cost="{G}")
    t = Poor(
        ["Forest", "Grizzly Bears", "Grizzly Bears", "Centaur Courser"], [name], ["Juggernaut"]
    )
    t.cast(name)
    assert t.life() == (22, 20)


def test_in_the_command_zone_too() -> None:
    text = (
        "As long as Test Card is in the command zone or on the battlefield, other Bear spells you "
        "cast cost {1} less to cast."
    )
    assert "in_command_zone: true" in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        # What does it target?
        "{5}: Draw a card. This ability costs {1} less to activate for each color of the creature it targets.",
        "{5}: Draw a card. This ability costs {X} less to activate.",
        "{5}: Draw a card. This ability costs {1} less to activate for each lucky charm.",
        "As an additional cost to cast this spell, you may exile any number of blue cards from your "
        "hand. This spell costs {2} less to cast for each creature exiled this way.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


# ---- What goes with what ----


def test_each_kind_with_an_adjective_of_its_own() -> None:
    ron = meaning("Destroy target noncreature artifact or noncreature enchantment.", "Instant")
    both = "AllOf([Type(Artifact), Not(Type(Creature))]), AllOf([Type(Enchantment), Not(Type(Creature))])"
    assert f"OneOf([{both}])" in ron
    text = "Destroy target artifact or tapped creature."
    name = new("Test Strike", text, "Instant", mana_cost="{G}")
    assert Poor(["Forest"], [name], ["Mind Stone"]).can_cast(name)
    assert not Poor(["Forest"], [name], ["Grizzly Bears"]).can_cast(name)
    # One kind that is both.
    ron = meaning("Destroy target noncreature, nonland permanent.", "Instant")
    assert "OneOf" not in ron and "Not(Type(Creature)), Not(Type(Land))" in ron


def test_unclear_adjectives_are_refused() -> None:
    for text in (
        "Destroy target tapped artifact or creature.",
        "Tap target black or artifact creature.",
    ):
        with pytest.raises(Refused):
            PARSER.card(card(text, "Instant"))
