"""Cards that say who may be attacked, who decides for whom and who creates tokens, played by three.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import json

import pytest
from test_rules_by_three_directions import WHO, Trio
from test_rules_engine4_1 import on

from mtg_playtest import script


def attack(t: Trio, *pairs: tuple[str, str]) -> None:
    """Declare these attackers, and stay in that step."""
    t.attackers()
    wanted = [[t.the(a)["id"], {"Player": WHO.index(b)}] for a, b in pairs]
    t.answer_exactly({"Attack": wanted}, "attack like that")


def block(t: Trio, *pairs: tuple[str, str]) -> str:
    """Declare these blocks of one player, and stay in that step. Who did it."""
    whose = {t.the(b)["controller"] for b, _ in pairs}
    while (d := t.decision())["reason"] != "Blockers" or not whose <= {d["player"]}:
        t.passes() if t.decision()["reason"] == "Priority" else t.answer([])
    who = WHO[t.decision()["decider"]]
    wanted = [[t.the(b)["id"], t.the(a)["id"]] for b, a in pairs]
    t.answer_exactly({"Block": wanted}, "block like that")
    return who


def whom(t: Trio) -> dict[str, str]:
    """Which player each attacker attacks now."""
    found = json.loads(t.game.save())["turn"]["attackers"]
    cards = t.cards(0)
    return {script.name_of(cards[a["obj"]]): WHO[a["target"]["Player"]] for a in found}


def test_frenzied_saddlebrute() -> None:
    """Creatures that have just come may attack its controller's opponents, not its controller."""
    t = Trio("Hill Giant (sick)", "Frenzied Saddlebrute", "")
    assert t.attackers() == {("Hill Giant", "right")}
    t = Trio("Hill Giant (sick); Frenzied Saddlebrute (sick)", "", "")
    both = {(a, w) for a in ("Hill Giant", "Frenzied Saddlebrute") for w in ("left", "right")}
    assert t.attackers() == both


def test_cruel_entertainment() -> None:
    """Each decides in the other one's next turn, and only in that one."""
    t = Trio("", "", "", hand="Cruel Entertainment", lands="7 Swamp")
    t.act("me", "cast", "Cruel Entertainment", "left", "right")
    for turn, who in (("left", "right"), ("right", "left"), ("me", "me"), ("left", "left")):
        on(t, turn, "PrecombatMain")
        d = t.decision()
        assert (WHO[d["player"]], WHO[d["decider"]]) == (turn, who)


def test_portal_manipulator() -> None:
    """Any number of attackers that the player's opponents control, not the player's own."""
    t = Trio("", "Hill Giant; Memnite; Gray Ogre", "", hand="Portal Manipulator", active=1)
    attack(t, ("Hill Giant", "me"), ("Memnite", "right"), ("Gray Ogre", "me"))
    t.act("me", "cast", "Portal Manipulator", "right", "Hill Giant", "Memnite", "none")
    assert whom(t) == {"Hill Giant": "right", "Memnite": "right", "Gray Ogre": "me"}
    t.until("PostcombatMain")
    assert t.life() == [18, 20, 16]
    t = Trio("", "Hill Giant", "", hand="Portal Manipulator", active=1)
    attack(t, ("Hill Giant", "me"))
    t.act("me", "cast", "Portal Manipulator", "left")
    assert whom(t) == {"Hill Giant": "me"}


def test_capricopian() -> None:
    """Only the player it attacks, who can send it to somebody else, but not to its controller."""
    t = Trio("Capricopian (+1/+1 2)", "", "")
    attack(t, ("Capricopian", "left"))
    for p, may in enumerate((False, True, False)):
        t.turn_to(p)
        assert bool(t.options(p, "activate", "Capricopian")) == may
    t = Trio("Capricopian (+1/+1 2)", "", "")
    attack(t, ("Capricopian", "left"))
    t.act("left", "activate", "Capricopian", "yes", "right")
    assert whom(t) == {"Capricopian": "right"}
    t.act("right", "activate", "Capricopian", "yes", "right")
    assert (whom(t), t.size("Capricopian")) == ({"Capricopian": "right"}, "4/4")
    t.until("PostcombatMain")
    assert t.life() == [20, 20, 16]


@pytest.mark.parametrize(
    ("then", "life"),
    [
        # It blocks another one, or the same one again, but none that attacks another player.
        # [CR 509.1a, 608.2d]
        ("Gray Ogre", [17, 20, 19]),
        ("Hill Giant", [18, 20, 19]),
    ],
)
def test_balduvian_warlord(then: str, life: list[int]) -> None:
    t = Trio("Balduvian Warlord; Wall of Stone", "Hill Giant; Gray Ogre; Memnite", "", active=1)
    attack(t, ("Hill Giant", "me"), ("Gray Ogre", "me"), ("Memnite", "right"))
    assert block(t, ("Wall of Stone", "Hill Giant")) == "me"
    t.act("me", "activate", "Balduvian Warlord", "Wall of Stone", then)
    t.until("PostcombatMain")
    assert t.life() == life


def test_balduvian_warlord_and_who_is_attacked() -> None:
    """Memnite attacks another player, so the wall can't block it. [CR 509.1a, 608.2d]"""
    t = Trio("Balduvian Warlord; Wall of Stone", "Hill Giant; Memnite", "", active=1)
    attack(t, ("Hill Giant", "me"), ("Memnite", "right"))
    block(t, ("Wall of Stone", "Hill Giant"))
    with pytest.raises(AssertionError):
        t.act("me", "activate", "Balduvian Warlord", "Wall of Stone", "Memnite")


def test_balduvian_warlord_with_two_blockers() -> None:
    """What another creature has blocked too stays blocked."""
    mine = "Balduvian Warlord; Wall of Stone; Ornithopter"
    t = Trio(mine, "Hill Giant; Gray Ogre", "", active=1)
    attack(t, ("Hill Giant", "me"), ("Gray Ogre", "me"))
    block(t, ("Wall of Stone", "Hill Giant"), ("Ornithopter", "Hill Giant"))
    t.act("me", "activate", "Balduvian Warlord", "Wall of Stone", "Gray Ogre")
    t.until("PostcombatMain")
    assert t.life() == [20, 20, 20]


def test_false_orders() -> None:
    """A creature of a player who is attacked, whether it blocks or not, and only after blocks."""
    t = Trio("Hill Giant; Gray Ogre", "Wall of Stone; Memnite", "", hand="False Orders")
    attack(t, ("Hill Giant", "left"), ("Gray Ogre", "left"))
    assert not t.options(0, "cast", "False Orders")
    block(t, ("Wall of Stone", "Hill Giant"))
    t.act("me", "cast", "False Orders", "Wall of Stone", "no")
    t.until("PostcombatMain")
    assert t.life() == [20, 15, 20]
    t = Trio("Hill Giant; Gray Ogre", "Wall of Stone; Memnite", "", hand="False Orders")
    attack(t, ("Hill Giant", "left"), ("Gray Ogre", "left"))
    block(t)
    t.act("me", "cast", "False Orders", "Memnite", "yes", "Hill Giant")
    t.until("PostcombatMain")
    assert t.life() == [20, 18, 20]
    assert t.board("left") == ["Wall of Stone"]


def test_invasion_plans() -> None:
    """The attacking player arranges the blocks of both, and every creature has to block."""
    t = Trio("Hill Giant; Memnite", "Invasion Plans; Gray Ogre", "Wall of Stone")
    attack(t, ("Hill Giant", "left"), ("Memnite", "right"))
    with pytest.raises(script.Wrong):
        block(t)
    assert block(t, ("Gray Ogre", "Hill Giant")) == "me"
    assert block(t, ("Wall of Stone", "Memnite")) == "me"


@pytest.mark.parametrize(("whose", "by"), [(1, "left"), (2, "me")])
def test_defensive_formation(whose: int, by: str) -> None:
    """Only the damage of what attacks its controller, and freely among the blockers."""
    boards = ["Craw Wurm", "Memnite; Ornithopter; Hill Giant", ""]
    boards[whose] = "; ".join(b for b in (boards[whose], "Defensive Formation") if b)
    t = Trio(*boards)
    attack(t, ("Craw Wurm", "left"))
    block(t, *((b, "Craw Wurm") for b in ("Memnite", "Ornithopter", "Hill Giant")))
    while t.decision()["reason"] != "CombatDamage":
        t.passes()
    assert WHO[t.decision()["decider"]] == by
    t.answer(["0 to Memnite", "6 to Ornithopter"])
    t.until("PostcombatMain")
    assert t.board("left")[-2:] == ["Hill Giant", "Memnite"]


def test_plague_of_vermin() -> None:
    """Whoever declined may pay in the next round, until a whole round goes by."""
    t = Trio("", "", "", hand="Plague of Vermin")
    t.act("me", "cast", "Plague of Vermin", "0", "2", "0", "1", "0", "4", "0", "0", "0")
    assert t.life() == [19, 18, 16]
    assert [len(t.board(p)) for p in WHO] == [1, 2, 4]


def test_risky_move() -> None:
    """Whoever has their upkeep gets it, and then the coin decides about the creature."""
    t = Trio("Risky Move; Hill Giant", "Gray Ogre", "Memnite")
    on(t, "left", "Upkeep", "Gray Ogre", "right")
    assert "Risky Move" in t.board("left")
    assert ("Gray Ogre" in t.board("left")) != ("Gray Ogre" in t.board("right"))


def test_masako_the_humorless() -> None:
    """Tapped creatures of its controller, and nobody else's."""
    mine = "Masako the Humorless; Hill Giant (tapped)"
    t = Trio(mine, "Memnite; Ornithopter", "Gray Ogre (tapped)", active=1)
    attack(t, ("Memnite", "me"), ("Ornithopter", "right"))
    assert block(t, ("Hill Giant", "Memnite")) == "me"
    t.until("PostcombatMain")
    assert t.life() == [20, 20, 20]
    assert t.board("left") == ["Ornithopter"]


def test_booby_trap() -> None:
    """Only the chosen opponent's cards are shown."""
    t = Trio("", "", "", hand="Booby Trap", lands="6 Wastes")
    t.act("me", "cast", "Booby Trap", "right", "Lightning Bolt")
    assert "Booby Trap" in t.board("me")
    on(t, "right", "PrecombatMain")
    hands = [t.view(0)["players"][p]["hand"] for p in (1, 2)]
    assert ["Wastes" in json.dumps(h) for h in hands] == [False, True]


def test_liege_of_the_hollows() -> None:
    """Each player pays on their own, and each has as many as they paid."""
    t = Trio("Liege of the Hollows", "", "", hand="Murder")
    t.act("me", "cast", "Murder", "Liege of the Hollows", "1", "0", "3")
    assert [len(t.board(p)) for p in WHO] == [1, 0, 3]
