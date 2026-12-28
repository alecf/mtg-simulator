"""Whole lines of single cards, and more effects that one card has, played. What is expected was
written from their text, the rulings, and the rules."""

import pytest
from test_rules_choices import Chooser, Mode, refused
from test_rules_single_how_many_and_most import size_of_library
from test_rules_single_mass_effects import against, hand
from test_rules_single_returned_and_counters import counters, my_next

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


# ---- What dies, and what is on it ----


@pytest.mark.parametrize(("who", "treasure"), [(ME, True), (THEM, False)])
def test_a_ghoul(who: T.Player, treasure: bool) -> None:
    t = Chooser(["The Ghoul, Gunslinger"], ["Doom Blade", "Murder"])
    t.cast("Murder", "The Ghoul, Gunslinger", who)
    assert ("Treasure Token" in t.names()) == treasure
    assert dict(t.game.observe(0).players[0 if treasure else 1].counters) == {"rad": 2}


def test_what_was_on_it() -> None:
    t = Chooser(["Ambitious Augmenter"], ["Giant Growth", "Divination", "Doom Blade", "Murder"])
    t.cast("Divination")
    assert counters(t, "Ambitious Augmenter") == {"+1/+1": 1}
    t.cast("Doom Blade", "Ambitious Augmenter")
    assert t.size("Fractal Token") == (1, 1)
    t = Chooser(["Ambitious Augmenter"], ["Shock"])
    t.cast("Shock", "Ambitious Augmenter")
    assert t.names() == []


def test_a_moon() -> None:
    t = Chooser(["Princess Yue"], ["Doom Blade", "Wasteland"])
    t.cast("Doom Blade", "Princess Yue")
    moon = t.the("Moon")
    assert set(moon.types) == {"Land"} and moon.supertypes == {"Legendary"} and moon.tapped
    assert moon.subtypes == ()


def test_only_dead_from_the_battlefield() -> None:
    t = against(
        {BEAR: 9}, [], ["Doom Blade", "Supper for Spiders"], theirs=[GIANT], their_graveyard=[ANGEL]
    )
    t.cast("Doom Blade")
    t.cast("Supper for Spiders")
    assert t.names() == [GIANT] and t.names("graveyard", 1) == [ANGEL]
    food = t.the(GIANT)
    assert set(food.types) == {"Artifact"} and food.subtypes == ("Food",)
    t.activate(GIANT)
    assert t.life() == (23, 20)


def test_what_curses_her() -> None:
    curse = "Curse of Opulence"
    t = Chooser(["Lynde, Cheerful Tormentor"], [curse, "Disenchant"])
    t.cast(curse, THEM)
    t.cast("Disenchant", curse)
    assert curse not in t.names()
    t.to("End")
    assert curse in t.names()
    t.to("Upkeep")
    t.to("End")
    before = t.drawn()
    t.to("Upkeep", curse)
    assert t.drawn() == before + 2


# ---- Exiled with it ----


def test_a_mirror_of_life() -> None:
    t = Chooser(["Mirror of Life Trapping", GIANT], [BEAR, ELF])
    t.cast(BEAR)
    assert t.names("exile") == [BEAR]
    t.cast(ELF)
    assert t.names("exile") == [ELF] and BEAR in t.names() and GIANT in t.names()


def test_an_inn() -> None:
    t = Chooser(["Hostile Hostel", *[ELF] * 3], graveyard=[BEAR])
    inn = "Creeping Inn"
    for _ in range(3):
        t.activate("Hostile Hostel", *([ELF] if t.names().count(ELF) > 1 else []))
        if "Hostile Hostel" in t.names():
            my_next(t, "PrecombatMain")
    assert inn in t.names() and not t.the(inn).tapped and counters(t, inn) == {}
    for n in (1, 2):
        my_next(t, "PrecombatMain")
        before = t.life()
        t.attack(inn, picks=[BEAR if n == 1 else ELF])
        assert t.life() == (before[0] + n, before[1] - n - 3)


# ---- Combat ----


@pytest.mark.parametrize(("party", "drawn"), [(False, 1), (True, 3)])
def test_a_thief(party: bool, drawn: int) -> None:
    crew = ["Soul Warden", "Goblin Raider", "Fugitive Wizard"] if party else [BEAR]
    t = Chooser(["The Destined Thief", *crew])
    t.attack("The Destined Thief", crew[0])
    assert t.drawn() == drawn and len(t.cards("graveyard")) == (0 if party else 1)


def test_two_dragons_and_one_of_them() -> None:
    t = Chooser(["Zurgo and Ojutai", "Shivan Dragon"], library={"Shock": 9})
    t.attack("Zurgo and Ojutai", "Shivan Dragon", picks=["Shock", "Shivan Dragon"])
    assert t.names("hand") == ["Shivan Dragon", "Shock"] and size_of_library(t) == 8


def test_wraiths() -> None:
    t = Chooser(["Witch-king, Sky Scourge", BEAR], library={"Shock": 9})
    t.attack("Witch-king, Sky Scourge", BEAR)
    assert t.names("exile") == ["Shock"] * 5
    assert len(casting(t, 0)) == 5


def test_a_sweep() -> None:
    t = Chooser([BEAR], ["Undercellar Sweep"])
    t.cast("Undercellar Sweep", yes=True)
    t.attack(BEAR)
    assert t.names().count("Soldier Token") == 2 and t.life()[1] == 20 - 2 - 2


def test_who_attacks_an_opponent_with_it() -> None:
    t = Chooser([BEAR, "Undercellar Sweep"])
    t.attack(BEAR)
    assert "Soldier Token" not in t.names()


def test_two_krakens() -> None:
    t = Chooser(["Runo Stromkirk", "Kraken Hatchling", BEAR], library={"Craw Wurm": 20})
    my_next(t, "PrecombatMain")
    k = "Krothuss, Lord of the Deep"
    assert k in t.names()
    t.attack(k, "Kraken Hatchling", BEAR, picks=["Kraken Hatchling"])
    assert t.names().count("Kraken Hatchling") == 3
    assert t.life()[1] == 20 - 3 - 2
    t = Chooser(["Runo Stromkirk", BEAR], library={"Craw Wurm": 20})
    my_next(t, "PrecombatMain")
    t.attack(k, BEAR)
    assert t.names().count(BEAR) == 2


def test_not_revealed() -> None:
    t = Chooser(["Runo Stromkirk"], library={BEAR: 20})
    my_next(t, "PrecombatMain")
    assert t.names() == ["Runo Stromkirk"]


def test_a_postman() -> None:
    t = Chooser(["Willie Lumpkin, Postman"], theirs=[BEAR])
    t.attack("Willie Lumpkin, Postman")
    assert t.drawn() == 1 and t.drawn(1) == 1
    asked = attackers_of_theirs(t)
    assert asked == []
    asked = attackers_of_theirs(t)
    assert asked == [BEAR]


def attackers_of_theirs(t: Chooser) -> list[str]:
    """Who could attack in the next turn of the other player."""
    names = {c.id: c.name for c in t.cards(player=1)}
    while t.game.observe(0).active == 1:
        t.game.submit(T.Choose(0)) if step(t) else t.answer([], True, False)
    while t.game.observe(0).active == 0:
        t.game.submit(T.Choose(0)) if step(t) else t.answer([], True, False)
    found: list[str] = []
    while t.game.observe(0).step != "End":
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            assert isinstance(d.kind, T.DeclareAttackers)
            found = [names[a] for a, whom in dict(d.kind.options).items() if whom]
        t.game.submit(T.Choose(0)) if step(t) else t.answer([], True, False)
    return found


def step(t: Chooser) -> bool:
    d = t.game.decision
    return d is not None and d.reason == "Priority"


def test_caits_card() -> None:
    t = Chooser(["Cait, Cage Brawler"], [ANGEL, GIANT], their_hand=[BEAR])
    t.attack("Cait, Cage Brawler", picks=[ANGEL])
    assert counters(t, "Cait, Cage Brawler") == {"+1/+1": 2}
    assert t.names("graveyard") == [ANGEL] and hand(t) == 1 and t.drawn(1) == 1
    t = Chooser(
        ["Cait, Cage Brawler"], ["Forest", GIANT], library={"Forest": 9}, their_hand=[ANGEL]
    )
    t.attack("Cait, Cage Brawler")
    mine = [c.name for c in t.cards("graveyard")]
    theirs = [c.name for c in t.cards("graveyard", 1)]
    assert (counters(t, "Cait, Cage Brawler") == {}) == (mine == ["Forest"] and theirs == [ANGEL])


def test_master_of_mirrors() -> None:
    t = Chooser(["Mirror-Style Master", BEAR, ELF, "Bonesplitter"])
    t.activate("Bonesplitter", BEAR)
    t.attack("Mirror-Style Master", BEAR, ELF)
    # Only the Bear is modified, and its copy isn't equipped.
    assert t.life()[1] == 20 - 3 - 4 - 1 - 2
    assert t.names().count(BEAR) == 1


def test_estinien() -> None:
    t = Chooser(["Estinien Varlineau", "Shivan Dragon"])
    t.attack("Estinien Varlineau", "Shivan Dragon")
    t.settle()
    # One opponent, however many hit.
    assert t.drawn() == 1 and t.life()[0] == 19
    t = Chooser(["Estinien Varlineau", BEAR])
    t.attack(BEAR)
    t.settle()
    assert t.drawn() == 0 and t.life()[0] == 20


def test_what_was_attached() -> None:
    t = Chooser(["Valduk, Keeper of the Flame", "Bonesplitter", "Leonin Scimitar", "Short Sword"])
    t.activate("Bonesplitter")
    t.activate("Leonin Scimitar")
    t.to("BeginCombat")
    assert t.names().count("Elemental Token") == 2
    t.to("End")
    assert "Elemental Token" not in t.names()


def test_paid_in_life() -> None:
    t = Chooser(["Hand of Vecna", BEAR], [GIANT, ELF, "Shock"])
    t.activate("Hand of Vecna")
    assert t.life() == (17, 20)
    t.to("BeginCombat")
    assert t.size(BEAR) == (5, 5)
    t = Chooser(["Hand of Vecna", BEAR], [GIANT])
    t.to("BeginCombat")
    assert t.size(BEAR) == (2, 2)


def test_auras_on_a_paladin() -> None:
    t = Chooser(["Timber Paladin"], ["Flight"] * 4)
    for n, size in enumerate([(1, 1), (3, 3), (5, 5), (10, 10), (10, 10)]):
        assert t.size("Timber Paladin") == size
        assert ("Vigilance" in t.keywords("Timber Paladin")) == (n >= 2)
        assert ("Trample" in t.keywords("Timber Paladin")) == (n >= 3)
        if n < 4:
            t.cast("Flight")


def test_lockjaw() -> None:
    t = Chooser(["Lockjaw, Slobbering Teleporter", BEAR], ["Divination"], [GIANT])
    t.cast("Divination")
    t.to("BeginCombat", BEAR)
    assert counters(t, "Lockjaw, Slobbering Teleporter") == {"+1/+1": 1}
    t.attack("Lockjaw, Slobbering Teleporter", BEAR)
    assert t.life()[1] == 20 - 2 - 2


# ---- Spells ----


def test_slime() -> None:
    dead = ["Shock", "Divination", BEAR, "Forest", "Bonesplitter"]
    t = Chooser([], ["Convert to Slime"], ["Fervor", ANGEL, "Darksteel Ingot"], graveyard=dead)
    t.cast("Convert to Slime", "Darksteel Ingot", ANGEL, "Fervor")
    # What is indestructible stays, and doesn't count.
    assert t.names(player=1) == ["Darksteel Ingot"] and t.size("Ooze Token") == (8, 8)
    t = Chooser([], ["Convert to Slime"], [ANGEL], graveyard=["Shock"])
    t.cast("Convert to Slime", ANGEL)
    assert t.names() == [] and t.names(player=1) == []


def test_tokens_were_destroyed_too() -> None:
    dead = ["Shock", "Divination", BEAR, "Forest", "Bonesplitter"]
    t = Chooser(["Oketra's Monument"], ["Convert to Slime", "Fated Infatuation"], graveyard=dead)
    t.cast("Convert to Slime", "Oketra's Monument")
    assert t.size("Ooze Token") == (3, 3)


def test_two_for_each() -> None:
    walkers = ["Liliana Vess", "Chandra Nalaar", "Garruk Wildspeaker"]
    t = Chooser(["Jace Beleren"], ["The Elderspell"], walkers)
    before = t.the("Jace Beleren").loyalty or 0
    t.cast("The Elderspell", *walkers[:2])
    assert t.names(player=1) == walkers[2:]
    assert (t.the("Jace Beleren").loyalty or 0) == before + 4


@pytest.mark.parametrize(("paid", "exiled"), [(0, 3), (3, 3)])
def test_a_wheel(paid: int, exiled: int) -> None:
    t = Chooser([], ["Wheel of Potential", BEAR, GIANT, ELF], their_hand=[ANGEL])
    t.cast("Wheel of Potential", paid)
    assert len(t.cards("exile")) == exiled and len(t.cards("exile", 1)) == 1
    assert hand(t, 0) == paid and hand(t) == paid
    assert not t.options(T.Cast, BEAR)


def test_nobody_exiles() -> None:
    t = Chooser([], ["Wheel of Potential", BEAR])
    t.cast("Wheel of Potential", 3, yes=False)
    assert t.names("hand") == [BEAR] and t.cards("exile") == []


def test_snow() -> None:
    t = Chooser([], ["Thermal Flux"], [BEAR])
    t.cast("Thermal Flux", Mode(0), BEAR)
    assert t.the(BEAR).supertypes == {"Snow"} and t.drawn() == 0
    t.to("Upkeep")
    assert t.the(BEAR).supertypes == set() and t.drawn() == 1


def test_aggression() -> None:
    t = Chooser([], ["Suspend Aggression"], [GIANT], library={"Shock": 9})
    t.cast("Suspend Aggression", GIANT)
    assert t.names("exile") == ["Shock"] and t.names("exile", 1) == [GIANT]
    assert casting(t, 0) == ["Shock"]
    t.to("Upkeep")
    t.to("PrecombatMain")
    while t.game.decision and t.game.decision.player == 0:
        t.game.submit(T.Choose(0))
    assert t.game.observe(0).active == 1


def casting(t: Chooser, player: int) -> list[str]:
    """What this player, who has priority, could cast from exile."""
    d = t.game.decision
    assert d and d.player == player and isinstance(d.kind, T.ChooseOne)
    names = {c.id: c.name for p in (0, 1) for c in t.cards("exile", p)}
    return [names[o.card] for o in d.kind.options if isinstance(o, T.Cast) and o.card in names]


def test_blades_of_heaven() -> None:
    t = Chooser(["Bonesplitter", "Leonin Scimitar", BEAR], ["Heavenly Blademaster"])
    t.activate("Bonesplitter")
    t.cast("Heavenly Blademaster", "Bonesplitter", "Leonin Scimitar")
    assert t.size("Heavenly Blademaster") == (6, 7) and t.size(BEAR) == (4, 4)


def test_an_exchange() -> None:
    t = Chooser([BEAR, ELF], ["Cultural Exchange"], [ANGEL, GIANT])
    t.cast("Cultural Exchange", ME, BEAR, ANGEL)
    assert t.names() == [ELF, ANGEL] and t.names(player=1) == [GIANT, BEAR]
    t = Chooser([BEAR, ELF], ["Cultural Exchange"], [ANGEL, GIANT])
    t.cast("Cultural Exchange", ME)
    assert t.names() == [ELF, BEAR]


def test_a_gift_of_him() -> None:
    t = Chooser([], ["Vislor Turlough"])
    t.cast("Vislor Turlough")
    assert t.names(player=1) == ["Vislor Turlough"]
    t = Chooser([], ["Vislor Turlough"])
    t.cast("Vislor Turlough", yes=False)
    assert t.names() == ["Vislor Turlough"]


@pytest.mark.parametrize(
    ("library", "x", "milled", "mine"), [({"Shock": 9}, 3, 3, []), ({GIANT: 9}, 3, 1, [GIANT])]
)
def test_a_helm(library: dict[str, int], x: int, milled: int, mine: list[str]) -> None:
    helm = "Helm of Obedience"
    t = against(library, [helm], [])
    t.activate(helm, x)
    assert size_of_library(t, 1) == 9 - milled
    assert t.names() == (mine or [helm])


def test_nothing_reaches_the_graveyard() -> None:
    """The process doesn't stop until the library is empty, as the ruling says."""
    t = against({GIANT: 9}, ["Helm of Obedience", "Leyline of the Void"], [])
    t.activate("Helm of Obedience", 1)
    assert size_of_library(t, 1) == 0 and len(t.cards("exile", 1)) == 9


def test_abeyance() -> None:
    t = Chooser(["Goblin Bombardment", ELF], ["Abeyance", "Shock", BEAR])
    t.cast("Abeyance", ME)
    assert not t.options(T.Cast, "Shock") and not t.options(T.Activate, "Goblin Bombardment")
    assert t.options(T.Cast, BEAR) and t.drawn() == 1
    t.cast(BEAR)
    assert BEAR in t.names()


def test_seize() -> None:
    t = Chooser([], ["Seize the Storm"], graveyard=["Shock", BEAR, "Divination"])
    t.cast("Seize the Storm")
    # With the spell itself, which has flashback, but isn't in exile.
    assert t.size("Elemental Token") == (3, 3)
    assert "Trample" in t.keywords("Elemental Token")


@pytest.mark.parametrize(("theirs", "life"), [([], 10), ([BEAR], 20)])
def test_a_skull(theirs: list[str], life: int) -> None:
    t = Chooser([], ["Skull Storm"], theirs)
    t.cast("Skull Storm")
    assert t.names(player=1) == [] and t.life() == (20, life)


def test_a_desert_becomes_a_creature() -> None:
    t = Chooser([ANGEL, "Desert", "Wasteland"], ["March from Velis Vel"])
    t.cast("March from Velis Vel", "Desert")
    assert t.names().count(ANGEL) == 2 and "Wasteland" in t.names()
    t.to("Upkeep")
    assert t.names() == sorted(["Desert", ANGEL, "Wasteland"])


# ---- Others ----


def test_doors() -> None:
    """One door is unlocked when it is cast, and the key opens the other."""
    t = Chooser(["Keys to the House"], ["Experimental Lab"], library={BEAR: 9})
    t.do(T.CastAs, "Experimental Lab // Staff Room")
    (made,) = [c for c in t.cards() if c.face_down]
    assert dict(made.counters) == {"+1/+1": 2, "trample": 1}
    (room,) = [c for c in t.cards() if "Room" in c.subtypes]
    assert room.unlocked == (True, False)
    t.activate("Keys to the House", nth=1)
    (room,) = [c for c in t.cards() if "Room" in c.subtypes]
    assert room.unlocked in ((True, True), (False, False))


@pytest.mark.parametrize("seed", range(1, 7))
def test_frenetic(seed: int) -> None:
    t = Chooser(["Frenetic Sliver"], seed=seed)
    t.activate("Frenetic Sliver")
    gone = "Frenetic Sliver" in t.names("graveyard")
    assert ("Frenetic Sliver" in t.names("exile")) != gone
    t.to("End")
    assert ("Frenetic Sliver" in t.names()) != gone


def test_a_war() -> None:
    t = Chooser([], ["The First Tyrannic War", "Endless One", BEAR])
    t.cast("The First Tyrannic War", "Endless One")
    assert counters(t, "Endless One") == {"+1/+1": 25}
    t = Chooser([], ["The First Tyrannic War", BEAR])
    t.cast("The First Tyrannic War", BEAR)
    assert counters(t, BEAR) == {}


def test_a_toad_rider() -> None:
    t = Chooser(["Tatsunari, Toad Rider"], ["Fervor", "Glorious Anthem"], [GIANT, "Wind Drake"])
    t.cast("Fervor")
    assert t.the("Keimi").power == 3 and t.life() == (20, 20)
    t.cast("Glorious Anthem")
    assert t.names().count("Keimi") == 1 and t.life() == (21, 19)
    t.activate("Tatsunari, Toad Rider")


def test_profaned() -> None:
    t = Chooser([GIANT], ["Profaner of the Dead"], [BEAR, "Craw Wurm", GIANT])
    t.cast("Profaner of the Dead", GIANT)
    assert t.names(player=1) == ["Craw Wurm", GIANT] and hand(t) == 1


def test_omarthis() -> None:
    t = Chooser([], ["Omarthis, Ghostfire Initiate", "Doom Blade", "Murder"])
    t.cast("Omarthis, Ghostfire Initiate", 3)
    t.cast("Murder", "Omarthis, Ghostfire Initiate")
    assert sum(c.face_down for c in t.cards()) == 3 and t.drawn() == 3


# ---- What isn't understood ----


@pytest.mark.parametrize(
    "text",
    [
        "As long as this creature is enchanted by exactly four Auras, it has base power and toughness 5/5 and vigilance.",
        "Whenever a creature enters, if it was cast, exile it, then return each card exiled with this creature.",
    ],
)
def test_refused(text: str) -> None:
    refused(text)
