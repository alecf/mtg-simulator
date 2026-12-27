"""More cards whose effects no other card has, played. What is expected was written from their text and
the rules."""

from typing import Any

import pytest
from test_library import LANDS, LIBRARY
from test_rules_choices import Chooser, Mode, printed

from mtg_sim import Game, Position, Side
from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


def hand(t: Chooser, player: int = 1) -> int:
    return int(t.game.observe(0).players[player].hand_size)


class Finder(Chooser):
    """Finds all that can be found."""

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        if d and d.reason == "Search" and isinstance(d.kind, T.SelectObjects):
            self.game.submit(T.Select(tuple(d.kind.candidates[: d.kind.max])))
        else:
            super().answer(picks, yes, kicked)


def against(library: dict[str, int], mine: list[str], held: list[str], **how: list[str]) -> Finder:
    """A table where the other player's library isn't only lands."""
    for name in [*mine, *held]:
        printed(name)
    t = Finder()
    me = Side([*LANDS, *mine], hand=held, graveyard=how.get("graveyard", []), library=LIBRARY)
    dead = how.get("their_graveyard", [])
    them = Side([*LANDS, *how.get("theirs", [])], library=library, graveyard=dead)
    t.game = Game(Position([me, them], step="PrecombatMain", turn=5), check_invariants=True)
    return t


# ---- Libraries ----


def test_dragons_of_different_names() -> None:
    dragons = {"Shivan Dragon": 2, "Furnace Whelp": 1, BEAR: 10}
    t = Chooser([], ["Tiamat"], library=dragons)
    t.cast("Tiamat", "Shivan Dragon", "Furnace Whelp")
    assert t.names("hand") == ["Furnace Whelp", "Shivan Dragon"]


def test_two_of_nine_cards_of_theirs() -> None:
    t = Chooser([], ["Black Cat, Cunning Thief"])
    t.cast("Black Cat, Cunning Thief")
    assert len(t.cards("exile", 1)) == 2 and t.drawn(1) == 2


@pytest.mark.parametrize(("theirs", "stays"), [(BEAR, False), (ANGEL, True)])
def test_a_card_name_to_escape(theirs: str, stays: bool) -> None:
    t = against({BEAR: 20}, ["Sphinx Ambassador"], [])
    t.attack("Sphinx Ambassador", picks=[theirs])
    assert (BEAR in t.names()) == stays


@pytest.mark.parametrize(("yes", "held", "life"), [(True, 0, 17), (False, 1, 20)])
def test_unless_that_player_pays(yes: bool, held: int, life: int) -> None:
    t = Chooser(["Sivriss, Nightmare Speaker", BEAR], [], library={GIANT: 10})
    t.activate("Sivriss, Nightmare Speaker", yes=yes)
    assert t.life() == (20, life) and hand(t, 0) == held
    assert t.names("graveyard") == sorted([BEAR] + ([] if held else [GIANT]))


def test_a_storm() -> None:
    t = Chooser(["Possibility Storm"], ["Shock"], library={"Plains": 1, "Lightning Bolt": 5})
    t.cast("Shock", THEM, "Lightning Bolt", THEM)
    # Shock is exiled and never happens.
    assert t.life() == (20, 17) and t.names("exile") == []
    # It is below the six cards that there were, without the one that was cast.
    assert t.names("graveyard") == ["Lightning Bolt"] and t.drawn() == 40 - 6


@pytest.mark.parametrize(("many", "dragon"), [(4, True), (3, False)])
def test_four_more_of_them(many: int, dragon: bool) -> None:
    name = "Dragon's Approach"
    t = Chooser([], [name], graveyard=[name] * many, library={"Shivan Dragon": 3})
    t.cast(name, *(["Shivan Dragon"] if dragon else []))
    assert t.life() == (20, 17) and t.names() == (["Shivan Dragon"] if dragon else [])
    assert len(t.cards("graveyard")) == (0 if dragon else 4)


# ---- Creatures ----


def test_creatures_as_tough_as_each_other() -> None:
    t = Chooser([BEAR], ["V.A.T.S."], [BEAR, GIANT, "Grizzly Bears"])
    t.cast("V.A.T.S.", BEAR, BEAR, "Grizzly Bears")
    assert t.names() == [] and t.names(player=1) == [GIANT]


def test_all_of_the_power_that_was_exiled() -> None:
    t = Chooser([BEAR, GIANT], ["Oversimplify"], [ANGEL])
    t.cast("Oversimplify")
    [mine], [theirs] = [[c for c in t.cards(player=p) if c.power is not None] for p in (0, 1)]
    assert (mine.power, theirs.power) == (5, 4) and len(t.cards("exile")) == 2


def test_oozes_in_two_zones() -> None:
    name = "Slime Against Humanity"
    t = Chooser([], [name], graveyard=[name, "Scavenging Ooze", BEAR])
    t.cast(name)
    # It is still a spell itself.
    [ooze] = [c for c in t.cards() if c.power is not None]
    assert (ooze.power, ooze.toughness) == (4, 4)


@pytest.mark.parametrize("energy", [0, 1])
def test_some_of_those_tapped_are_stunned(energy: int) -> None:
    more = ["Aether Hub"] * energy
    t = Chooser([], [*more, "Suppression Ray"], [BEAR, GIANT])
    if energy:
        t.land("Aether Hub")
    t.cast("Suppression Ray", THEM, *([1, GIANT] if energy else []))
    assert t.the(BEAR).tapped and t.the(GIANT).tapped
    assert dict(t.the(GIANT).counters).get("stun", 0) == energy
    assert not dict(t.the(BEAR).counters)


def test_its_controller_chooses_what_to_trade() -> None:
    t = Chooser(["Confusion in the Ranks"], [BEAR], [GIANT, "Ornithopter"])
    t.cast(BEAR, GIANT)
    assert GIANT in t.names() and BEAR in t.names(player=1)
    t = Chooser(["Confusion in the Ranks"], [BEAR], [])
    t.cast(BEAR)
    assert BEAR in t.names()


def test_two_victims_and_a_coin() -> None:
    seen = set()
    for seed in range(1, 12):
        t = Chooser(["Mogg Assassin"], [], [GIANT], seed=seed)
        t.activate("Mogg Assassin", GIANT, "Mogg Assassin")
        seen.add((tuple(t.names()), tuple(t.names(player=1))))
    assert seen == {((), (GIANT,)), (("Mogg Assassin",), ())}


def test_a_kind_that_it_lacks() -> None:
    seen = set()
    for seed in range(1, 25):
        t = Chooser(["Crystalline Giant"], [], seed=seed)
        # Theirs is the turn between.
        for step in ("End", "Upkeep", "End", "Upkeep", "End"):
            t.to(step)
        kinds = dict(t.the("Crystalline Giant").counters)
        assert len(kinds) == 2 and set(kinds.values()) == {1}
        seen |= set(kinds)
    assert len(seen) >= 8


def test_the_same_mana_value() -> None:
    t = Chooser([BEAR, ELF], ["Mists of Lórien"], [BEAR, GIANT])
    t.cast("Mists of Lórien", BEAR)
    assert (t.names(), t.names(player=1)) == ([ELF], [GIANT]) and hand(t) == 1


def test_smoke_for_some() -> None:
    t = Chooser([], ["Smoke Spirits' Aid", "Shock"], [BEAR, GIANT])
    t.cast("Smoke Spirits' Aid", 2, BEAR, GIANT)
    assert t.names().count("Smoke Blessing") == 2
    t.cast("Shock", BEAR)
    assert t.life() == (20, 19) and t.names() == ["Smoke Blessing", "Treasure Token"]


# ---- What else is chosen ----


def test_a_card_and_all_of_its_name() -> None:
    evidence = [ANGEL, ANGEL]
    theirs = {GIANT: 3, ELF: 20}
    t = against(theirs, [BEAR], ["Deadly Cover-Up"], theirs=[GIANT], graveyard=evidence)
    t.cast("Deadly Cover-Up", kicked=True)
    assert t.names() == t.names(player=1) == []
    assert t.names("exile", 1) == [GIANT] * 4 and hand(t) == 0
    without = Chooser([BEAR], ["Deadly Cover-Up"], [GIANT], graveyard=evidence)
    without.cast("Deadly Cover-Up")
    assert without.names("graveyard", 1) == [GIANT]


def test_mana_for_a_player() -> None:
    t = Chooser(["Radiant Lotus", "Ornithopter"], [])
    t.activate("Radiant Lotus", ME, "Ornithopter", "Radiant Lotus", "Red")
    assert t.game.observe(0).players[0].mana == ("Red",) * 6


@pytest.mark.parametrize(("skipped", "drawn", "main"), [(0, 0, True), (1, 1, False)])
def test_what_is_skipped(skipped: int, drawn: int, main: bool) -> None:
    t = Chooser(["Fatespinner"], [])
    t.to("Upkeep", Mode(skipped))
    before, seen, turn = t.drawn(1), set(), t.game.observe(0).turn
    for _ in range(200):
        view = t.game.observe(0)
        if view.turn != turn or view.step == "End":
            break
        seen.add(view.step)
        d = t.game.decision
        if d and d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert t.drawn(1) - before == drawn and ("PrecombatMain" in seen) == main


# ---- Auras ----


def test_an_aura_takes_it_along() -> None:
    t = Chooser([], ["Reality Acid", "Disenchant"], [GIANT, BEAR])
    t.cast("Reality Acid", GIANT)
    t.cast("Disenchant", "Reality Acid")
    assert t.names(player=1) == [BEAR] and t.names("graveyard", 1) == [GIANT]


def test_into_its_owners_library() -> None:
    t = Chooser([], ["Watery Grasp"], [GIANT])
    t.cast("Watery Grasp", GIANT)
    t.activate("Watery Grasp")
    assert t.names(player=1) == [] and t.drawn(1) == -1


@pytest.mark.parametrize(
    ("mine", "what", "back"),
    [
        ([BEAR], "Pacifism", True),
        ([], "Pacifism", False),
        ([BEAR], "Bonesplitter", True),
        ([], "Bonesplitter", True),
    ],
)
def test_attached_to_one_of_yours(mine: list[str], what: str, back: bool) -> None:
    """An Aura that can't be attached to anything stays where it is. [CR 303.4g]"""
    t = Chooser(mine, ["One Last Job"], [GIANT], graveyard=[what])
    t.cast("One Last Job", Mode(2), what)
    assert (what in t.names()) == back
    if what == "Bonesplitter" and mine:
        assert t.size(BEAR) == (4, 2)


def test_who_saddled_it_comes_twice() -> None:
    t = Chooser(["Calamity, Galloping Inferno", GIANT])
    t.activate("Calamity, Galloping Inferno")
    t.attack("Calamity, Galloping Inferno")
    assert t.names().count(GIANT) == 3
    assert t.life() == (20, 20 - 4 - 3 - 3)
    t.to("Upkeep")
    assert t.names().count(GIANT) == 1


# ---- Friends and foes ----


@pytest.mark.parametrize(("side", "mine"), [(0, 3), (1, 2)])
def test_a_new_hand_or_damage(side: int, mine: int) -> None:
    t = Chooser([], ["Khorvath's Fury", BEAR, BEAR])
    t.cast("Khorvath's Fury", Mode(side), Mode(0))
    # They had no cards, and draw one.
    assert hand(t) == 1
    assert (hand(t, 0), t.life()[0]) == (mine, 18 if side else 20)


def test_a_copy_for_a_friend() -> None:
    t = Chooser([BEAR], ["Zndrsplt's Judgment"], [GIANT, ELF])
    t.cast("Zndrsplt's Judgment", Mode(0), Mode(1), BEAR, GIANT)
    assert t.names() == [BEAR, BEAR] and t.names(player=1) == [ELF]


def test_the_rest_are_tapped() -> None:
    t = Chooser([BEAR], ["Regna's Sanction"], [GIANT, ELF])
    t.cast("Regna's Sanction", Mode(0), Mode(1), GIANT)
    assert t.size(BEAR) == (3, 3) and t.the(ELF).tapped and not t.the(GIANT).tapped
