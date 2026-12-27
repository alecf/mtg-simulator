"""What is done with the name of a card that somebody chose.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT
from test_rules_choices import Chooser, Mode
from test_rules_unless import new

import mtg_sim.types as T

BAN = "Conjurer's Ban"


def can(t: Chooser, kind: type, name: str) -> bool:
    return bool(t.options(kind, name))


def test_neither_cast_nor_played() -> None:
    t = Chooser([], [BAN, "Runeclaw Bear", "Forest"])
    assert can(t, T.Cast, "Runeclaw Bear")
    t.cast(BAN, "Runeclaw Bear")
    assert not can(t, T.Cast, "Runeclaw Bear") and can(t, T.PlayLand, "Forest")
    assert t.drawn() == 1
    t = Chooser([], [BAN, "Runeclaw Bear", "Forest"])
    t.cast(BAN, "Forest")
    assert can(t, T.Cast, "Runeclaw Bear") and not can(t, T.PlayLand, "Forest")


def test_only_opponents_and_until_your_next_turn() -> None:
    """Academic Probation."""
    t = Chooser(
        [], ["Academic Probation", "Runeclaw Bear"], their_hand=["Runeclaw Bear", "Centaur Courser"]
    )
    t.cast("Academic Probation", Mode(0), "Runeclaw Bear")
    assert can(t, T.Cast, "Runeclaw Bear")
    found = {}
    for _ in range(200):
        d, view = t.game.decision, t.game.observe(0)
        assert d
        if view.active == 1 and view.step == "PrecombatMain" and d.player == 1:
            found = {n: can(t, T.Cast, n) for n in ("Runeclaw Bear", "Centaur Courser")}
            break
        t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
    assert found == {"Runeclaw Bear": False, "Centaur Courser": True}


@pytest.mark.parametrize(
    ("name", "drawn", "left"), [("Runeclaw Bear", 0, 1), ("Centaur Courser", 1, 2)]
)
def test_discarded_or_a_card_for_you(name: str, drawn: int, left: int) -> None:
    """Brain Pry: only one of those with that name."""
    hand = ["Runeclaw Bear", "Runeclaw Bear"]
    t = Chooser([], ["Brain Pry"], their_hand=hand)
    t.cast("Brain Pry", OPPONENT, name)
    assert (t.drawn(), len(t.cards("hand", 1))) == (drawn, left)


def test_a_card_that_was_milled() -> None:
    """Foreshadow."""
    t = Chooser([], ["Foreshadow"])
    t.cast("Foreshadow", "Runeclaw Bear")
    [milled] = t.cards("graveyard", 1)
    for name, drawn in (milled.name, 1), ("Runeclaw Bear", 0):
        t = Chooser([], ["Foreshadow"])
        t.cast("Foreshadow", name)
        assert len(t.cards("graveyard", 1)) == 1 and t.drawn() == drawn


def test_for_each_in_the_hand() -> None:
    """Thought Hemorrhage."""
    t = Chooser(
        [], ["Thought Hemorrhage"], theirs=["Runeclaw Bear"], their_hand=["Runeclaw Bear"] * 2
    )
    t.cast("Thought Hemorrhage", OPPONENT, "Runeclaw Bear")
    assert t.life() == (20, 14)
    assert t.names(player=1) == ["Runeclaw Bear"]


@pytest.mark.parametrize(("number", "life"), [(3, 12), (2, 20)])
def test_as_many_as_there_are(number: int, life: int) -> None:
    """Mindblaze: exactly so many of them."""
    t = Chooser([], ["Mindblaze"], library={"Runeclaw Bear": 3, "Forest": 10})
    t.cast("Mindblaze", T.Player(0), "Runeclaw Bear", number)
    assert t.life() == (life, 20)


def test_only_the_first_one() -> None:
    """Medomai's Prophecy."""
    name = new(
        "Test Prophecy",
        "Choose a card name. When you cast a spell with the chosen name for the first time this "
        "turn, draw two cards.",
    )
    bear = "Runeclaw Bear"
    t = Chooser([], [name, bear, bear, "Centaur Courser"])
    t.cast(name, bear)
    for spell, drawn in ("Centaur Courser", 0), (bear, 2), (bear, 2):
        t.cast(spell)
        assert t.drawn() == drawn
    # The first one was cast before: the next one isn't the first.
    t = Chooser([], [name, bear, bear])
    t.cast(bear)
    t.cast(name, bear)
    t.cast(bear)
    assert t.drawn() == 0


def test_each_creature_of_that_name() -> None:
    """The Clone Saga."""
    name = new(
        "Test Clones",
        "Choose a card name. Whenever a creature with the chosen name deals combat damage to a "
        "player this turn, draw a card.",
    )
    t = Chooser(["Runeclaw Bear", "Centaur Courser", "Ornithopter"], [name])
    t.cast(name, "Runeclaw Bear")
    t.attack("Runeclaw Bear", "Centaur Courser")
    assert (t.drawn(), t.life()) == (1, (20, 15))
