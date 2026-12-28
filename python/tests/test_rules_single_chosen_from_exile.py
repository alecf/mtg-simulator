"""Cards that act on what a cost or a choice has left, played. What is expected was written from their
text and the rules."""

import pytest
from test_library import LIBRARY
from test_rules_choices import Chooser, Mode
from test_rules_single_mass_effects import Finder, against, hand

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


def test_a_total_mana_value() -> None:
    dead = [ANGEL, BEAR, GIANT, "Ornithopter"]
    t = Chooser(["The War in Heaven"], graveyard=dead, library={"Plains": 20})
    for picks in ([], [ANGEL, BEAR]):  # It has had its first chapter.
        for step in ("End", "Upkeep", "End", "Upkeep"):
            t.to(step)
        t.to("PrecombatMain", *picks)
    assert {ANGEL, BEAR} <= set(t.names()) and GIANT not in t.names()
    assert dict(t.the(ANGEL).counters) == {"necrodermis": 1}


def test_an_army_of_their_dead() -> None:
    t = against(LIBRARY, [], ["Ghastly Conscription"], their_graveyard=[BEAR, GIANT, "Shock"])
    t.cast("Ghastly Conscription", THEM)
    mine = [c for c in t.cards() if c.power is not None]
    assert [(c.power, c.toughness) for c in mine] == [(2, 2), (2, 2)]
    assert t.names("graveyard", 1) == ["Shock"]


def test_lands_for_lands() -> None:
    t = Finder([BEAR, "Ornithopter", "Wasteland"], ["Wave of Vitriol"], ["Wasteland", "Wasteland"])
    t.cast("Wave of Vitriol")
    assert t.names() == [BEAR] and t.names(player=1) == []
    assert (len(t.cards()), len(t.cards(player=1))) == (25 + 1 + 1, 25 + 2)
    t = Finder([BEAR, "Wasteland"], ["Wave of Vitriol"], [])
    t.cast("Wave of Vitriol", yes=False)
    assert len(t.cards()) == 25 + 1


def test_both_come_back() -> None:
    t = Chooser([GIANT], ["Rescue from the Underworld"], graveyard=[BEAR])
    t.cast("Rescue from the Underworld", BEAR)
    assert t.names() == [] and t.names("exile") == ["Rescue from the Underworld"]
    t.to("End")
    t.to("Upkeep")  # Theirs.
    assert t.names() == []
    t.to("End")
    t.to("Upkeep")
    assert t.names() == [GIANT, BEAR]


def test_whispers() -> None:
    t = Chooser(["Endless Whispers", BEAR], ["Shock"])
    t.cast("Shock", BEAR, THEM)
    assert t.names("graveyard") == [BEAR, "Shock"]
    t.to("End")
    assert t.names(player=1) == [BEAR] and t.names("graveyard") == ["Shock"]


def test_an_opponent_chooses_which_returns() -> None:
    t = Chooser(["Coin of Fate"], graveyard=[BEAR, GIANT])
    t.activate("Coin of Fate", GIANT)
    assert t.names() == [BEAR] and t.the(BEAR).tapped and t.drawn() == -1
    assert t.game.observe(0).monarch == 0


@pytest.mark.parametrize(("yes", "life"), [(True, 18), (False, 20)])
def test_a_memory(yes: bool, life: int) -> None:
    t = Chooser([], ["Storm of Memories"], graveyard=["Shock", "Fireblast", BEAR])
    t.cast("Storm of Memories", *(["Shock", THEM] if yes else []), yes=yes)
    # Fireblast costs too much to be the one. Either way the other is in exile.
    assert t.life() == (20, life) and t.names("exile") == ["Shock"]


@pytest.mark.parametrize(("mine", "back"), [(BEAR, True), ("Bonesplitter", False)])
def test_one_type_for_the_same(mine: str, back: bool) -> None:
    t = Chooser(["Spirit-Sister's Call", mine], ["Shock"], graveyard=[ANGEL])
    t.to("End", ANGEL)
    assert (ANGEL in t.names()) == back and (mine in t.names()) != back
    if back:
        t = Chooser(["Spirit-Sister's Call", BEAR], ["Doom Blade"], graveyard=[GIANT])
        t.to("End", GIANT)
        t.cast("Doom Blade", GIANT)
        assert t.names("exile") == [GIANT]


@pytest.mark.parametrize(("yes", "drawn"), [(True, -1), (False, -1)])
def test_top_or_bottom(yes: bool, drawn: int) -> None:
    t = Chooser([], ["Tolarian Contempt"], [BEAR, GIANT])
    t.cast("Tolarian Contempt")
    t.to("End", GIANT, yes=yes)
    assert t.names(player=1) == [BEAR] and t.drawn(1) == drawn


def test_wood_from_land() -> None:
    t = Chooser([], ["Hew the Entwood"], library={"Ornithopter": 2, "Wasteland": 1, BEAR: 0})
    t.cast("Hew the Entwood", *["Forest"] * 3, "Ornithopter", "Ornithopter")
    assert t.names() == ["Ornithopter", "Ornithopter"]
    assert len(t.cards("graveyard")) == 4 and t.drawn() == 40 - 1


def test_two_are_left() -> None:
    t = Finder([], ["Ecological Appreciation"], library={BEAR: 1, ELF: 1}, graveyard=[GIANT, ANGEL])
    t.cast("Ecological Appreciation", 4)
    # The angel is worth too much, so of three, one is left.
    assert len(t.names()) == 1 and t.names("exile") == ["Ecological Appreciation"]
    assert t.names("graveyard") == [ANGEL] and t.drawn() == 40 - 2


@pytest.mark.parametrize(
    ("mine", "both"), [(["Ornithopter", "Glorious Anthem"], True), ([BEAR], False)]
)
def test_both_with_two_kinds_of_permanents(mine: list[str], both: bool) -> None:
    t = Chooser(mine, ["Soul Transfer"], [GIANT], graveyard=[ANGEL])
    t.cast(
        "Soul Transfer", Mode(0), *([Mode(1)] if both else []), GIANT, *([ANGEL] if both else [])
    )
    assert t.names("exile", 1) == [GIANT] and hand(t, 0) == int(both)


def test_a_dance_in_combat() -> None:
    t = Chooser([], ["Cauldron Dance", ANGEL], graveyard=[GIANT])
    t.to("BeginCombat")
    t.cast("Cauldron Dance", GIANT, ANGEL)
    assert t.names() == [GIANT, ANGEL]
    t.to("End")
    assert t.names() == [] and t.names("graveyard") == ["Cauldron Dance", ANGEL]
    assert t.names("hand") == [GIANT]
