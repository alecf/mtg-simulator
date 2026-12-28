"""Cards that have a mechanism of their own, played by three where that makes a difference.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest
from test_audit_settle import Fair, fair
from test_rules_engine3_by_three import turn
from test_rules_engine3_three import Three

VOYAGE = "Last Voyage of the _____"


def blocked(t: Three, attacker: str, by: str) -> None:
    """The next defending player blocks with this, and combat goes on to its end."""
    while (d := t.decision())["reason"] != "Blockers" or not any(
        a == t.the(by)["id"] for a, _ in d["kind"]["Block"]["pairs"]
    ):
        t.passes() if d["reason"] == "Priority" else t.answer([])
    t.answer_exactly({"Block": [[t.the(by)["id"], t.the(attacker)["id"]]]}, "block like that")


@pytest.mark.parametrize("who", ["left", "right"])
def test_sacred_ground(who: str) -> None:
    """Any opponent, and the land of nobody else. [CR 603.2]"""
    hands = ("", "Stone Rain", "Stone Rain")
    t = Three("Sacred Ground; Command Tower", hand=hands)
    turn(t, 1 if who == "left" else 2)
    t.act(who, "cast", "Stone Rain", "Command Tower")
    assert t.board("me") == ["Command Tower", "Sacred Ground"]


@pytest.mark.parametrize(("who", "size"), [("left", "4/4"), ("right", "5/5")])
def test_spoils_of_war(who: str, size: str) -> None:
    """The opponent is chosen before X, and only their graveyard counts. [CR 601.2b]"""
    graveyards = ("Memnite; Memnite; Memnite", "Memnite; Shock", "Memnite; Mox Ruby")
    t = Three("Hill Giant", hand=("Spoils of War", "", ""), graveyard=graveyards)
    t.act("me", "cast", "Spoils of War", who, "Hill Giant")
    assert t.size("Hill Giant") == size


def test_backdraft() -> None:
    """The damage to all players counts, and only of the spell that is chosen. [CR 608.2i]"""
    t = Three("", hand=("Backdraft", "Flame Rift; Lava Spike", ""))
    turn(t, 1)
    t.act("left", "cast", "Flame Rift")
    t.act("left", "cast", "Lava Spike", "right")
    assert t.life() == [16, 16, 13]
    t.act("me", "cast", "Backdraft", "Flame Rift")
    assert t.life() == [16, 16 - 6, 13]


def test_backdraft_and_one_of_two_players() -> None:
    """Whoever has cast one, and not somebody whom it was cast at."""
    t = Three("", hand=("Backdraft; Lava Axe", "", ""))
    t.act("me", "cast", "Lava Axe", "right")
    t.act("me", "cast", "Backdraft")
    assert t.life() == [18, 20, 15]


def test_jotun_grunt() -> None:
    """Each payment from the graveyard of any one player. [CR 702.24a]"""
    graveyards = ("Shock", "Opt", "Hill Giant; Memnite; Gray Ogre")
    t = Three("Jötun Grunt", graveyard=graveyards)
    turn(t, 3, "Draw", "yes", "Hill Giant", "Gray Ogre")
    assert t.cards_in("graveyard") == [["Shock"], ["Opt"], ["Memnite"]]
    assert t.board("me") == ["Jötun Grunt"]


def test_glyph_of_reincarnation() -> None:
    """A card of the player who controlled it as it was blocked. [CR 608.2i]"""
    boards = ("Hill Giant", "Wall of Stone", "")
    graveyards = ("Grizzly Bears", "Memnite", "Gray Ogre")
    t = Three("", board=boards, graveyard=graveyards, hand=("", "Glyph of Reincarnation", ""))
    t.attackers()
    t.answer_exactly(
        {"Attack": [[t.the("Hill Giant")["id"], {"Player": 1}]]}, "attack the left one"
    )
    blocked(t, "Hill Giant", "Wall of Stone")
    t.until("PostcombatMain")
    t.act("left", "cast", "Glyph of Reincarnation", "Wall of Stone", "Grizzly Bears")
    assert t.board("me") == ["Grizzly Bears"]
    assert t.cards_in("graveyard")[0] == ["Hill Giant"]


@pytest.mark.parametrize("whom", [1, 2])
def test_the_celestial_toymaker(whom: int) -> None:
    """The player who is attacked chooses, and both opponents lose life. [CR 508.5]"""
    t = Three("The Celestial Toymaker", library=("Shock; Opt; Hill Giant", "", ""))
    t.attackers()
    attack = {"Attack": [[t.the("The Celestial Toymaker")["id"], {"Player": whom}]]}
    t.answer_exactly(attack, "attack that one")
    t.until("PostcombatMain", "Shock", "none", "face-down pile")
    assert t.cards_in("hand")[0] == ["Shock"]
    assert t.cards_in("exile")[0] == ["Hill Giant", "Opt"]
    assert ("left", "right")[whom - 1] + " ChooseWord" in t.asked
    before = t.life()
    t.until("End")
    t.until("Cleanup")
    assert t.life() == [before[0], before[1] - 2, before[2] - 2]


def test_lost_in_thought() -> None:
    """Only the creature's controller may ignore it, with cards of their own. [CR 118.12]"""
    graveyards = ("Shock; Shock; Shock", "Opt; Opt; Opt", "Shock; Shock; Shock")
    boards = ("", "Prodigal Sorcerer; Lost in Thought (on Prodigal Sorcerer)", "")
    t = Three("", board=boards, graveyard=graveyards)
    t.turn_to(1)
    assert not t.options(1, "activate", "Prodigal Sorcerer")
    assert "Ignore" in str(t.decision()["kind"])
    t.turn_to(2)
    assert "Ignore" not in str(t.decision()["kind"])


def test_last_voyage_of_the() -> None:
    """Two power for a name sticker with few letters, and none for a longer one. [CR 123.6]"""
    libraries = [fair({"Forest": 20})]
    giant = "Hill Giant"
    t = Fair([], [], hands=[[VOYAGE]], graveyards=[[giant]], libraries=libraries)
    t.cast(VOYAGE)
    word = t.word()
    few = sum(c.isalpha() for c in word) <= 7
    assert t.the(giant).power == 3 + 2 * few
    [aura] = [c for c in t.cards() if word in c.name]
    assert "Aura" in aura.subtypes


def test_critical_hit() -> None:
    """Back with a natural 20, which the third card shows as well, and with nothing else."""
    seen = set()
    for seed in range(1, 80):
        hands = ("Contact Other Plane", "", "")
        t = Three("", seed=seed, hand=hands, graveyard=("Critical Hit", "", ""))
        t.act("me", "cast", "Contact Other Plane")
        hand = t.cards_in("hand")[0]
        back = "Critical Hit" in hand
        assert back == (hand.count("Wastes") == 3), (seed, hand)
        seen.add(back)
        if len(seen) == 2:
            break
    assert seen == {True, False}


@pytest.mark.parametrize("tops", [("Opt", "Shock", "Hill Giant"), ("Opt", *["Hill Giant"] * 2)])
def test_psychic_battle(tops: tuple[str, str, str]) -> None:
    """Whoever reveals the best card may choose, also when neither has anything to do with it."""
    t = Three("", board=("", "Psychic Battle", ""), hand=("Lava Spike", "", ""), library=tops)
    if tops[1] == "Shock":
        t.act("me", "cast", "Lava Spike", "left", "yes", "me")
        assert t.life() == [17, 20, 20]
    else:
        t.act("me", "cast", "Lava Spike", "left")
        assert t.life() == [20, 17, 20]
