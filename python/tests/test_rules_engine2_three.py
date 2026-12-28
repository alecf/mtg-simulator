"""Cards about each player, an opponent or that player, played by three.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest
from several_players import Several, side

from mtg_playtest import script


def can_cast(t: Several, who: int, name: str) -> bool:
    """Whether they can as soon as they have priority, before anything has resolved."""
    before = len(t.view()["stack"])
    while t.decision()["decider"] != who:
        t.passes()
    assert t.decision()["reason"] == "Priority" and len(t.view()["stack"]) == before
    return bool(t.options(who, "cast", name))


def test_o_kagachi() -> None:
    """Only somebody who attacked its controller, and in the last turn that they had."""
    big = side("O-Kagachi, Vengeful Kami")
    for whom, exiled in (("p0", ["Hill Giant"]), ("p2", [])):
        t = Several(big, side("Hill Giant"), side("Gray Ogre"), active=1)
        t.attacks({"Hill Giant": whom})
        t.until("upkeep", active=0)
        t.attacks({"O-Kagachi, Vengeful Kami": "p1"}, *exiled)
        assert t.names("exile", 1) == exiled
    # The other one didn't attack.
    t = Several(big, side("Hill Giant"), side("Gray Ogre"), active=1)
    t.attacks({"Hill Giant": "p0"})
    t.until("upkeep", active=0)
    t.attacks({"O-Kagachi, Vengeful Kami": "p2"})
    assert t.names("board", 2) == ["Gray Ogre"]


def test_haunting_wind() -> None:
    """The one who controls the artifact, whoever that is."""
    t = Several(side("Haunting Wind; Sol Ring"), side("Icy Manipulator"), side("Mind Stone"))
    t.activate("Icy Manipulator", "Mind Stone", by=1)
    assert t.life() == [20, 19, 19]


def test_powerleech() -> None:
    """Those of any opponent, and not its controller's own."""
    t = Several(
        side("Powerleech; Chromatic Star"), side("Nevinyrral's Disk"), side("Icy Manipulator")
    )
    t.activate("Nevinyrral's Disk", by=1, hold=True)
    t.resolve()
    assert t.life()[0] == 21
    t = Several(side("Powerleech; Icy Manipulator"), side("Hill Giant"), side("Icy Manipulator"))
    t.activate("Icy Manipulator", "Hill Giant", by=2)
    assert t.life()[0] == 21


def test_mana_maze() -> None:
    """Nobody can, whoever has cast the last spell."""
    t = Several(
        side("Mana Maze", hand="Opt"), side(hand="Shock; Opt"), side(hand="Counterspell; Shock")
    )
    t.cast("Opt", by=0, hold=True)
    assert not can_cast(t, 1, "Opt") and can_cast(t, 1, "Shock")
    assert not can_cast(t, 2, "Counterspell") and can_cast(t, 2, "Shock")
    t.cast("Shock", "p2", by=2)
    assert t.life() == [20, 20, 18]


def test_draugr_necromancer() -> None:
    """What any opponent has lost, and nobody else may cast it."""
    t = Several(side("Draugr Necromancer", hand="2 Murder"), side("Hill Giant"), side("Gray Ogre"))
    t.cast("Murder", "Hill Giant")
    t.cast("Murder", "Gray Ogre")
    assert t.names("exile", 1) == ["Hill Giant"] and t.names("exile", 2) == ["Gray Ogre"]
    t.cast("Hill Giant")
    t.cast("Gray Ogre")
    assert t.names("board", 0) == ["Draugr Necromancer", "Gray Ogre", "Hill Giant"]


def test_the_toymakers_trap() -> None:
    """One opponent, whom its controller chooses, guesses and loses life."""
    t = Several(side("The Toymaker's Trap"), side(), side(), active=2, step="end")
    t.until("draw", "0:4", "p2", "2:3", active=0)
    assert t.life() == [20, 20, 17]


def test_judgment_of_alexander() -> None:
    """Damage from any opponent is prevented, but only what would be dealt to the one who cast it."""
    sides = [
        side("Hill Giant", hand="Judgment of Alexander"),
        side("Gray Ogre"),
        side(hand="2 Shock"),
    ]
    t = Several(*sides, active=2)
    t.cast("Judgment of Alexander")
    t.cast("Shock", "p0", by=2)
    t.cast("Shock", "p1", by=2)
    assert t.life() == [20, 18, 20]


def test_dathon() -> None:
    """A Saga deals damage to each of them."""
    t = Several(side("Dathon, His Heart Open", hand="History of Benalia"), side(), side())
    t.cast("History of Benalia")
    assert t.life() == [20, 18, 18]


def test_peace_talks() -> None:
    """The next turn is that of the player on the left, and the one after it is as always."""
    t = Several(side(hand="Peace Talks"), side("Hill Giant", hand="Shock"), side("Gray Ogre"))
    t.cast("Peace Talks")
    assert not t.options(1, "cast", "Shock")
    t.until("main", active=1)
    assert not t.options(1, "cast", "Shock")
    t.until("upkeep", active=2)
    t.attacks({"Gray Ogre": "p0"})
    assert t.life() == [18, 20, 20]


def test_teferis_response() -> None:
    """Only what targets a land of the one who casts it."""
    sides = [side("Desert", hand="Teferi's Response"), side("Icy Manipulator"), side("Wastes")]
    for land in ("Desert", "Wastes"):
        t = Several(*sides, active=1)
        t.activate("Icy Manipulator", land, by=1, hold=True)
        assert can_cast(t, 0, "Teferi's Response") == (land == "Desert")


def test_arboria() -> None:
    """Each player for themselves, and only for what they did in their own last turn."""
    sides = [
        side("Arboria; Hill Giant"),
        side(hand="Wasteland"),
        side("Elvish Piper", hand="Memnite"),
    ]
    t = Several(*sides, active=1)
    t.land("Wasteland", by=1)
    # In the turn of another player.
    t.activate("Elvish Piper", "Memnite", by=2)
    t.until("upkeep", active=0)
    t.until("main")
    active = t.view()["active"]
    t.attacks({"Hill Giant": "p1"})
    assert active == 0 and t.life() == [20, 17, 20]
    t = Several(*sides, active=1)
    t.land("Wasteland", by=1)
    t.activate("Elvish Piper", "Memnite", by=2)
    t.until("upkeep", active=0)
    with pytest.raises(script.Wrong):
        t.attacks({"Hill Giant": "p2"})


def test_arboria_and_who_did_it() -> None:
    """What somebody else puts there under their control isn't what they did."""
    t = Several(
        side("Arboria; Hill Giant", hand="Path to Exile"),
        side("Gray Ogre"),
        side(),
        active=1,
    )
    t.cast("Path to Exile", "Gray Ogre", "Yes", "Wastes", by=0)
    t.until("upkeep", active=0)
    t.attacks({"Hill Giant": "p1"})
    assert t.life() == [20, 17, 20]
