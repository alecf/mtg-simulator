""" "The creature", "the creature you control", and what may have been done to a target.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import card
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native

PARSER = Parser(["Aura", "Bear", "Equipment", "Goblin", "Knight"])


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    if name not in mtg_sim.card_names():
        if "Creature" in types:
            more = {"power": "2", "toughness": "2"} | more
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def test_the_creature_is_sacrificed() -> None:
    """Sneak Attack."""
    name = new(
        "Test Attack",
        "{0}: You may put a creature card from your hand onto the battlefield. That creature gains "
        "haste. Sacrifice the creature at the beginning of the next end step.",
        "Enchantment",
    )
    t = Table([name], ["Hill Giant"])
    t.activate(name, "Hill Giant")
    assert t.names() == ["Hill Giant", name]
    t.attack("Hill Giant")
    assert t.life() == (20, 17)
    t.to("End")
    assert t.names() == [name] and t.names("graveyard") == ["Hill Giant"]


@pytest.mark.parametrize(("helper", "alive"), [(["Air Elemental"], True), ([], False)])
def test_before_it_fights(helper: list[str], alive: bool) -> None:
    """Savage Punch, which says first what happens second."""
    name = new(
        "Test Punch",
        "Target creature you control fights target creature you don't control.\nFerocious — The "
        "creature you control gets +2/+2 until end of turn before it fights if you control a "
        "creature with power 4 or greater.",
    )
    t = Table(["Runeclaw Bear", *helper], [name], ["Hill Giant"])
    t.cast(name, *(["Runeclaw Bear"] if helper else []))
    assert ("Runeclaw Bear" in t.names()) == alive
    assert (t.names(player=1) == []) == alive


def test_one_of_two_targets() -> None:
    name = new(
        "Test Joust",
        "Choose target creature you control and target creature you don't control. The creature you "
        "control gets +2/+2 until end of turn if it's a Bear. Then those creatures fight each other.",
    )
    t = Table(["Runeclaw Bear"], [name], ["Hill Giant"])
    t.cast(name)
    assert (t.names(), t.names(player=1)) == (["Runeclaw Bear"], [])
    t = Table(["Gray Ogre"], [name], ["Hill Giant"])
    t.cast(name)
    assert (t.names(), t.names(player=1)) == ([], ["Hill Giant"])


def test_a_chain() -> None:
    """The player who was hit, or whose creature was, can go on."""
    name = new(
        "Test Chain",
        "Test Chain deals 3 damage to any target. Then that player or that permanent's controller "
        "may pay {R}{R}. If the player does, they may copy this spell and may choose a new target "
        "for that copy.",
        "Instant",
    )
    t = Table([], [name])
    t.cast(name, OPPONENT, yes=False)
    assert t.life() == (20, 17)
    t = Table([], [name], ["Hill Giant"])
    t.cast(name, "Hill Giant")
    # They pay twice with what they have, and nobody has to choose another target.
    assert t.names(player=1) == []
    assert sum(c.tapped for c in t.cards(player=1)) >= 2


@pytest.mark.parametrize(("yes", "drawn"), [(True, 0), (False, 2)])
def test_countered_by_what_is_paid(yes: bool, drawn: int) -> None:
    """Dash Hopes: counters itself if anybody pays."""
    name = new(
        "Test Hopes",
        "When you cast this spell, any player may pay 5 life. If a player does, counter Test Hopes."
        "\nDraw two cards.",
    )
    t = Table([], [name])
    t.cast(name, yes=yes)
    assert t.drawn() == drawn
    assert min(t.life()) == (15 if yes else 20)


def test_what_was_moved_is_asked_about() -> None:
    """Dead Reckoning: as great as it was in the graveyard."""
    name = new(
        "Test Reckoning",
        "You may put target creature card from your graveyard on top of your library. If you do, Test "
        "Reckoning deals damage equal to that card's power to target creature.",
    )
    t = Table([], [name], ["Air Elemental"], graveyard=["Air Elemental"])
    t.cast(name)
    assert t.names(player=1) == [] and t.names("graveyard") == [name]
    t = Table([], [name], ["Air Elemental"], graveyard=["Air Elemental"])
    t.cast(name, yes=False)
    assert t.names(player=1) == ["Air Elemental"]


def test_whoever_controlled_it() -> None:
    """Act of Authority goes to whoever had what it exiled."""
    name = new(
        "Test Authority",
        "{0}: You may exile target artifact. If you do, its controller gains control of this "
        "enchantment.",
        "Enchantment",
    )
    t = Table([name], [], ["Sol Ring"])
    t.activate(name)
    assert (t.names(), t.names(player=1)) == ([], [name])
    t = Table([name], [], ["Sol Ring"])
    t.activate(name, yes=False)
    assert (t.names(), t.names(player=1)) == ([name], ["Sol Ring"])


@pytest.mark.parametrize(
    "text",
    [
        # One of two.
        "Target creature fights another target creature. The creature gets +1/+1 until end of turn.",
        "Tap two target creatures. Untap the creature.",
        "Tap target creature you control and target creature you don't control. Counter Test Card.",
        # Nobody has said which one.
        "Untap the creature.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))
