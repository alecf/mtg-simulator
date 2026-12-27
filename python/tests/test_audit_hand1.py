"""What an audit of cards written by hand found: played, with what the Oracle text and the rules
say should happen."""

from typing import Any

import pytest

from mtg_playtest import script
from mtg_sim import Game, Position, Side
from mtg_sim import types as T


def play(lines: str) -> None:
    (test,) = script.tests_in(f"- a test\n{lines}")
    assert script.run(test) is None


# ---- Three players ----


class Three:
    """The first of three players has these cards, and each has a board."""

    def __init__(
        self, *boards: list[Any], hand: list[str], active: int = 0, lands: int = 9
    ) -> None:
        basics = (["Plains", "Swamp", "Mountain"] * 3)[:lands]
        sides = [Side([*basics, *b], library={"Wastes": 9}) for b in boards]
        sides[0] = Side([*basics, *boards[0]], hand=hand, library={"Wastes": 9})
        position = Position(sides, active=active, step="PrecombatMain", turn=4)
        self.game = Game(position, auto_forced=False, check_invariants=True)

    def names(self, player: int) -> list[str]:
        lands = ("Plains", "Swamp", "Mountain")
        seen = self.game.observe(0).battlefield
        return sorted(
            c.name.removesuffix(" Token")
            for c in seen
            if c.controller == player and c.name not in lands
        )

    def life(self) -> list[int]:
        return [p.life for p in self.game.observe(0).players]

    def untapped(self) -> int:
        seen = self.game.observe(0).battlefield
        lands = ("Plains", "Swamp", "Mountain")
        return sum(c.controller == 0 and c.name in lands and not c.tapped for c in seen)

    def do(self, kind: type, nth: int = 0) -> None:
        """This action, and all that comes of it. Whoever may do something does."""
        d = self.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        found = [i for i, o in enumerate(d.kind.options) if isinstance(o, kind)]
        self.game.submit(T.Choose(found[nth]))
        self.settle()

    def settle(self, yes: bool = True) -> None:
        while (d := self.game.decision) and (d.reason != "Priority" or self.game.observe(0).stack):
            if d.reason == "Priority":
                self.game.submit(T.Choose(0))
            elif isinstance(d.kind, T.AskYesNo):
                self.game.submit(T.YesNo(yes))
            elif isinstance(d.kind, T.SelectObjects) and d.reason == "Targets":
                self.game.submit(T.Select(tuple(d.kind.candidates[: d.kind.max])))
            else:
                self.game.submit(self.game.suggest())


@pytest.mark.parametrize("how", ["Crackling Doom", "Papalymo Totolymo"])
def test_all_sacrifice_at_once(how: str) -> None:
    """The first opponent's creature leaves together with the second's, and sees it die.
    [CR 101.4, 603.10a]"""
    theirs = [["Deathgreeter"], ["Craw Wurm", "Memnite"]]
    if how == "Crackling Doom":
        t = Three([], *theirs, hand=[how])
        t.do(T.Cast)
        assert t.life() == [20, 19, 18]
    else:
        t = Three([how], *theirs, hand=["Mind Stone"])
        t.do(T.Cast)
        assert t.life() == [21, 19, 19]
        t.do(T.Activate)
        # It is sacrificed as a cost, which Deathgreeter sees, too.
        assert t.life() == [21, 21, 19]
    assert t.names(1) == []
    assert t.names(2) == ["Memnite"]


def test_only_those_who_lost_life_sacrifice() -> None:
    t = Three(["Papalymo Totolymo"], ["Hill Giant"], ["Craw Wurm"], hand=[])
    t.do(T.Activate)
    assert (t.names(1), t.names(2)) == (["Hill Giant"], ["Craw Wurm"])


@pytest.mark.parametrize("whom", [0, 2])
def test_kazuul_when_somebody_else_is_attacked(whom: int) -> None:
    """ "If you're the defending player": not for an attack on another player. [CR 508.5a]"""
    t = Three(["Kazuul, Tyrant of the Cliffs"], ["Hill Giant"], [], hand=[], active=1)
    while (d := t.game.decision) and d.reason != "Attackers":
        t.game.submit(T.Choose(0))
    assert d and isinstance(d.kind, T.DeclareAttackers)
    [giant] = {a for a, _ in d.kind.pairs}
    t.game.submit(T.Attack({giant: T.Player(whom)}))
    t.settle(yes=False)
    assert ("Ogre" in t.names(0)) == (whom == 0)


def test_coppercoats_for_two_opponents() -> None:
    """{1}{W} more for the second target, and a Soldier for each creature of either."""
    boards: list[list[Any]] = [["Memnite"], ["Hill Giant"], ["Craw Wurm", "Memnite"]]
    t = Three(*boards, hand=["Call the Coppercoats"], lands=5)
    t.do(T.Cast)
    assert t.names(0) == ["Human Soldier"] * 3 + ["Memnite"]
    assert t.untapped() == 0


# ---- Tokens ----


def test_every_token_is_sacrificed() -> None:
    play(
        """
        me: Jaxis, the Troublemaker; Hill Giant; Anointed Procession
        me hand: Shock
        activate Jaxis, the Troublemaker
        = me count Giant 3
        to my end
        = me board Anointed Procession; Hill Giant; Jaxis, the Troublemaker
        """
    )


# ---- At once ----


def test_aetherspouts_moves_all_at_once() -> None:
    """Some on top and some on the bottom: "one or more other creatures you control leave the
    battlefield" is said once. [CR 603.2c]"""
    play(
        """
        opp: Memnite; Craw Wurm; Dour Port-Mage; Ornithopter
        me hand: Aetherspouts
        start: opp main
        opp attack Memnite; Craw Wurm; Ornithopter ...
        cast Aetherspouts -> Memnite
        = opp board Dour Port-Mage
        = opp hand Memnite
        """
    )


# ---- The spell that is cast, and not the card ----


@pytest.mark.parametrize(
    ("top", "spell", "answers", "then"),
    [
        ("Bonecrusher Giant", "Grizzly Bears", "yes; Bonecrusher Giant; opp", "= opp life 18"),
        ("Bonecrusher Giant", "Trained Armodon", "yes; Bonecrusher Giant", "= me count Giant 1"),
        # Together they have a mana value of 4, but neither half has. [CR 709.4b]
        ("Fire", "Grizzly Bears", "yes; Fire; opp", "= opp life 18"),
        ("Fire", "Phyrexian Obliterator", "yes", "= me top Fire"),
    ],
)
def test_powerbalance(top: str, spell: str, answers: str, then: str) -> None:
    """ "Cast that card without paying its mana cost if the resulting spell has the same mana value":
    an adventure or half of a card has its own. [CR 709.3, 709.3b, 716.3b]"""
    play(
        f"""
        me: Powerbalance
        me library: {top}; Shock
        start: opp main
        opp hand: {spell}
        opp cast {spell} -> {answers}
        {then}
        """
    )


@pytest.mark.parametrize(
    "lines",
    [
        """
        me: Chandra, Heart of Fire (loyalty 9)
        me library: Spikefield Hazard; Shock
        activate Chandra, Heart of Fire #3 -> Spikefield Hazard; Shock
        """,
        """
        me hand: Dire Fleet Daredevil
        opp graveyard: Spikefield Hazard
        cast Dire Fleet Daredevil -> Spikefield Hazard
        """,
        """
        me: Codie, Vociferous Codex
        me hand: Divination
        me library: Spikefield Hazard
        activate Codie, Vociferous Codex
        cast Divination
        """,
        """
        me hand: Gale's Redirection
        opp hand: Spikefield Hazard
        start: opp main
        opp cast Spikefield Hazard -> me ...
        cast Gale's Redirection -> Spikefield Hazard
        to my main
        """,
    ],
)
def test_a_land_is_not_cast(lines: str) -> None:
    """The back of Spikefield Hazard is a land, which could only be played. [CR 712.8b, 712.9]"""
    play(f"{lines}\n= me can cast Spikefield Hazard\n= me cant play Spikefield Hazard")


def test_the_adventure_of_a_land() -> None:
    """Overture is a sorcery spell, though its card is a land. [CR 716.3a]"""
    play(
        """
        me: Ashiok, Nightmare Muse (loyalty 7)
        opp exile: Jidoor, Aristocratic Capital; Island
        activate Ashiok, Nightmare Muse #3 -> Jidoor, Aristocratic Capital; opp
        = opp library 15
        """
    )
    play(
        """
        me: Tasha, the Witch Queen (loyalty 4)
        opp exile: Jidoor, Aristocratic Capital
        activate Tasha, the Witch Queen #2
        = opp library 30
        """
    )
