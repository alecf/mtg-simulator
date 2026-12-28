"""Cards about libraries, graveyards and exile that speak of each player, played by three.

What is expected here was written from the texts and the rules, not from the definitions.
"""

from typing import Any

from test_rules_tail_three_players import LANDS, Trio

import mtg_sim
from mtg_playtest import script
from mtg_playtest.decks import Imported
from mtg_playtest.session import Session


class Three(Trio):
    """The same game, with what each of them has in hand, graveyard and library."""

    def __init__(
        self, mine: str, step: Any = "PrecombatMain", **more: tuple[str, str, str]
    ) -> None:
        self.asked, self.lines = [], []
        known: dict[str, mtg_sim.Permanent] = {}
        three = [{k: v[p] for k, v in more.items()} for p in range(3)]
        sides = [
            mtg_sim.Side(
                [*LANDS, *script.permanents(m.get("board", ""), known)],
                hand=script.listed(m.get("hand", "")),
                graveyard=script.listed(m.get("graveyard", "")),
                library=script._Ordered([*script.listed(m.get("library", "")), *["Wastes"] * 30]),
            )
            for m in ({"board": mine, **three[0]}, three[1], three[2])
        ]
        position = mtg_sim.Position(sides, active=0, step=step, ordered=True)
        self.session = Session(
            Imported(), ("human",) * 3, seed=1, position=position, stop_always=True, ask_all=True
        )

    def cards_in(self, zone: str) -> list[list[str]]:
        return [sorted(script.name_of(o) for o in self.zone(p, zone)) for p in range(3)]


def test_assimilate_the_wounded() -> None:
    """One target for each opponent. [CR 601.2c]"""
    boards = ("", "Memnite; Ornithopter", "Memnite")
    t = Three("", board=boards, hand=("Assimilate the Wounded; Pyroclasm", "", ""))
    t.act("me", "cast", "Pyroclasm")
    left = "Memnite"
    t.act("me", "cast", "Assimilate the Wounded", left, "Memnite")
    assert t.board("me") == ["Memnite", "Memnite"]


def test_galactus_attacks_the_one_with_the_most_life() -> None:
    """[CR 508.1d]"""
    t = Three("Galactus, Devourer of Worlds; Prodigal Pyromancer")
    t.act("me", "activate", "Prodigal Pyromancer", "left")
    t.attack_with(("Galactus, Devourer of Worlds", "right"))
    assert t.life()[:2] == [20, 19] and t.life()[2] < 20


def test_conundrum_sphinx() -> None:
    """Everybody names a card before anything is revealed. [CR 101.4]"""
    t = Three("Conundrum Sphinx", library=("Shock", "Opt", "Memnite"))
    t.attack_with(("Conundrum Sphinx", "left"), picks=("Shock", "Shock", "Memnite"))
    assert t.cards_in("hand") == [["Shock"], [], ["Memnite"]]
