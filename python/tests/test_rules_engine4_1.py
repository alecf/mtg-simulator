"""Cards that look back at how turns began, at who has lost and at the last combat, and costs that
involve other players, played by three.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import json
from typing import Any

from test_rules_by_three_directions import WHO, Trio

import mtg_sim
from mtg_playtest import script
from mtg_playtest.decks import Imported
from mtg_playtest.session import Session
from mtg_sim import _native


def on(t: Trio, player: str, step: str, *picks: str) -> None:
    """On to this step of the next turn of this player, or of this one."""
    left = list(picks)
    while (v := t.view())["active"] != WHO.index(player) or v["step"] != step or v["stack"]:
        t.passes() if t.decision()["reason"] == "Priority" else t.answer(left)
    assert not left, f"{t.asked}"


def may_attack(t: Trio, name: str) -> list[str]:
    """Whom this creature may attack alone, and "nobody" if it may stay at home."""
    t.attackers()
    d, it = json.dumps(t.decision()), t.the(name)["id"]
    ways: dict[str, list[Any]] = {"nobody": []} | {
        w: [[it, {"Player": WHO.index(w)}]] for w in WHO[1:]
    }
    return [w for w, pairs in ways.items() if _native.allows(d, json.dumps({"Attack": pairs}))]


def test_rampant_frogantua() -> None:
    """Ten more for each player who has lost."""
    t = Trio("Rampant Frogantua", "", "", hand="Blaze", lands="25 Mountain")
    assert t.size("Rampant Frogantua") == "3/3"
    t.act("me", "cast", "Blaze", "20", "left")
    assert t.size("Rampant Frogantua") == "13/13"


def test_sengir_the_dark_baron() -> None:
    """What the player who lost had as the turn began, not as they lost."""
    t = Trio("Sengir, the Dark Baron", "", "", hand="Blaze; Lightning Bolt", lands="25 Mountain")
    t.act("me", "cast", "Lightning Bolt", "left")
    t.act("me", "cast", "Blaze", "17", "left")
    assert t.life()[0] == 40
    assert t.life()[2] == 20


def test_territorial_hellkite() -> None:
    """One opponent, then the other, then the first one again. It has to attack."""
    t = Trio("Territorial Hellkite", "", "")
    [first] = may_attack(t, "Territorial Hellkite")
    t.attack_with(("Territorial Hellkite", first))
    second = "left" if first == "right" else "right"
    for whom in (second, first):
        on(t, "left", "Upkeep")
        on(t, "me", "BeginCombat")
        assert may_attack(t, "Territorial Hellkite") == [whom]
        t.attack_with(("Territorial Hellkite", whom))
    assert (t.life()[WHO.index(first)], t.life()[WHO.index(second)]) == (8, 14)


def test_keen_eared_sentry() -> None:
    """An opponent ventures once each turn; its controller as often as they like."""
    for board, room in (("Keen-Eared Sentry", 1), ("", 2)):
        t = Trio("", board, "", hand="2 Veteran Dungeoneer", lands="8 Plains")
        t.act("me", "cast", "Veteran Dungeoneer", "Lost Mine of Phandelver")
        t.act("me", "cast", "Veteran Dungeoneer")
        entered = [a for a in t.asked if a in ("me Dungeon", "me Room")]
        assert len(entered) == room, t.asked


def test_genesis_of_the_daleks() -> None:
    """Both opponents lose life, whoever faced the choice."""
    t = Trio("Genesis of the Daleks (lore 2); Hill Giant", "", "Memnite", active=2, step="End")
    on(t, "me", "PrecombatMain")
    assert t.board("me").count("Dalek") == 3
    on(t, "left", "Upkeep")
    on(t, "me", "PrecombatMain", "left", "mode 1")
    assert "Dalek" not in t.board("me")
    assert t.life() == [20, 11, 11]


def test_mana_cache() -> None:
    """Whoever's turn it is, and nobody else. One counter for each land they left untapped."""
    t = Trio("Mana Cache", "", "", lands="2 Mountain", step="PostcombatMain")
    on(t, "left", "PrecombatMain")
    assert t.the("Mana Cache")["counters"] == {"charge": 2}
    t.turn_to(1)
    assert t.options(1, "activate", "Mana Cache")
    t.turn_to(2)
    assert not t.options(2, "activate", "Mana Cache")


def test_varchilds_war_riders() -> None:
    """The tokens can go to different opponents. [CR 702.24a]"""
    t = Trio("Varchild's War-Riders (age 1)", "", "", active=2, step="End")
    on(t, "me", "PrecombatMain", "yes", "left", "right")
    assert (t.board("left"), t.board("right")) == (["Survivor"], ["Survivor"])


def test_herald_of_leshrac() -> None:
    """Each land goes back to its owner, also one that somebody else took."""
    t = Trio(
        "Herald of Leshrac (age 1)",
        "Strip Mine",
        "Maze of Ith",
        hand="Murder",
        active=2,
        step="End",
    )
    on(t, "me", "PrecombatMain", "yes", "Strip Mine", "Maze of Ith")
    assert t.board("me") == ["Herald of Leshrac", "Maze of Ith", "Strip Mine"]
    t.act("me", "cast", "Murder", "Herald of Leshrac")
    assert (t.board("left"), t.board("right")) == (["Strip Mine"], ["Maze of Ith"])


def test_karplusan_minotaur() -> None:
    """I choose which opponent chooses the target, for each coin that I lose. [CR 601.2c]"""
    t = Trio("Karplusan Minotaur (age 7)", "", "", active=2, step="End")
    on(t, "me", "PrecombatMain", "yes")
    lost = sum(a.endswith("Targets") and not a.startswith("me") for a in t.asked)
    won = sum(a == "me Targets" for a in t.asked)
    assert lost + won == 8, t.asked


def test_avenge() -> None:
    """One of them attacked me in their last turn, though somebody else had a turn since."""
    for whom in ("me", "right"):
        t = Trio("", "Memnite", "", hand="Avenge", lands="4 Plains", active=1, step="BeginCombat")
        t.attack_with(("Memnite", whom))
        on(t, "right", "Upkeep")
        on(t, "me", "PrecombatMain")
        assert bool(t.options(0, "cast", "Avenge")) == (whom == "me")


class WithLosers(Trio):
    """A game of four in which so many of the last players lose at once."""

    def __init__(self, mine: str, left: str, hand: str, lost: int) -> None:
        self.asked, self.lines = [], []
        sides = [
            mtg_sim.Side(
                [*(["Mountain"] * 4 if p == 0 else []), *script.permanents(board, {})],
                hand=script.listed(hand) if p == 0 else [],
                library={"Wastes": 30},
                life=0 if p >= 4 - lost else 20,
            )
            for p, board in enumerate((mine, left, "", ""))
        ]
        position = mtg_sim.Position(sides, step="PrecombatMain", ordered=True)
        self.session = Session(
            Imported(), ("human",) * 4, seed=1, position=position, stop_always=True, ask_all=True
        )


def test_hot_pursuit() -> None:
    """Only once two have lost: what is goaded or suspected, untapped and with haste."""
    for lost in (1, 2):
        t = WithLosers("", "Hill Giant (tapped); Memnite", "Hot Pursuit", lost)
        t.act("me", "cast", "Hot Pursuit", "Hill Giant")
        on(t, "me", "BeginCombat")
        assert ("Hill Giant" in t.board("me")) == (lost == 2)
        assert "Memnite" in t.board("left")
        if lost == 2:
            assert not t.the("Hill Giant")["tapped"]
            t.attack_with(("Hill Giant", "left"))
            assert t.life()[1] == 17
