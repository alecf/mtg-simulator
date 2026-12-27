"""What was spent to cast something (`mtg_cards.rules.costs_spent`), from Oracle text and in play."""

import pytest
from test_rules_costs import PARSER, Poor, card, new

from mtg_cards import Refused


def test_only_if_a_color_was_spent() -> None:
    """Each part happens if its own color was spent."""
    text = (
        "You gain 3 life if {R} was spent to cast this spell. Draw a card if {G} was spent to "
        "cast this spell. (Do both if {R}{G} was spent.)"
    )
    name = new("Test Both", text, "Sorcery", mana_cost="{R/G}{R/G}")
    for lands, life, drawn in (
        (["Mountain"] * 2, 23, 0),
        (["Forest"] * 2, 20, 1),
        (["Mountain", "Forest"], 23, 1),
    ):
        t = Poor(lands, [name])
        t.cast(name)
        assert (t.life()[0], t.drawn()) == (life, drawn)


def test_a_target_is_chosen_whatever_was_spent() -> None:
    """[CR 601.2c]"""
    text = "Return target creature to its owner's hand if {R} was spent to cast this spell."
    name = new("Test Return", text, "Sorcery", mana_cost="{R/G}")
    for land, left in (("Mountain", []), ("Forest", ["Grizzly Bears"])):
        t = Poor([land], [name], ["Grizzly Bears"])
        t.cast(name, "Grizzly Bears")
        assert t.names("battlefield", 1) == left
    assert not Poor(["Mountain"], [name]).can_cast(name)


def test_the_same_color() -> None:
    text = (
        "When this creature enters, if at least three mana of the same color was spent to cast "
        "it, draw a card."
    )
    name = new("Test Adamant", text, mana_cost="{3}")
    for lands, n in ((["Forest"] * 3, 1), (["Forest", "Forest", "Island"], 0), (["Wastes"] * 3, 0)):
        t = Poor(lands, [name])
        t.cast(name)
        assert t.drawn() == n


def test_unless_two_colors_were_spent() -> None:
    text = (
        "This creature enters with two +1/+1 counters on it unless two or more colors of mana "
        "were spent to cast it."
    )
    name = new("Test Exemplar", text, mana_cost="{2}")
    for lands, size in ((["Forest"] * 2, (4, 4)), (["Forest", "Island"], (2, 2))):
        t = Poor(lands, [name])
        t.cast(name)
        assert t.size(name) == size


@pytest.mark.parametrize(
    "text",
    [
        "When this creature enters, if five or more colors were spent to cast it, draw a card.",
        "When this creature enters, if {S} was spent to cast it, draw a card.",
        "When this creature enters, if mana from a Treasure was spent to cast it, draw a card.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))
