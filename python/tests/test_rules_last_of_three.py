"""The last single cards that say "each opponent", "that player" and the like, with three players.
What is expected comes from their Oracle text."""

from typing import Any

import pytest
from several_players import Several, side, variant


def table(mine: dict[str, Any], one: str = "", two: str = "", **more: Any) -> Several:
    hands = more.pop("hands", ("", ""))
    return Several(mine, side(one, hand=hands[0]), side(two, hand=hands[1]), **more)


def test_the_fallen() -> None:
    t = table(side("The Fallen"))
    t.attacks({"The Fallen": "p2"})
    assert t.life() == [20, 20, 18]
    t.until("upkeep", active=0)
    assert t.life() == [20, 20, 17]


def test_narci() -> None:
    t = table(side("Narci, Fable Singer; History of Benalia (lore 2)"), step="upkeep")
    t.until("main", active=0)
    assert t.life() == [23, 17, 17]


def test_gollum() -> None:
    t = table(side("Gollum, Obsessed Stalker", hand="Healing Salve"))
    t.attacks({"Gollum, Obsessed Stalker": "p1"})
    t.cast("Healing Salve", "p0")
    t.until("end", active=0)
    assert t.life() == [23, 16, 20]


def test_knights_of_the_black_rose() -> None:
    t = table(side(hand="Knights of the Black Rose"), two="Memnite")
    t.cast("Knights of the Black Rose")
    t.until("main", active=2)
    t.attacks({"Memnite": "p0"})
    assert t.life() == [21, 20, 18]


def test_who_voted_for_the_same() -> None:
    """One scry for one opponent who voted for the other."""
    mine = side("Erestor of the Council", hand="Truth or Consequences")
    t = table(mine)
    t.cast("Truth or Consequences", "0:mode 1", "1:mode 2", "2:mode 1")
    assert "Treasure" in t.names(player=2) and "Treasure" not in t.names(player=1)
    assert "Treasure" not in t.names()
    # Two for truth, and one from Erestor.
    assert t.sizes("hand")[0] == 3
    assert sum(t.life()[1:]) == 37


def test_who_voted_for_another() -> None:
    t = table(side("Grudge Keeper", hand="Truth or Consequences"))
    t.cast("Truth or Consequences", "0:mode 1", "1:mode 1", "2:mode 1")
    assert t.life() == [20, 20, 20]
    t = table(side("Grudge Keeper", hand="Mob Verdict"))
    # Votes: the second player has two, and the first one has one.
    t.cast("Mob Verdict", "0:p1", "1:p0", "2:p1")
    assert t.life() == [20, 14, 20]


def test_mob_verdict() -> None:
    t = table(side("Memnite", hand="Mob Verdict"), "Hill Giant; Ornithopter", "Runeclaw Bear")
    t.cast("Mob Verdict", "0:p1", "1:p2", "2:p0")
    assert t.life() == [20, 18, 18]
    assert t.sizes("hand")[0] == 1
    assert t.names() == ["Memnite"]
    assert t.names(player=1) == ["Hill Giant"] and t.names(player=2) == []


def test_elrond() -> None:
    mine = side("Memnite", hand="Elrond of the White Council")
    t = table(mine, "Gray Ogre", "Hill Giant; Runeclaw Bear")
    votes = ("0:mode 1", "1:mode 2", "2:mode 1", "0:Memnite", "2:Hill Giant")
    t.cast("Elrond of the White Council", *votes)
    assert t.names() == ["Elrond of the White Council", "Hill Giant", "Memnite"]
    assert t.names(player=1) == ["Gray Ogre"] and t.names(player=2) == ["Runeclaw Bear"]
    assert t.size("Hill Giant") == (4, 4) and t.size("Memnite") == (2, 2)
    t.until("main", active=0)
    with pytest.raises(Exception, match="attack like that"):
        t.attacks({"Hill Giant": "p2"})
    t.attacks({"Hill Giant": "p1"})
    assert t.life() == [20, 16, 20]


def test_voters_dilemma() -> None:
    v = "Vault 11: Voter's Dilemma"
    t = table(side(hand=v), "Hill Giant", "Gray Ogre; Memnite")
    t.cast(v)
    assert t.names().count("Human Soldier") == 2
    t.until("main", "0:Hill Giant", "1:Gray Ogre", active=0)
    assert t.names(player=1) == [] and t.names(player=2) == ["Memnite"]


def test_explosion_of_riches() -> None:
    t = table(side(hand="Explosion of Riches"))
    t.cast("Explosion of Riches", "1:yes", "2:no")
    assert t.sizes("hand") == [1, 1, 0]
    assert t.life()[0] == 20 and sum(t.life()[1:]) == 30


def test_volraths_curse_is_ignored_by_one_player_only() -> None:
    t = table(side(hand="Volrath's Curse"), "Hill Giant", "Gray Ogre")
    t.cast("Volrath's Curse", "Hill Giant")
    can: dict[int, bool] = {}
    while (d := t.decision())["decider"] not in can:
        options = d["kind"]["Choose"]["options"]
        can[d["decider"]] = any(variant(o)[0] == "Ignore" for o in options)
        t.passes()
        if len(can) == 3:
            break
    assert can == {0: False, 1: True, 2: False}


def test_wars_toll() -> None:
    t = table(side("War's Toll"), hands=("Opt", ""))
    t.cast("Opt", by=1)
    tapped = [
        all(o["tapped"] for o in t.zone(p, "board") if o["chars"]["name"] != "War's Toll")
        for p in range(3)
    ]
    assert tapped == [False, True, False]


def test_bold_plagiarist() -> None:
    mine = side("Bold Plagiarist")
    t = table(mine, "Hill Giant", "Gray Ogre", hands=("Battlegrowth; Battlegrowth", ""))
    t.cast("Battlegrowth", "Gray Ogre", by=1)
    assert t.size("Gray Ogre") == (3, 3) and t.size("Bold Plagiarist") == (2, 2)
    t.cast("Battlegrowth", "Hill Giant", by=1)
    assert t.size("Hill Giant") == (4, 4) and t.size("Bold Plagiarist") == (3, 3)


@pytest.mark.parametrize(("by", "lives"), [(1, [20, 20, 18]), (2, [18, 20, 20])])
def test_emissary_of_grudges(by: int, lives: list[int]) -> None:
    """Only spells of the player who was chosen."""
    e = "Emissary of Grudges"
    t = table(side(hand=e), hands=("Shock", "Shock"))
    t.cast(e, "p1")
    t.cast("Shock", "p0", by=by, hold=True)
    t.activate(e, "Shock", *(["p2"] if by == 1 else []))
    assert t.life() == lives


def test_guardian_archon() -> None:
    g = "Guardian Archon"
    t = table(side("Memnite", hand=g), hands=("Shock", "Shock"))
    t.cast(g, "p2")
    t.activate(g, "Memnite")
    t.cast("Shock", "p0", by=1)
    assert t.life() == [18, 20, 20]
    d = t.decision()
    while d["decider"] != 2:
        t.passes()
        d = t.decision()
    [shock] = t.options(2, "cast", "Shock")
    t.submit({"Choose": shock})
    while (d := t.decision())["reason"] != "Targets":
        t.answer([])
    there = d["kind"]["Select"]["from"]
    assert {"Player": 0} not in there and {"Player": 1} in there
    ids = {n: {"Object": t.the(n)["id"]} for n in ("Memnite", g)}
    assert ids["Memnite"] not in there and ids[g] in there


def test_malik() -> None:
    m = "Malik, Grim Manipulator"
    t = table(side(hand=m), "Memnite", "Hill Giant; Gray Ogre; Runeclaw Bear")
    t.cast(m, "p2", "0:Hill Giant", "2:Gray Ogre")
    assert t.names(player=1) == ["Memnite"] and t.names(player=2) == ["Runeclaw Bear"]
    assert t.names().count("Treasure") == 2


def test_nacatl_war_pride() -> None:
    """Two copies, since the player it attacks has two creatures. Each of the three must be blocked
    by exactly one, so both creatures have to block, and one of the three gets through."""
    w = "Nacatl War-Pride"
    t = table(side(w), "Memnite", "Hill Giant; Gray Ogre", step="combat")
    t.attacks({w: "p2"}, "p2", "p2")
    assert t.life() == [20, 20, 17]
    assert t.names(player=2) == []


@pytest.mark.parametrize(("name", "after", "later"), [("Glass Asp", 18, 16), ("Nafs Asp", 19, 18)])
def test_asps(name: str, after: int, later: int) -> None:
    t = table(side(name))
    t.attacks({name: "p2"})
    t.until("main", active=1)
    assert t.life() == [20, 20, after]
    t.until("upkeep", active=2)
    assert t.life() == [20, 20, after]
    t.until("main", active=2)
    assert t.life() == [20, 20, later]


def test_sabertooth_cobra() -> None:
    t = table(side("Sabertooth Cobra"))
    t.attacks({"Sabertooth Cobra": "p2"})

    def poison() -> list[int]:
        return [p["counters"].get("poison", 0) for p in t.view()["players"]]

    assert poison() == [0, 0, 1]
    t.until("main", active=1)
    assert poison() == [0, 0, 1]
    t.until("main", active=2)
    assert poison() == [0, 0, 2]


def test_soul_sculptor() -> None:
    """Any player's creature spell, but no other spell."""
    s = "Soul Sculptor"
    t = table(side(s), "Hill Giant", hands=("Shock", "Memnite"))
    t.activate(s, "Hill Giant")
    t.cast("Shock", "p0", by=1)
    t.until("main", active=2)
    assert t.the("Hill Giant")["chars"]["types"] == ["Enchantment"]
    t.cast("Memnite", by=2)
    assert t.the("Hill Giant")["chars"]["types"] == ["Creature"]


def test_witch_hunt() -> None:
    t = table(side("Witch Hunt"))
    t.until("upkeep", active=1)
    has = [t.names(player=p) == ["Witch Hunt"] for p in range(3)]
    assert has[0] is False and sum(has) == 1
    t.until("main", active=2)
    # Whoever has it has had an upkeep, and then gives it to somebody else.
    assert t.life()[0] == 20 and 16 in t.life()


def test_knight_rampager() -> None:
    k = "Knight Rampager"
    t = table(side(k, hand="Murder"))
    t.cast("Murder", k)
    assert t.life()[0] == 20 and sorted(t.life()[1:]) == [16, 20]


def test_scab_clan_giant() -> None:
    t = table(side("Hill Giant", hand="Scab-Clan Giant"), "Runeclaw Bear", "Runeclaw Bear")
    t.cast("Scab-Clan Giant")
    assert sorted(len(t.names(player=p)) for p in (1, 2)) == [0, 1]
    assert t.the("Scab-Clan Giant")["damage"] == 2


def test_crashing_wave() -> None:
    c = "Crashing Wave"
    t = table(side("Memnite (tapped)", hand=c), "Hill Giant (tapped)", "Gray Ogre (tapped)")
    t.cast(c, "0", "Hill Giant", "Gray Ogre", "2 to Hill Giant")
    stuns = [t.the(n)["counters"].get("stun", 0) for n in ("Hill Giant", "Gray Ogre", "Memnite")]
    assert stuns == [2, 1, 0]
