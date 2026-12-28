"""Cards about libraries, graveyards and exile that speak of each player, played by three.

What is expected here was written from the texts and the rules, not from the definitions.
"""

from typing import Any

from test_rules_by_three_directions import LANDS, Trio

import mtg_sim
from mtg_playtest import script
from mtg_playtest.decks import Imported
from mtg_playtest.session import Session


class Three(Trio):
    """The same game, with what each of them has in hand, graveyard and library."""

    def __init__(
        self, mine: str, step: Any = "PrecombatMain", seed: int = 1, **more: tuple[str, str, str]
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
            Imported(),
            ("human",) * 3,
            seed=seed,
            position=position,
            stop_always=True,
            ask_all=True,
        )

    def cards_in(self, zone: str) -> list[list[str]]:
        return [sorted(script.name_of(o) for o in self.zone(p, zone)) for p in range(3)]

    def speeds(self) -> list[int | None]:
        return [p["speed"] for p in self.view()["players"]]


def test_share_the_spoils() -> None:
    """Each player plays one card in their own turn, and exiles another for it. [CR 601.3]"""
    libraries = ("Shock; Memnite", "Ornithopter; Opt", "Hill Giant; Island")
    t = Three("", hand=("Share the Spoils", "", ""), library=libraries)
    t.act("me", "cast", "Share the Spoils")
    assert t.cards_in("exile") == [["Shock"], ["Ornithopter"], ["Hill Giant"]]
    t.until("End")
    t.until("PrecombatMain")
    t.act("left", "cast", "Hill Giant")
    assert t.board("left") == ["Hill Giant"]
    assert t.cards_in("exile") == [["Shock"], ["Ornithopter", "Wastes"], []]
    assert t.cards_in("hand")[1] == ["Opt"]


def test_lightstall_inquisitor() -> None:
    """All of them choose before anything is exiled, and each may play only their own.
    [CR 101.4]"""
    t = Three("", hand=("Lightstall Inquisitor", "Memnite; Shock", "Forest"))
    t.act("me", "cast", "Lightstall Inquisitor", "Memnite")
    assert t.cards_in("exile") == [[], ["Memnite"], ["Forest"]]
    assert t.cards_in("hand") == [[], ["Shock"], []]


def test_assimilate_the_wounded() -> None:
    """One target for each opponent. [CR 601.2c]"""
    boards = ("", "Memnite; Ornithopter", "Memnite")
    t = Three("", board=boards, hand=("Assimilate the Wounded; Pyroclasm", "", ""))
    t.act("me", "cast", "Pyroclasm")
    left = "Memnite"
    t.act("me", "cast", "Assimilate the Wounded", left, "Memnite")
    assert t.board("me") == ["Memnite", "Memnite"]


def test_aeon_engine() -> None:
    """[CR 103.8, 500.1]"""
    t = Three("Aeon Engine")
    t.act("me", "activate", "Aeon Engine")
    t.until("End")
    t.until("Upkeep")
    assert t.view()["active"] == 2


def test_shah_of_naar_isle() -> None:
    """Each opponent draws up to three. [CR 702.30a]"""
    t = Three("", hand=("Shah of Naar Isle", "", ""))
    t.act("me", "cast", "Shah of Naar Isle")
    for picks in ((), (), ("yes", "2", "0")):
        t.until("End")
        t.until("Upkeep", *picks)
    assert [len(h) for h in t.cards_in("hand")][1:] == [3, 1]


def test_shared_fate() -> None:
    """Each may play what they exiled themselves, whoever controls the enchantment.
    [CR 614.1a]"""
    libraries = ("Ornithopter", "Memnite", "Shock")
    t = Three("Shared Fate", hand=("Opt", "", ""), library=libraries)
    t.act("me", "cast", "Opt", "none", "left")
    assert t.cards_in("hand") == [[], [], []]
    t.act("me", "cast", "Memnite")
    assert t.board("me") == ["Memnite", "Shared Fate"]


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


def test_spikeshell_harrier() -> None:
    """Only the speed of who is faster than each of the others. [CR 702.179f]"""
    for mine, speeds in (("", [None, 1, None]), ("Shock", [2, 2, None])):
        boards = ("Burnout Bashtronaut" if mine else "", "Burnout Bashtronaut", "")
        t = Three("", board=boards, hand=(f"Spikeshell Harrier; {mine}".strip("; "), "Shock", ""))
        if mine:
            t.act("me", "cast", "Shock", "right")
        t.until("End")
        t.until("PrecombatMain")
        t.act("left", "cast", "Shock", "right")
        for _ in range(2):
            t.until("End")
            t.until("PrecombatMain")
        assert t.speeds()[1] == 2
        t.act("me", "cast", "Spikeshell Harrier")
        assert t.speeds() == speeds
