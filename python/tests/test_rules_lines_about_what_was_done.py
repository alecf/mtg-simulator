"""What hangs on what was done, dealt, cast, or spent before, played. What is expected was written from
the texts, the rulings, and the rules."""

import pytest
from test_rules_choices import Chooser, Mode, new, refused
from test_rules_lines_counters_and_attached import casting
from test_rules_single_mass_effects import Finder, against, hand
from test_rules_single_returned_and_counters import counters, my_next

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


# ---- Spells cast and copied ----


def test_not_their_first_spell() -> None:
    t = Chooser([], ["Curse of Shaken Faith", "Shock", "Divination", "Giant Growth"], [BEAR])
    t.cast("Curse of Shaken Faith", ME)
    t.cast("Shock", THEM)
    assert t.life() == (18, 18)  # The Aura was the first.
    t.cast("Divination")
    assert t.life() == (16, 18)


def test_a_quest_for_copies() -> None:
    t = Chooser(["Kalamax, the Stormsire"], ["Twincast", "Shock", "Lightning Bolt"])
    t.cast("Shock", THEM)
    assert counters(t, "Kalamax, the Stormsire") == {} and t.life() == (20, 18)
    t = Chooser(["Kalamax, the Stormsire"], ["Shock"])
    t.attack("Kalamax, the Stormsire")
    t.cast("Shock", THEM, THEM)
    assert counters(t, "Kalamax, the Stormsire") == {"+1/+1": 1}
    assert t.life() == (20, 20 - 4 - 4)


def test_magecraft() -> None:
    t = Chooser(
        ["Extus, Oriq Overlord"], ["Divination"], graveyard=[BEAR, "Isamaru, Hound of Konda"]
    )
    t.cast("Divination")
    assert BEAR in t.names("hand") and t.names("graveyard") == [
        "Divination",
        "Isamaru, Hound of Konda",
    ]


@pytest.mark.parametrize(("spell", "tokens", "life"), [("Shock", 0, 18), ("Tidings", 1, 20)])
def test_a_thunder_conductor(spell: str, tokens: int, life: int) -> None:
    t = Chooser(["Zaffai, Thunder Conductor"], [spell])
    t.cast(spell, *([THEM] if spell == "Shock" else []))
    assert t.names().count("Elemental Token") == tokens and t.life() == (20, life)


@pytest.mark.parametrize(("top", "lands", "life"), [("Forest", 1, 20), ("Lightning Bolt", 0, 17)])
def test_an_oracle(top: str, lands: int, life: int) -> None:
    t = Chooser(["Jadzi, Oracle of Arcavios"], ["Opportunity"], library={top: 20})
    t.cast("Opportunity", ME, *([top, THEM] if life == 17 else []))
    assert len(t.cards()) == 25 + 1 + lands and t.life() == (20, life)


def test_two_for_one_spell() -> None:
    t = Chooser(["Mizzix, Replica Rider"], ["Shock"])
    t.cast("Shock", THEM)
    assert t.life() == (20, 18)


def test_golems() -> None:
    t = Chooser([], ["Precursor Golem", "Giant Growth"], [BEAR])
    t.cast("Precursor Golem")
    assert t.names().count("Golem Token") == 2
    t.cast("Giant Growth", "Precursor Golem")
    assert sorted((c.power, c.toughness) for c in t.cards() if "Golem" in c.name) == [(6, 6)] * 3


def test_not_for_another() -> None:
    t = Chooser(["Precursor Golem", "Bottle Gnomes"], ["Giant Growth"], [BEAR])
    t.cast("Giant Growth", BEAR)
    assert t.size("Precursor Golem") == (3, 3) and t.size(BEAR) == (5, 5)


def test_radiated() -> None:
    t = Chooser([BEAR], ["Shock", "Radiate"], [ELF, GIANT])
    t.game.submit(T.Choose(t.options(T.Cast, "Shock")[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([BEAR], True, False)
    t.cast("Radiate")
    # Each other creature and each player.
    assert t.names() == [] and t.names(player=1) == [GIANT] and t.life() == (18, 18)


def test_a_howl() -> None:
    t = Chooser([], ["Howl of the Horde", "Shock"])
    t.cast("Howl of the Horde")
    t.cast("Shock", THEM, THEM)
    assert t.life() == (20, 16)
    t = Chooser([BEAR], ["Howl of the Horde", "Shock"])
    t.attack(BEAR)
    t.cast("Howl of the Horde")
    t.cast("Shock", THEM, THEM, THEM)
    assert t.life() == (20, 18 - 6)


def test_it_cant_be_copied() -> None:
    t = Chooser([], ["Choreographed Sparks", "Twincast", "Shock"])
    t.game.submit(T.Choose(t.options(T.Cast, "Shock")[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([THEM], True, False)
    t.cast("Choreographed Sparks", Mode(0), THEM)
    assert t.life() == (20, 16)


def test_a_copy_for_a_turn() -> None:
    t = Chooser([], [BEAR, "Choreographed Sparks"])
    t.game.submit(T.Choose(t.options(T.Cast, BEAR)[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.cast("Choreographed Sparks", Mode(1))
    assert t.names().count(BEAR) == 2
    t.to("End")
    t.settle()
    assert t.names().count(BEAR) == 1


def test_words_that_live_on() -> None:
    t = Chooser(["Oskar, Rubbish Reclaimer"], ["Tormenting Voice", "Shock"])
    t.cast("Tormenting Voice", "Shock", THEM)
    assert t.life() == (20, 18)
    assert t.names("graveyard") == ["Shock", "Tormenting Voice"]


def test_sentinels() -> None:
    t = Chooser(["Sentinel Tower"], ["Divination", "Shock", BEAR])
    t.cast("Divination", THEM)
    assert t.life() == (20, 19)
    t.cast(BEAR)
    t.cast("Shock", THEM, THEM)
    assert t.life() == (20, 19 - 2 - 2)


# ---- Damage ----


def test_more_than_three() -> None:
    t = Chooser(["Spinneret and Spiderling"], ["Giant Growth"], library={"Shock": 9})
    t.attack("Spinneret and Spiderling")
    assert t.names("exile") == []
    my_next(t, "PrecombatMain")
    t.cast("Giant Growth", "Spinneret and Spiderling")
    t.attack("Spinneret and Spiderling")
    assert t.names("exile") == ["Shock"]


def test_not_in_combat() -> None:
    t = Chooser(["Chandra's Spitfire"], ["Shock"])
    t.attack("Chandra's Spitfire")
    assert t.size("Chandra's Spitfire") == (1, 3)
    t.cast("Shock", THEM)
    assert t.size("Chandra's Spitfire") == (4, 3)


def test_rogues_mill() -> None:
    t = against({BEAR: 20}, ["Anowon, the Ruin Thief", "Invisible Stalker"], [])
    t.attack("Anowon, the Ruin Thief", "Invisible Stalker")
    assert t.life()[1] == 16 and t.names("graveyard", 1) == [BEAR] * 4 and t.drawn() == 1


def test_noncombat_damage_equal_to_toughness() -> None:
    t = Chooser(["Taii Wakeen, Perfect Shot"], ["Shock", "Shock"], [BEAR, GIANT])
    t.cast("Shock", BEAR)
    assert t.drawn() == 1
    t.cast("Shock", GIANT)
    assert t.drawn() == 1


def test_base_power() -> None:
    t = Chooser(["Curie, Emergent Intelligence"], ["Giant Growth"])
    t.cast("Giant Growth", "Curie, Emergent Intelligence")
    t.attack("Curie, Emergent Intelligence")
    assert t.drawn() == 1 and t.life()[1] == 16


def test_a_changed_zombie() -> None:
    t = Chooser(["Jason Bright, Glowing Prophet", "Walking Corpse"], ["Murder"])
    t.cast("Murder", "Walking Corpse")
    assert t.drawn() == 0
    t = Chooser(["Jason Bright, Glowing Prophet", "Walking Corpse"], ["Murder", "Giant Growth"])
    t.cast("Giant Growth", "Walking Corpse")
    t.cast("Murder", "Walking Corpse")
    assert t.drawn() == 1


def test_molten() -> None:
    t = Chooser([ANGEL], ["Molten Disaster"], [BEAR, GIANT])
    t.cast("Molten Disaster", 3)
    assert t.life() == (17, 17) and t.names() == [ANGEL] and t.names(player=1) == []


def test_a_fight_of_equals() -> None:
    t = Chooser(["Boxing Ring"], [BEAR, GIANT], [ELF, "Balduvian Bears"])
    assert not t.options(T.Activate, "Boxing Ring")
    t.cast(GIANT)
    assert not t.options(T.Activate, "Boxing Ring")
    t.cast(BEAR, "Balduvian Bears")
    assert t.names() == ["Boxing Ring", GIANT] and t.names(player=1) == [ELF]


# ---- Counters ----


def test_a_diviner() -> None:
    t = Chooser(["Soul Diviner", BEAR], ["Triskelion"])
    assert not t.options(T.Activate, "Soul Diviner")
    t.cast("Triskelion")
    t.activate("Soul Diviner")
    assert t.drawn() == 1 and counters(t, "Triskelion") == {"+1/+1": 2}


def test_shifted() -> None:
    t = Chooser([BEAR], ["Bioshift", "Triskelion"], [GIANT])
    t.cast("Triskelion")
    t.cast("Bioshift", "Triskelion", BEAR, 2)
    assert counters(t, "Triskelion") == {"+1/+1": 1} and counters(t, BEAR) == {"+1/+1": 2}


def test_control_for_counters() -> None:
    t = Chooser(["Simic Manipulator"], [BEAR, GIANT], [ELF])
    assert not t.options(T.Activate, "Simic Manipulator")
    t.cast(BEAR)
    assert counters(t, "Simic Manipulator") == {"+1/+1": 1}
    t.activate("Simic Manipulator", ELF)
    assert ELF in t.names() and counters(t, "Simic Manipulator") == {}


def test_a_willow() -> None:
    t = Chooser([], ["Reaping Willow"], graveyard=[BEAR, ANGEL])
    t.cast("Reaping Willow")
    assert counters(t, "Reaping Willow") == {"-1/-1": 2}
    t.activate("Reaping Willow")
    assert BEAR in t.names() and counters(t, "Reaping Willow") == {}
    assert not t.options(T.Activate, "Reaping Willow")


def test_no_poison() -> None:
    t = Chooser(["Darksteel Angel", BEAR], ["Scar"])
    t.cast("Scar", BEAR)
    assert counters(t, BEAR) == {}


# ---- Permanents that become something ----


def test_a_scout() -> None:
    k = "Kellan, Planar Trailblazer"
    t = Chooser([k], library={"Shock": 20})
    t.activate(k, nth=1)
    assert "DoubleStrike" not in t.keywords(k)
    t.activate(k)
    assert t.the(k).subtypes == ("Human", "Faerie", "Detective")
    t.activate(k, nth=1)
    assert t.the(k).subtypes == ("Human", "Faerie", "Rogue") and t.size(k) == (3, 2)
    t.attack(k)
    assert t.names("exile") == ["Shock"] * 2 and t.life()[1] == 14


def test_kaldra() -> None:
    parts = ["Helm of Kaldra", "Sword of Kaldra", "Shield of Kaldra"]
    for name, text in zip(parts[1:], ("Equipped creature gets +5/+5.\n", ""), strict=True):
        new(name, f"{text}Equip {{4}}", "Legendary Artifact — Equipment")
    t = Chooser(parts[:2])
    t.activate("Helm of Kaldra")
    assert t.names() == sorted(parts[:2])
    t = Chooser(parts)
    t.activate("Helm of Kaldra")
    assert t.size("Kaldra") == (9, 9) and "Haste" in t.keywords("Kaldra")


def test_type_other_than_wall() -> None:
    t = Chooser(["Imagecrafter"], [], [BEAR])
    t.activate("Imagecrafter", BEAR, "Elf")
    assert t.the(BEAR).subtypes == ("Elf",)


def test_an_ideal() -> None:
    t = Chooser(["Arbiter of the Ideal"], library={BEAR: 20})
    t.attack("Arbiter of the Ideal")
    my_next(t, "PrecombatMain")
    assert set(t.the(BEAR).types) == {"Creature", "Enchantment"}
    assert counters(t, BEAR) == {"manifestation": 1}


def test_flooded() -> None:
    t = Chooser(["Quicksilver Fountain"], ["Naturalize"])
    my_next(t, "Upkeep")
    flooded = [c for c in t.cards() if dict(c.counters).get("flood")]
    assert len(flooded) == 1 and flooded[0].subtypes == ("Island",)


# ---- From elsewhere ----


def test_a_golem_for_a_golem() -> None:
    t = Chooser(["Scrap Welder", "Bonesplitter", "Triskelion"], graveyard=["Bottle Gnomes"])
    t.activate("Scrap Welder", 6, "Bottle Gnomes")
    assert "Bottle Gnomes" in t.names() and "Haste" in t.keywords("Bottle Gnomes")
    t = Chooser(["Scrap Welder", "Bonesplitter"], graveyard=["Bottle Gnomes"])
    assert not t.options(T.Activate, "Scrap Welder")


def test_what_comes_from_the_graveyard() -> None:
    dead = ["Prized Amalgam", BEAR]
    t = Chooser(["Breathless Knight"], ["Reanimate", GIANT], graveyard=dead)
    t.cast(GIANT)
    assert counters(t, "Breathless Knight") == {}
    t.cast("Reanimate", BEAR)
    assert counters(t, "Breathless Knight") == {"+1/+1": 1}
    t.to("End")
    t.settle()
    assert t.the("Prized Amalgam").tapped and counters(t, "Breathless Knight") == {"+1/+1": 2}


def test_not_from_the_hand() -> None:
    t = Chooser([], [GIANT], graveyard=["Prized Amalgam"])
    t.cast(GIANT)
    t.to("End")
    t.settle()
    assert t.names("graveyard") == ["Prized Amalgam"]


def test_a_journey() -> None:
    t = Chooser([], ["Extraordinary Journey"], [BEAR, GIANT, ELF])
    t.cast("Extraordinary Journey", 2, BEAR, GIANT)
    assert t.names(player=1) == [ELF] and sorted(t.names("exile", 1)) == [GIANT, BEAR]
    assert t.drawn() == 0


def test_a_pharaoh() -> None:
    t = Chooser([], [], [BEAR], graveyard=["Vengeful Pharaoh"])
    t.to("End")
    while True:
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(BEAR).id: ME}))
        elif t.life()[0] < 20 and not t.game.observe(0).stack:
            break
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert t.life()[0] == 18 and t.names(player=1) == [] and t.names("graveyard") == []


def test_a_dungeon_warden() -> None:
    t = Chooser(["Grenzo, Dungeon Warden"], library={BEAR: 20})
    t.activate("Grenzo, Dungeon Warden")
    assert BEAR in t.names()
    t = Chooser(["Grenzo, Dungeon Warden"], library={GIANT: 20})
    t.activate("Grenzo, Dungeon Warden")
    assert t.names("graveyard") == [GIANT]


def test_kinship() -> None:
    t = Chooser(["Leaf-Crowned Elder"], library={"Fauna Shaman": 20})
    t.to("End")
    t.to("Upkeep")
    t.to("End")
    t.to("Upkeep", "Fauna Shaman")
    assert "Fauna Shaman" in t.names()
    t = Chooser(["Leaf-Crowned Elder"], library={BEAR: 20})
    my_next(t, "Upkeep")
    assert BEAR not in t.names()


def cast_for(t: Chooser, name: str, other_cost: bool, *picks: object) -> None:
    """Cast it for its mana cost, or for the other one."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    assert t.game.decision and t.game.decision.reason == "WhichCost"
    t.game.submit(T.Choose(int(other_cost)))
    t.settle(*picks)


@pytest.mark.parametrize(("other_cost", "theirs", "held"), [(False, 0, 2), (True, 1, 1)])
def test_four_lands(other_cost: bool, theirs: int, held: int) -> None:
    t = Chooser([], ["Verdant Mastery"], library={"Forest": 20})
    t.__class__ = Finder
    cast_for(t, "Verdant Mastery", other_cost)
    assert (len(t.cards()), len(t.cards(player=1)), hand(t, 0)) == (27, 25 + theirs, held)


def test_beneath() -> None:
    t = Chooser([], ["Unexpectedly Absent"], [BEAR])
    t.cast("Unexpectedly Absent", 0, BEAR)
    assert t.names(player=1) == [] and t.drawn(1) == -1


# ---- Costs ----


def test_shoal() -> None:
    t = Chooser([BEAR], ["Blazing Shoal", "Shivan Dragon"])
    cast_for(t, "Blazing Shoal", True, BEAR)
    assert t.size(BEAR) == (8, 2) and t.names("exile") == ["Shivan Dragon"]


def test_standing_still() -> None:
    t = Chooser(["Standstill"], [BEAR])
    t.cast(BEAR)
    assert t.names() == [BEAR] and t.drawn(1) == 3 and t.drawn() == 0


def test_an_enormous_dragon() -> None:
    t = Chooser(["Draco"])
    my_next(t, "Upkeep")
    assert "Draco" in t.names()


def test_a_tenth() -> None:
    t = Chooser([], ["Legate Lanius, Caesar's Ace"], [BEAR] * 11)
    t.cast("Legate Lanius, Caesar's Ace")
    assert len(t.names(player=1)) == 9
    assert counters(t, "Legate Lanius, Caesar's Ace") == {"+1/+1": 2}


def test_a_prime() -> None:
    t = Chooser(["Zimone, All-Questioning"], ["Forest"])
    t.to("End")
    t.settle()
    assert "Primo, the Indivisible" not in t.names()  # No land has entered.
    for lands, there in ((3, True), (4, False)):
        t = Chooser(["Zimone, All-Questioning", *["Wastes"] * lands], ["Forest"])
        t.land("Forest")
        t.to("End")
        t.settle()
        assert ("Primo, the Indivisible" in t.names()) == there
        if there:
            assert t.size("Primo, the Indivisible") == (29, 29)


def test_items_that_were_hidden() -> None:
    t = Chooser([], ["Goblin Game"])
    t.cast("Goblin Game", 1, 5)
    # They hid five and I one: I lose half of 19, rounded up.
    assert t.life() == (9, 15)
    t = Chooser([], ["Goblin Game"])
    t.cast("Goblin Game", 2, 2)
    assert t.life() == (9, 9)


def test_who_has_the_greatest() -> None:
    t = against({GIANT: 20}, [BEAR], ["Timesifter"])
    t.cast("Timesifter")
    t.to("End")
    t.to("Upkeep")
    t.settle()
    assert t.names("exile", 1) == [GIANT]


def test_what_is_refused() -> None:
    refused("Counter target spell unless its controller pays {X}.", "Instant")
    refused("Whenever a source you control deals damage equal to its power, draw a card.")


# ---- Bids ----


@pytest.mark.parametrize(
    ("bids", "life", "whose"),
    [((0,), (20, 20), 0), ((3, 0), (20, 17), 1), ((3, 2, 0), (15, 20), 0)],
)
def test_an_illicit_auction(bids: tuple[int, ...], life: tuple[int, int], whose: int) -> None:
    t = Chooser([], ["Illicit Auction"], [BEAR])
    t.cast("Illicit Auction", BEAR, *bids)
    assert t.life() == life and BEAR in t.names(player=whose)


@pytest.mark.parametrize(
    ("bids", "life", "countered"),
    [((0,), (19, 20), True), ((1, 0), (20, 18), False), ((1, 1, 0), (17, 20), True)],
)
def test_a_contest(bids: tuple[int, ...], life: tuple[int, int], countered: bool) -> None:
    t = Chooser([], ["Mages' Contest"], their_hand=[BEAR])
    t.to("End")
    while t.game.observe(0).step != "PrecombatMain":
        t.game.submit(T.Choose(0))
    t.game.submit(T.Choose(t.options(T.Cast, BEAR)[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.game.submit(T.Choose(0))
    t.cast("Mages' Contest", *bids)
    assert t.life() == life and (BEAR not in t.names(player=1)) == countered


def test_a_reward_for_pain() -> None:
    t = Chooser([], ["Pain's Reward"])
    t.cast("Pain's Reward", 2, 30, 0)
    assert t.life()[1] <= 0 and t.game.outcome is not None
    t = Chooser([], ["Pain's Reward"])
    t.cast("Pain's Reward", 2, 0)
    assert t.life() == (18, 20) and t.drawn() == 4 and t.drawn(1) == 0


# ---- Of the second batch ----


def test_etrata() -> None:
    t = Chooser(["Etrata, Deadly Fugitive"], library={"Shock": 20})
    t.attack("Etrata, Deadly Fugitive")
    down = [c for c in t.cards() if c.face_down]
    assert len(down) <= 1


def test_a_valkyrie() -> None:
    t = Chooser([], ["Ethereal Valkyrie", GIANT, "Forest"])
    t.cast("Ethereal Valkyrie", GIANT)
    assert t.drawn() == 1 and len(t.cards("exile")) == 1
    assert casting(t, 0) == []
    my_next(t, "PrecombatMain")
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    (exiled,) = t.cards("exile")
    assert [o for o in d.kind.options if getattr(o, "card", None) == exiled.id]


def test_lilah() -> None:
    t = Chooser(["Lilah, Undefeated Slickshot"], ["Lightning Helix", "Shock"])
    t.cast("Shock", THEM)
    t.cast("Lightning Helix", THEM)
    assert t.names("exile") == ["Lightning Helix"] and t.names("graveyard") == ["Shock"]
    assert t.life() == (23, 15) and casting(t, 0) == []
    my_next(t, "PrecombatMain")
    assert casting(t, 0) == ["Lightning Helix"]


def test_foretold_soldier() -> None:
    t = Chooser(["The Foretold Soldier"])
    t.attack("The Foretold Soldier")
    assert t.names() == [] and len(t.cards("exile")) == 1


def test_a_kraken() -> None:
    t = Chooser(["Reservoir Kraken"], [], [BEAR])
    t.to("BeginCombat")
    assert t.the(BEAR).tapped and t.the("Reservoir Kraken").tapped
    assert t.names().count("Fish Token") == 1
    t = Chooser(["Reservoir Kraken"])
    t.to("BeginCombat")
    assert not t.the("Reservoir Kraken").tapped and "Fish Token" not in t.names()


def test_a_performer() -> None:
    t = Chooser([], ["Shock", "Radiant Performer"], [BEAR, GIANT])
    t.game.submit(T.Choose(t.options(T.Cast, "Shock")[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([THEM], True, False)
    t.cast("Radiant Performer")
    assert t.life() == (18, 18) and t.names(player=1) == [GIANT]
    assert t.names() == []  # It can be one of those itself.


def test_agrus() -> None:
    t = Chooser(["Agrus Kos, Eternal Soldier", BEAR, ELF, "Bonesplitter"])
    t.activate("Bonesplitter", "Agrus Kos, Eternal Soldier")
    assert t.the("Bonesplitter")


def test_with_no_abilities() -> None:
    t = Chooser(["Jasmine Boreal of the Seven", BEAR], [], [ELF, GIANT, ANGEL])
    while t.game.decision and t.game.decision.reason != "Blockers":
        d = t.game.decision
        attack = T.Attack({t.the(BEAR).id: THEM})
        t.game.submit(attack if d.reason == "Attackers" else T.Choose(0))
    assert t.game.decision and isinstance(t.game.decision.kind, T.DeclareBlockers)
    assert {b for b, _ in t.game.decision.kind.pairs} == {t.the(GIANT).id}


def test_two_colors() -> None:
    t = Chooser(["Obosh, the Preypiercer", ELF, BEAR])
    t.attack(ELF, BEAR)
    assert t.life() == (20, 20 - 2 - 2)


def test_jareds_kavu() -> None:
    j = "Jared Carthalion"
    t = Chooser([], [j], graveyard=["Lightning Helix"])
    t.cast(j)
    t.activate(j)
    assert t.size("Kavu Token") == (3, 3) and len(t.the("Kavu Token").colors) == 5


def test_prelate() -> None:
    t = Chooser([], ["Sanctum Prelate", "Shock", ELF, "Divination"])
    t.cast("Sanctum Prelate", 1)
    assert not t.options(T.Cast, "Shock")
    assert t.options(T.Cast, ELF) and t.options(T.Cast, "Divination")


def test_side_door() -> None:
    m, k = "Isamaru, Hound of Konda", "Key to the Side-Door"
    assert len(Chooser([k, m], [BEAR]).options(T.Activate, k)) == 1
    t = Chooser([k, m], [m])
    t.activate(k, nth=1)
    assert t.drawn() == 2 and t.names("graveyard") == [m]


def test_a_cultist() -> None:
    t = Chooser([], ["Triskelion", "Mutated Cultist", GIANT])
    t.cast("Triskelion")
    t.cast("Mutated Cultist", "Triskelion")
    assert "Triskelion" in t.names() or "Triskelion" in t.names("graveyard")
    before = sum(not c.tapped for c in t.cards())
    t.cast(GIANT)
    assert before + 1 - sum(not c.tapped for c in t.cards()) == 1


def test_ones() -> None:
    b = "Bess, Soul Nourisher"
    t = Chooser([b, "Soul Warden"], [ELF, BEAR])
    t.cast(BEAR)
    assert counters(t, b) == {}
    t.cast(ELF)
    assert counters(t, b) == {"+1/+1": 1}
    t.attack(b)
    assert t.size("Soul Warden") == (2, 2) and t.size(BEAR) == (2, 2)


@pytest.mark.parametrize("pays", [True, False])
def test_a_proctor(pays: bool) -> None:
    t = Chooser(["Strict Proctor"], ["Elvish Visionary"])
    t.cast("Elvish Visionary", yes=pays)
    assert t.drawn() == int(pays)


def test_a_tyrant() -> None:
    t = Chooser(["Spinerock Tyrant"], ["Shock"], [GIANT, ANGEL])
    t.cast("Shock", GIANT, ANGEL)
    assert counters(t, ANGEL) == {"-1/-1": 2} and counters(t, GIANT) == {"-1/-1": 2}


def test_a_pilgrim() -> None:
    a = "Ashling the Pilgrim"
    t = Chooser([a, ANGEL], [], [BEAR])
    t.activate(a)
    t.activate(a)
    assert counters(t, a) == {"+1/+1": 2}
    t.activate(a)
    assert t.life() == (17, 17) and t.names() == [ANGEL] and t.names(player=1) == []


def test_every_seven() -> None:
    d = "Dark Matter Manipulator"
    for n, power in ((6, 1), (7, 3), (13, 3), (14, 5)):
        assert Chooser([d], graveyard=["Shock"] * n).size(d) == (power, 2)


def test_overflow() -> None:
    o = "Hoarder's Overflow"
    t = Chooser([], [o, GIANT, "Shock"])
    t.cast(o)
    assert counters(t, o) == {"stash": 1}
    t.cast(GIANT)
    assert counters(t, o) == {"stash": 2}
    t.activate(o)
    assert t.drawn() == 2 and "Shock" in t.names("graveyard")


@pytest.mark.parametrize(("what", "copies"), [(BEAR, 1), ("Fervor", 1), ("Pacifism", 0)])
def test_a_slayer(what: str, copies: int) -> None:
    k = "Kaya, Intangible Slayer"
    t = Chooser(
        [],
        [k, *([what] if copies == 0 else [])],
        [BEAR, *([what] if copies and what != BEAR else [])],
    )
    if not copies:
        t.cast(what, BEAR)
    t.cast(k)
    t.activate(k, what, nth=2)
    mine = [c for c in t.cards() if c.name == what]
    assert len(mine) == copies
    if copies:
        assert (mine[0].power, mine[0].toughness) == (1, 1) and "Creature" in mine[0].types


def test_a_mary() -> None:
    m = "Typhoid Mary, Fractured"
    t = Chooser([m], ["Tormenting Voice", "Shock"])
    t.cast("Tormenting Voice")
    t.attack(m, picks=[Mode(0)])
    assert "Treasure Token" in t.names()
    t = Chooser([m])
    t.attack(m)
    assert ("Treasure Token" in t.names()) + t.drawn() + (t.life()[0] - 20) // 2 == 1


def test_a_sentinel() -> None:
    e = "Embermouth Sentinel"
    for dragon in (False, True):
        t = Chooser(["Shivan Dragon"] if dragon else [], [e])
        t.__class__ = Finder
        t.cast(e)
        assert len(t.cards()) == 26 + 2 * dragon


def test_a_tale() -> None:
    t = Chooser([], ["The Tale of Tamiyo"], library={"Forest": 9})
    t.cast("The Tale of Tamiyo")
    # Two lands, a card drawn, and so on, until there is no pair.
    assert len(t.cards("graveyard")) == 6 and len(t.cards("hand")) == 3


@pytest.mark.parametrize("seed", range(1, 5))
def test_a_gambit(seed: int) -> None:
    t = Chooser([BEAR], ["Desperate Gambit"], seed=seed)
    t.cast("Desperate Gambit", BEAR)
    t.attack(BEAR)
    assert t.life()[1] in (16, 20)


def test_a_relay() -> None:
    t = Chooser([], ["Galvanic Relay"], library={"Shock": 20})
    t.cast("Galvanic Relay")
    assert casting(t, 0) == []
    t.to("End")
    t.to("PrecombatMain")
    while t.game.decision and t.game.decision.player == 1:
        t.game.submit(T.Choose(0))
    assert casting(t, 0) == []
    t.to("End")
    t.to("Upkeep")
    assert casting(t, 0) == ["Shock"]


def test_ways() -> None:
    t = Chooser([], ["The Parting of the Ways"], library={GIANT: 20})
    t.cast("The Parting of the Ways")
    assert [dict(c.counters) for c in t.cards("exile")] == [{"time": 4}] * 5


def test_emergency() -> None:
    t = Chooser([], ["Emergency Powers", BEAR], their_hand=[GIANT], graveyard=[ELF])
    t.cast("Emergency Powers")
    assert t.names("exile") == ["Emergency Powers"] and t.names("graveyard") == []
    assert hand(t, 0) == 7 and hand(t) == 7


def test_a_ride() -> None:
    t = Chooser([GIANT], ["Ride Down"], [BEAR])
    mine, theirs = t.the(GIANT).id, t.the(BEAR).id
    while True:
        d = t.game.decision
        assert d
        if t.game.observe(0).step == "DeclareBlockers" and d.reason == "Priority":
            break
        if d.reason == "Attackers":
            t.game.submit(T.Attack({mine: THEM}))
        elif d.reason == "Blockers":
            t.game.submit(T.Block({theirs: (mine,)}))
        else:
            t.game.submit(T.Choose(0))
    t.cast("Ride Down")
    t.to("PostcombatMain")
    assert t.life()[1] == 17


def test_more_lands() -> None:
    t = Chooser([], ["Spiteful Repossession"], ["Wastes"] * 3)
    t.cast("Spiteful Repossession")
    assert t.life() == (20, 17) and t.names().count("Treasure Token") == 3
    t = Chooser(["Wastes"], ["Spiteful Repossession"])
    t.cast("Spiteful Repossession")
    assert t.life() == (20, 20) and "Treasure Token" not in t.names()


def test_a_party() -> None:
    v = "Vault 101: Birthday Party"
    t = Chooser([], [v, "Bonesplitter"])
    t.cast(v)
    t.to("End")
    t.to("Upkeep")
    t.to("End")
    t.to("PrecombatMain", "Bonesplitter", "Human Soldier Token")
    assert t.size("Human Soldier Token") == (3, 1)


@pytest.mark.parametrize("seed", range(1, 7))
def test_redirected(seed: int) -> None:
    t = Chooser([], [GIANT, "Gale's Redirection"], seed=seed)
    t.game.submit(T.Choose(t.options(T.Cast, GIANT)[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.cast("Gale's Redirection")
    assert t.names("exile") == [GIANT] and casting(t, 0) == [GIANT]


def test_a_spellbook() -> None:
    w = "Wizard's Spellbook"
    t = Chooser([w], graveyard=["Shock"])
    t.activate(w, "Shock")
    assert t.names("exile") == ["Shock"]
