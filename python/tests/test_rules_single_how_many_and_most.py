"""Still more effects that one card has, played. What is expected was written from their text and the
rules."""

import pytest
from test_rules_choices import Chooser, Mode, refused
from test_rules_single_mass_effects import Finder, against, hand
from test_rules_single_returned_and_counters import Some, Taker, counters

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


def size_of_library(t: Chooser, player: int = 0) -> int:
    return int(t.game.observe(0).players[player].library_size)


# ---- Libraries ----


@pytest.mark.parametrize(("kicked", "many"), [(False, 1), (True, 2)])
def test_one_land_or_two(kicked: bool, many: int) -> None:
    t = Finder([], ["Reclaim the Wastes"])
    t.cast("Reclaim the Wastes", kicked=kicked)
    assert hand(t, 0) == many and t.drawn() == many


def test_a_beast_on_top() -> None:
    t = Finder(
        [],
        ["Mwonvuli Beast Tracker", "Divination"],
        library={BEAR: 20, "Craw Wurm": 5, "Giant Spider": 1},
    )
    t.cast("Mwonvuli Beast Tracker")
    t.cast("Divination")
    assert "Giant Spider" in t.names("hand")


@pytest.mark.parametrize(("name", "there"), [("Hammer of Nazahn", True), ("Bonesplitter", False)])
def test_his_own_hammer(name: str, there: bool) -> None:
    t = Finder([], ["Nazahn, Revered Bladesmith"], library={name: 1, BEAR: 10})
    t.cast("Nazahn, Revered Bladesmith")
    assert (name in t.names()) == there and (name in t.names("hand")) != there


def test_a_hammer_for_whoever() -> None:
    t = Finder([BEAR, GIANT, "Hammer of Nazahn"], ["Bonesplitter"])
    t.cast("Bonesplitter", GIANT)
    assert t.size(GIANT) == (5, 3)
    t = Finder([BEAR, "Hammer of Nazahn"], ["Bonesplitter"])
    t.cast("Bonesplitter", yes=False)
    assert t.size(BEAR) == (2, 2)


def test_nothing_is_left_of_a_library() -> None:
    t = Chooser([], ["Inverter of Truth"], graveyard=[BEAR, GIANT, ELF])
    t.cast("Inverter of Truth")
    assert size_of_library(t) == 3 and t.names("graveyard") == []
    gone = t.cards("exile")
    assert len(gone) == 40 and all(c.face_down for c in gone)


def test_over_the_top() -> None:
    t = against({"Shock": 10}, [BEAR, ELF], ["Over the Top"], theirs=[GIANT, ANGEL, "Bonesplitter"])
    t.cast("Over the Top")
    # Two cards of mine, which are lands, and three of theirs.
    assert t.drawn() == 2 and len(t.cards()) == 25 + 2 + 2
    assert t.names("graveyard", 1) == ["Shock"] * 3 and size_of_library(t, 1) == 7


def test_she_comes_back_among_the_top_seven() -> None:
    name = "Triumph of Saint Katherine"
    t = Chooser([name], ["Doom Blade", "Tidings", "Divination", "Divination"])
    t.cast("Doom Blade", name)
    assert t.names("graveyard") == ["Doom Blade"] and t.cards("exile") == []
    assert size_of_library(t) == 41
    t.cast("Tidings")
    t.cast("Divination")
    t.cast("Divination")
    assert name in t.names("hand")


def test_a_clear_sky() -> None:
    t = Chooser(["Sphinx of Clear Skies"])
    t.attack("Sphinx of Clear Skies")
    # Five cards, one for each basic land type, in two piles.
    assert t.life() == (20, 15) and t.drawn() == 5
    assert hand(t, 0) + len(t.cards("graveyard")) == 5


@pytest.mark.parametrize(("many", "found"), [(4, True), (3, False)])
def test_four_of_the_same_name(many: int, found: bool) -> None:
    name = "Sphinx's Approach"
    t = Finder([], [name], graveyard=[name] * many, library={"Sphinx of Jwar Isle": 3, BEAR: 9})
    t.cast(name)
    assert ("Sphinx of Jwar Isle" in t.names()) == found
    assert len(t.cards("graveyard")) == (0 if found else many + 1)
    assert len(t.cards("exile")) == (5 if found else 0)


@pytest.mark.parametrize(("yes", "gone"), [(True, 1), (False, 0)])
def test_surgery(yes: bool, gone: int) -> None:
    """It triggers when they shuffle: they look for a land after Path to Exile."""
    t = against({"Plains": 9}, ["Psychic Surgery"], ["Path to Exile"], theirs=[BEAR])
    t.__class__ = Taker
    t.cast("Path to Exile", *([Some(1)] if yes else []), yes=yes)
    # A land onto the battlefield, and one into exile.
    assert len(t.cards("exile", 1)) == 1 + gone and size_of_library(t, 1) == 9 - 2 * gone


def test_until_it_is_there_again() -> None:
    name = "Mirror-Mad Phantasm"
    t = Chooser([name], [], library={"Shock": 12})
    t.activate(name)
    assert t.names() == [name]
    assert len(t.names("graveyard")) + size_of_library(t) == 12


def test_the_copy_is_not_there_again() -> None:
    """A token that was shuffled in is gone, so that every card is revealed. [CR 111.8]"""
    name = "Mirror-Mad Phantasm"
    t = Chooser([], ["Quicksilver Gargantuan"], [name], library={"Shock": 12})
    t.cast("Quicksilver Gargantuan", name)
    t.activate(name)
    assert t.names() == [] and size_of_library(t) == 0
    assert t.names("graveyard").count("Shock") == 12


# ---- Graveyards ----


def test_jailbreak() -> None:
    t = against({BEAR: 9}, [], ["Jailbreak"], their_graveyard=[GIANT], graveyard=[ANGEL, BEAR])
    t.cast("Jailbreak", BEAR)
    assert t.names(player=1) == [GIANT] and t.names() == [BEAR]
    t = against({BEAR: 9}, [], ["Jailbreak"], their_graveyard=[GIANT], graveyard=[ANGEL])
    t.cast("Jailbreak")
    assert t.names() == [] and ANGEL in t.names("graveyard")


def test_stitched_together() -> None:
    t = against({GIANT: 9}, ["Stitcher Geralf"], [])
    t.activate("Stitcher Geralf", GIANT, GIANT)
    assert t.size("Zombie Token") == (6, 6)
    assert t.names("graveyard", 1) == [GIANT] and t.names("exile", 1) == [GIANT] * 2


def test_rescued() -> None:
    dead = [BEAR, ELF, "Craw Wurm", ELF]
    t = Chooser(["Moorland Rescuer"], ["Doom Blade"], graveyard=dead)
    t.cast("Doom Blade", "Moorland Rescuer", BEAR, ELF, ELF)
    assert t.names() == [ELF, ELF, BEAR]
    assert t.names("exile") == ["Moorland Rescuer"]
    assert t.names("graveyard") == ["Craw Wurm", "Doom Blade"]


def test_both_from_one_graveyard() -> None:
    t = against({"Shock": 9}, ["Deadeye Tracker"], [], their_graveyard=[BEAR, GIANT])
    t.activate("Deadeye Tracker")
    assert t.names("exile", 1) == [GIANT, BEAR] and hand(t, 0) == 1
    t = against({"Shock": 9}, ["Deadeye Tracker"], [], their_graveyard=[BEAR], graveyard=[GIANT])
    assert not t.options(T.Activate, "Deadeye Tracker")


@pytest.mark.parametrize("saddled", [True, False])
def test_flashback_for_nothing(saddled: bool) -> None:
    t = Chooser(["Archmage's Newt", GIANT], graveyard=["Tidings"])
    if saddled:
        t.activate("Archmage's Newt")
    t.attack("Archmage's Newt")
    t.cast("Tidings")
    tapped = sum(c.tapped for c in t.cards() if "Land" in c.types)
    assert t.drawn() == 4 and t.names("exile") == ["Tidings"]
    assert tapped == (0 if saddled else 5)


# ---- What is destroyed, sacrificed, or discarded ----


def test_goblin_tactics() -> None:
    t = Chooser(["Ib Halfheart, Goblin Tactician", "Goblin Piker"], [], ["Siege Wurm"])
    block(t, "Goblin Piker", "Siege Wurm")
    assert t.names() == ["Ib Halfheart, Goblin Tactician"] and t.the("Siege Wurm").damage == 4
    t = Chooser(["Ib Halfheart, Goblin Tactician"], [], ["Craw Wurm"])
    block(t, "Ib Halfheart, Goblin Tactician", "Craw Wurm")
    assert t.names() == [] and t.the("Craw Wurm").damage == 3


def block(t: Chooser, attacker: str, blocker: str) -> None:
    a, b = t.the(attacker).id, t.the(blocker).id
    while t.game.observe(0).step != "PostcombatMain":
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({a: THEM}))
        elif d.reason == "Blockers":
            t.game.submit(T.Block({b: (a,)}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)


@pytest.mark.parametrize(("dead", "spirits"), [(7, 2), (6, 0)])
def test_wrath(dead: int, spirits: int) -> None:
    t = Chooser([BEAR, GIANT], ["Kirtar's Wrath"], [ANGEL], graveyard=["Shock"] * dead)
    t.cast("Kirtar's Wrath")
    assert t.names() == ["Spirit Token"] * spirits and t.names(player=1) == []


@pytest.mark.parametrize(("dead", "back"), [(7, True), (6, False)])
def test_cleansed(dead: int, back: bool) -> None:
    mine = ["Glorious Anthem", "Fervor"]
    t = Chooser(mine, ["Cleansing Meditation"], ["Fervor"], graveyard=["Shock"] * dead)
    t.cast("Cleansing Meditation")
    assert t.names() == (sorted(mine) if back else []) and t.names(player=1) == []


def test_the_dearest_card() -> None:
    t = Chooser(["Scythe Specter"], their_hand=[ANGEL])
    t.attack("Scythe Specter")
    assert t.life() == (20, 20 - 4 - 5) and t.names("graveyard", 1) == [ANGEL]
    t = Chooser(["Scythe Specter"])
    t.attack("Scythe Specter")
    assert t.life() == (20, 16)


@pytest.mark.parametrize(("theirs", "life"), [(GIANT, 17), ("Shock", 20)])
def test_dread(theirs: str, life: int) -> None:
    t = Chooser(["Creeping Dread"], [BEAR], their_hand=[theirs], active=1, step="End")
    t.to("Upkeep")
    assert t.names("graveyard") == [BEAR] and t.names("graveyard", 1) == [theirs]
    assert t.life() == (20, life)


def test_an_infection() -> None:
    t = Chooser([], ["Sporogenic Infection", "Shock"], [GIANT, "Craw Wurm"])
    t.cast("Sporogenic Infection", "Craw Wurm", THEM)
    assert t.names(player=1) == ["Craw Wurm"]
    t.cast("Shock", "Craw Wurm")
    assert t.names(player=1) == []
    t = Chooser([], ["Sporogenic Infection"], ["Craw Wurm"])
    t.cast("Sporogenic Infection", "Craw Wurm", THEM)
    assert t.names(player=1) == ["Craw Wurm"]


def test_a_herb() -> None:
    t = Chooser(["Heart-Shaped Herb", BEAR])
    t.activate("Heart-Shaped Herb")
    assert counters(t, BEAR) == {"+1/+1": 3} and t.game.observe(0).monarch == 0
    t = Chooser(["Heart-Shaped Herb"])
    t.activate("Heart-Shaped Herb")
    assert t.game.observe(0).monarch is None


def test_all_of_one_color() -> None:
    t = Chooser(["Crosis, the Purger"], their_hand=[BEAR, ELF, "Shock"])
    t.attack("Crosis, the Purger", picks=["Green"])
    assert t.names("graveyard", 1) == [ELF, BEAR] and hand(t) == 1


# ---- Counters ----


def test_an_egg() -> None:
    t = Chooser(["Xira, the Golden Sting"], ["Shock"], [BEAR, GIANT])
    t.attack("Xira, the Golden Sting", picks=[BEAR])
    assert counters(t, BEAR) == {"egg": 1}
    t.cast("Shock", BEAR)
    assert t.size("Insect Token") == (1, 1) and t.drawn() == 1


def test_no_egg_any_more() -> None:
    t = Chooser(["Xira, the Golden Sting"], ["Vampire Hexmage", "Shock"], [BEAR])
    t.attack("Xira, the Golden Sting", picks=[BEAR])
    t.cast("Vampire Hexmage")
    t.activate("Vampire Hexmage", BEAR)
    t.cast("Shock", BEAR)
    assert "Insect Token" not in t.names() and t.drawn() == 0


def test_floodgates() -> None:
    t = Chooser(["Lavabrink Floodgates", ANGEL, "Craw Wurm"])
    t.to("Upkeep", Mode(0))
    assert counters(t, "Lavabrink Floodgates") == {"doom": 1}
    t.to("End")
    t.to("Upkeep", Mode(0))
    assert counters(t, "Lavabrink Floodgates") == {"doom": 2}
    t.to("End")
    t.to("Upkeep", Mode(0))
    assert t.names() == []


def test_floodgates_closed() -> None:
    t = Chooser(["Lavabrink Floodgates"])
    t.to("Upkeep", Mode(0))
    t.to("End")
    t.to("Upkeep", Mode(1))
    assert counters(t, "Lavabrink Floodgates") == {}
    t.to("End")
    t.to("Upkeep", yes=False)
    assert counters(t, "Lavabrink Floodgates") == {}


@pytest.mark.parametrize(("driver", "many"), [(BEAR, 1), ("Ninja of the Deep Hours", 2)])
def test_who_drives(driver: str, many: int) -> None:
    t = Chooser(["Turtle Van", driver])
    t.activate("Turtle Van")
    t.attack("Turtle Van")
    assert counters(t, driver) == {"+1/+1": many}


# ---- Others ----


def test_spawns() -> None:
    t = Chooser([], ["Brood Birthing"] * 2)
    t.cast("Brood Birthing")
    assert t.names() == ["Eldrazi Spawn Token"]
    t.cast("Brood Birthing")
    assert t.names() == ["Eldrazi Spawn Token"] * 4


def test_frantic() -> None:
    dead = ["Shock", "Divination", BEAR, "Bonecrusher Giant"]
    t = Chooser([], ["Frantic Firebolt"], ["Craw Wurm"], graveyard=dead)
    t.cast("Frantic Firebolt", "Craw Wurm")
    # 2, and one each for three cards: it is dead.
    assert t.names(player=1) == []
    t = Chooser([], ["Frantic Firebolt"], ["Siege Wurm"], graveyard=[BEAR])
    t.cast("Frantic Firebolt", "Siege Wurm")
    assert t.the("Siege Wurm").damage == 2


@pytest.mark.parametrize(("what", "whose"), [(BEAR, 1), (ELF, 0), (THEM, 1), (ME, 0)])
def test_a_squirrel_for_it(what: str | T.Player, whose: int) -> None:
    t = Chooser(["Acorn Catapult", ELF], [], [BEAR])
    t.activate("Acorn Catapult", what)
    assert "Squirrel Token" in t.names(player=whose)
    assert "Squirrel Token" not in t.names(player=1 - whose)


def test_a_scythe() -> None:
    t = Chooser([BEAR], ["Magitek Scythe"], [ANGEL])
    t.cast("Magitek Scythe", BEAR)
    assert t.size(BEAR) == (4, 3) and "FirstStrike" in t.keywords(BEAR)
    t = Chooser([BEAR], ["Magitek Scythe"], [ANGEL])
    t.cast("Magitek Scythe", BEAR, yes=False)
    assert t.size(BEAR) == (2, 2) and "FirstStrike" not in t.keywords(BEAR)


def test_a_brawl() -> None:
    t = Chooser(["Craw Wurm"], ["Barroom Brawl"], [BEAR, GIANT])
    t.cast("Barroom Brawl", BEAR, GIANT, yes=True)
    # In the copy "you" are the other player.
    assert t.names() == [] and t.names(player=1) == []
    t = Chooser(["Craw Wurm"], ["Barroom Brawl"], [BEAR, GIANT])
    t.cast("Barroom Brawl", BEAR, yes=False)
    assert t.names() == ["Craw Wurm"] and t.names(player=1) == [GIANT]


def test_a_researcher() -> None:
    t = Chooser(["Innocuous Researcher"], ["Shock", "Shock"], library={BEAR: 9})
    t.attack("Innocuous Researcher")
    # Mine is no land, and theirs is one.
    assert t.names().count("Clue Token") == 1 and hand(t) == 1
    t.cast("Shock", THEM)
    t.to("End")
    assert not any(c.tapped for c in t.cards() if "Land" in c.types)
    assert not t.options(T.Cast, "Shock")
    t = Chooser(["Innocuous Researcher"], ["Shock", "Shock"])
    t.cast("Shock", THEM)
    t.to("End", yes=False)
    assert any(c.tapped for c in t.cards() if "Land" in c.types) and t.options(T.Cast, "Shock")


@pytest.mark.parametrize("yes", [True, False])
def test_banes_bargain(yes: bool) -> None:
    t = Chooser(["Bane, Lord of Darkness", GIANT], ["Doom Blade", BEAR, "Craw Wurm"])
    t.cast("Doom Blade", GIANT, *([] if yes else [BEAR]), yes=yes)
    assert t.drawn() == (1 if yes else 0) and (BEAR in t.names()) != yes
    assert "Craw Wurm" in t.names("hand")


def test_a_wurmquake() -> None:
    t = Chooser([], ["Wurmquake"])
    t.cast("Wurmquake")
    # Nobody is poisoned: only one of them.
    assert t.size("Phyrexian Wurm Token") == (6, 6)
    assert "Trample" in t.keywords("Phyrexian Wurm Token")


def test_a_wurmquake_among_the_poisoned() -> None:
    t = Chooser([], ["Wurmquake"] + ["Virulent Wound"] * 3, [ELF] * 3)
    for _ in range(3):
        t.cast("Virulent Wound", *([ELF] if len(t.names(player=1)) > 1 else []))
    t.cast("Wurmquake")
    assert t.names().count("Phyrexian Wurm Token") == 2


def test_an_arsonist() -> None:
    t = Chooser(["Volatile Arsonist"], [], [ELF, GIANT])
    t.attack("Volatile Arsonist", picks=[ELF, THEM])
    assert t.names(player=1) == [GIANT] and t.life()[1] == 20 - 1 - t.size("Volatile Arsonist")[0]


# ---- What isn't understood ----


@pytest.mark.parametrize(
    "text",
    [
        "Destroy all enchantments, then return all cards in each graveyard destroyed this way to the battlefield.",
        "Exile three target cards from two opponents' graveyards.",
        "~ deals 2 damage to each of up to one target creature, up to one target player, and/or up to one target gizmo.",
    ],
)
def test_refused(text: str) -> None:
    refused(text, "Sorcery")
