"""What one sentence says for a time in front of it, and "that many".

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import card
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(["Bear", "Elemental", "Forest", "God", "Goblin", "Wall"])


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def meaning(text: str, types: str = "Sorcery") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


def test_two_subjects() -> None:
    """Sigil Blessing: both for the same time, and the target doesn't get both."""
    name = new(
        "Test Blessing",
        "Until end of turn, target creature you control gets +3/+3 and other creatures you control "
        "get +1/+1.",
    )
    t = Table(["Runeclaw Bear", "Centaur Courser"], [name], theirs=["Grizzly Bears"])
    t.cast(name, "Runeclaw Bear")
    sizes = [t.size(n) for n in ("Runeclaw Bear", "Centaur Courser", "Grizzly Bears")]
    assert sizes == [(5, 5), (4, 4), (2, 2)]
    t.to("Upkeep")
    assert [t.size(n) for n in ("Runeclaw Bear", "Centaur Courser")] == [(2, 2), (3, 3)]


def test_a_rule_for_a_time() -> None:
    name = new("Test Curse", "Until end of turn, players can't gain life.")
    gain = new("Test Salve", "You gain 3 life.")
    t = Table([], [name, gain, gain])
    t.cast(gain)
    assert t.life() == (23, 20)
    t.cast(name)
    t.cast(gain)
    assert t.life() == (23, 20)


def test_no_longer_a_creature() -> None:
    """The gods of Theros."""
    name = new(
        "Test God",
        "Indestructible\nAs long as your devotion to green is less than five, ~ isn't a creature.",
        "Legendary Enchantment Creature — God",
        mana_cost="{G}{G}",
        power="5",
        toughness="5",
    )
    for others, there in ([], False), (["Leatherback Baloth"], True):
        t = Table([name, *others])
        assert ("Creature" in str(t.the(name).types)) == there


def test_that_many() -> None:
    """Tolarian Winds: as many as were discarded, this card not among them."""
    name = new("Test Winds", "Discard all the cards in your hand, then draw that many cards.")
    t = Table([], [name, "Forest", "Forest"])
    t.cast(name)
    assert (t.drawn(), len(t.cards("hand"))) == (2, 2)
    t = Table([], [name])
    t.cast(name)
    assert t.drawn() == 0


def test_a_target_in_what_is_paid() -> None:
    """Wall of Resurgence: the land is chosen as this goes on the stack."""
    name = new(
        "Test Resurgence",
        "When this creature enters, you may put three +1/+1 counters on target land you control. "
        "If you do, that land becomes a 0/0 Elemental creature with haste that's still a land.",
        "Creature — Wall",
        mana_cost="{1}",
        power="0",
        toughness="6",
    )
    for yes in (True, False):
        t = Table(["Mountain"], [name])
        t.cast(name, yes=yes)
        found = [c for c in t.cards() if "Creature" in str(c.types) and c.name != name]
        assert [(c.power, c.toughness) for c in found] == ([(3, 3)] if yes else [])


@pytest.mark.parametrize(
    "text",
    [
        # Two that are different, and nothing says how long the second one is so.
        "Until end of turn, target creature gets +3/+3 and you draw a card.",
        # Other than which one.
        "Until end of turn, creatures you control get +1/+1 and other creatures get -1/-1.",
        # Not something that lasts.
        "Until end of turn, destroy target creature.",
        # How many of what.
        "Draw a card, then you gain that many life.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


def test_from_the_graveyard_this_turn() -> None:
    """Yawgmoth's Will: once each, as they are exiled then, and only this turn."""
    name = new(
        "Test Will",
        "Until end of turn, you may play lands and cast spells from your graveyard.\nIf a card would "
        "be put into your graveyard from anywhere this turn, exile that card instead.",
    )
    t = Table([], [name], graveyard=["Lightning Bolt", "Forest", "Runeclaw Bear"])
    assert not t.options(T.Cast, "Lightning Bolt")
    t.cast(name)
    t.cast("Lightning Bolt", OPPONENT)
    t.cast("Runeclaw Bear")
    lands = len(t.cards())
    t.land("Forest")
    assert len(t.cards()) == lands + 1
    assert t.life() == (20, 17) and "Runeclaw Bear" in t.names()
    assert t.names("exile") == ["Lightning Bolt", name] and t.names("graveyard") == []
    # Not on your next turn any more.
    t = Table([], [name], graveyard=["Runeclaw Bear"])
    t.cast(name)
    for step in ("Upkeep", "Draw", "Upkeep", "PrecombatMain"):
        t.to(step)
    assert t.game.observe(0).active == 0
    assert not t.options(T.Cast, "Runeclaw Bear")
