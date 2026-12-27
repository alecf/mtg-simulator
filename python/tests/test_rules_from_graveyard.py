"""What cards do with themselves while they are in the graveyard.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import Table
from test_rules_named_again import new

from mtg_cards import Refused


@pytest.mark.parametrize("yes", [True, False])
def test_returned_by_a_land(yes: bool) -> None:
    """Bloodghast."""
    name = new(
        "Test Ghast",
        "Whenever a land you control enters, you may return this card from your graveyard to the "
        "battlefield.",
        "Creature — Goblin",
    )
    t = Table([], ["Forest"], graveyard=[name])
    t.land("Forest", yes=yes)
    assert (name in t.names()) == yes
    assert (name in t.names("graveyard")) != yes


def test_it_works_only_there() -> None:
    """On the battlefield nothing is asked. [CR 113.6m]"""
    name = new(
        "Test Crawler",
        "Whenever a land you control enters, you may pay {1}. If you do, return this card from your "
        "graveyard to your hand.",
        "Creature — Goblin",
    )
    t = Table([name], ["Forest"])
    t.land("Forest")
    assert name in t.names() and not any(c.tapped for c in t.cards())
    t = Table([], ["Forest"], graveyard=[name])
    t.land("Forest")
    assert name in t.names("hand") and sum(c.tapped for c in t.cards()) == 1


def test_tapped_and_attacking() -> None:
    """Phoenix Chick."""
    name = new(
        "Test Chick",
        "Whenever you attack with two or more creatures, you may pay {R}{R}. If you do, return this "
        "card from your graveyard to the battlefield tapped and attacking with a +1/+1 counter on it.",
        "Creature — Goblin",
    )
    t = Table(["Hill Giant", "Runeclaw Bear"], graveyard=[name])
    t.attack("Hill Giant", "Runeclaw Bear")
    assert t.size(name) == (3, 3)
    assert t.life() == (20, 20 - 3 - 2 - 3)
    t = Table(["Hill Giant"], graveyard=[name])
    t.attack("Hill Giant")
    assert t.life() == (20, 17) and name in t.names("graveyard")


def test_of_a_sorcery() -> None:
    """Kozilek's Return and Whiteout: what a spell can do later."""
    name = new(
        "Test Return",
        "Draw a card.\nWhenever a land you control enters, you may exile this card from your "
        "graveyard. If you do, this card deals 2 damage to each creature.",
    )
    t = Table(["Runeclaw Bear"], ["Forest"], graveyard=[name])
    t.land("Forest")
    assert t.names("exile") == [name] and "Runeclaw Bear" not in t.names()
    t = Table(["Runeclaw Bear"], ["Forest"], graveyard=[name])
    t.land("Forest", yes=False)
    assert t.names("graveyard") == [name] and "Runeclaw Bear" in t.names()
    name = new(
        "Test Whiteout",
        "Draw a card.\nSacrifice an artifact: Return this card from your graveyard to your hand.",
        "Instant",
    )
    t = Table(["Sol Ring"], graveyard=[name])
    t.activate(name)
    assert t.names("hand") == [name] and "Sol Ring" not in t.names()


def test_when_the_enchanted_creature_dies() -> None:
    """Screams from Within: the Aura is there by the time this resolves."""
    name = new(
        "Test Screams",
        "Enchant creature\nWhen enchanted creature dies, return this card from your graveyard to the "
        "battlefield.",
        "Enchantment — Aura",
    )
    t = Table(["Hill Giant"], [name, "Terminate"], ["Air Elemental"])
    t.cast(name, "Hill Giant")
    t.cast("Terminate", "Hill Giant")
    assert name in t.names() and "Hill Giant" in t.names("graveyard")


@pytest.mark.parametrize(
    ("text", "types"),
    [
        ("Whenever ~ attacks, return this card from your graveyard to your hand.", "Creature"),
        ("{T}: Return this card from your graveyard to your hand.", "Creature"),
        ("Return this card from your graveyard to your hand.", "Sorcery"),
        ("Whenever you gain life, draw a card.", "Sorcery"),
        ("{2}: Draw a card.", "Sorcery"),
        (
            "Whenever a land you control enters, return this card from your graveyard to the "
            "battlefield face down.",
            "Creature",
        ),
    ],
)
def test_refused(text: str, types: str) -> None:
    with pytest.raises(Refused):
        new(f"Test {text}", text.replace("~", f"Test {text}"), types)
