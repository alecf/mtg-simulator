"""Effects that one card has, played. What is expected was written from their text and the rules."""

import pytest
from test_library import LANDS, LIBRARY
from test_rules_choices import Chooser, Mode, refused
from test_rules_single_mass_effects import Finder, against, hand

from mtg_sim import Game, Position, Side
from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


# ---- Libraries and hands ----


@pytest.mark.parametrize(("theirs", "found"), [([], 1), (["Wasteland"], 2)])
def test_one_plains_or_two(theirs: list[str], found: int) -> None:
    t = Finder([], ["Tithe"], theirs)
    t.cast("Tithe", THEM)
    assert t.names("hand") == [] and len(t.cards("hand")) == found


@pytest.mark.parametrize(
    ("top", "tokens", "life", "lands"),
    [(BEAR, 1, 20, 25), ("Shock", 0, 22, 25), ("Island", 0, 20, 26)],
)
def test_what_is_in_the_satchel(top: str, tokens: int, life: int, lands: int) -> None:
    t = Chooser(["Druidic Satchel"], library={top: 20})
    t.activate("Druidic Satchel")
    assert t.names().count("Saproling Token") == tokens and t.life() == (life, 20)
    assert len(t.cards()) == lands + 1 + tokens


@pytest.mark.parametrize("land", ["Mountain", "Island"])
def test_no_goblins(land: str) -> None:
    t = Chooser(["Goblin Charbelcher"], library={land: 9})
    t.activate("Goblin Charbelcher", THEM)
    assert t.life() == (20, 20)


@pytest.mark.parametrize(("land", "each"), [("Mountain", 2), ("Island", 1)])
def test_goblins(land: str, each: int) -> None:
    t = Chooser(["Goblin Charbelcher"], library={BEAR: 6, land: 1})
    t.activate("Goblin Charbelcher", THEM)
    lost = 20 - t.life()[1]
    assert lost % each == 0 and lost <= 6 * each and t.drawn() == 40 - 7


def test_nothing_but_goblins() -> None:
    t = Chooser(["Goblin Charbelcher"], library={BEAR: 7})
    t.activate("Goblin Charbelcher", THEM)
    assert t.life() == (20, 13)


@pytest.mark.parametrize("x", [5, 3])
def test_a_portent(x: int) -> None:
    t = Chooser([], ["Portent of Calamity"], library={BEAR: 20})
    t.cast("Portent of Calamity", x, BEAR)
    # All are creatures: only one is exiled, and that isn't enough for a spell.
    assert t.names("hand") == [BEAR] and t.names("graveyard").count(BEAR) == x - 1
    assert t.names() == []


@pytest.mark.parametrize(("more", "drawn"), [(0, 0), (1, 2), (3, 2), (4, 3)])
def test_what_they_know(more: int, drawn: int) -> None:
    t = Chooser([], ["Teachings of the Archaics"])
    if more:
        t = against(LIBRARY, [], ["Teachings of the Archaics"])
        t.game = with_hand(["Teachings of the Archaics"], [BEAR] * more)
    t.cast("Teachings of the Archaics")
    assert t.drawn() == drawn


def with_hand(mine: list[str], theirs: list[str]) -> Game:
    me = Side(LANDS, hand=mine, library=LIBRARY)
    them = Side(LANDS, hand=theirs, library=LIBRARY)
    return Game(Position([me, them], step="PrecombatMain", turn=5), check_invariants=True)


def test_a_commander_asks() -> None:
    for mode, life, cards in ((0, 20, 2), (1, 17, 3)):
        t = Chooser([], ["Sycorax Commander"])
        t.game = with_hand(["Sycorax Commander"], [BEAR, GIANT, ELF])
        t.cast("Sycorax Commander", Mode(mode))
        assert t.life() == (20, life) and hand(t) == cards
        assert t.drawn(1) == (2 if mode == 0 else 0)


def test_who_did_not_throw_away_something_big() -> None:
    for held, drawn in (([BEAR], 1), ([ANGEL], 0), ([], 1)):
        t = Chooser([], ["Hollow Marauder"])
        t.game = with_hand(["Hollow Marauder"], held)
        t.cast("Hollow Marauder", THEM)
        assert (t.drawn(), hand(t)) == (drawn, 0)
    t = Chooser([], ["Hollow Marauder"])
    t.cast("Hollow Marauder")
    assert t.drawn() == 0


# ---- Copies and what comes back ----


def test_who_it_was() -> None:
    t = Chooser(["Identity Thief"], [], [ANGEL])
    t.attack("Identity Thief", picks=[ANGEL])
    assert t.names() == [ANGEL] and t.names("exile", 1) == [ANGEL] and t.life() == (20, 16)
    t.to("End")
    assert t.names(player=1) == [ANGEL]
    t.to("Upkeep")
    assert t.names() == ["Identity Thief"]


def test_water_always_wins() -> None:
    t = Chooser(["The Flood of Mars"], [], [BEAR])
    t.attack("The Flood of Mars", picks=[BEAR])
    assert t.names(player=1) == ["The Flood of Mars"]
    t = Chooser(["The Flood of Mars"], [], ["Wasteland"])
    t.attack("The Flood of Mars", picks=["Wasteland"])
    land = t.the("Wasteland")
    assert set(land.subtypes) == {"Island"} and dict(land.counters) == {"flood": 1}


def test_a_thopter_again() -> None:
    t = Chooser(["Leonardo da Vinci"], ["Bonesplitter"], library={BEAR: 20})
    t.activate("Leonardo da Vinci", "Bonesplitter", nth=1)
    made = t.the("Bonesplitter")
    assert (made.power, made.toughness) == (0, 2) and "Thopter" in made.subtypes
    assert "Flying" in t.keywords("Bonesplitter") and t.names("exile") == ["Bonesplitter"]
    t.activate("Leonardo da Vinci", nth=0)
    assert t.size("Bonesplitter") == (1, 1) and t.names("hand") == [BEAR]
    t = Chooser(["Leonardo da Vinci"], ["Bonesplitter"], library={BEAR: 20})
    t.activate("Leonardo da Vinci", BEAR, nth=1)
    assert t.names("graveyard") == [BEAR] and t.names() == ["Leonardo da Vinci"]


def test_lasers() -> None:
    t = Chooser(["Living Laser", "Merfolk Looter", "Merfolk Looter"], library={BEAR: 20})
    t.activate("Merfolk Looter")
    t.activate("Merfolk Looter")
    t.attack("Living Laser")
    assert t.names().count("Living Laser") == 3 and t.life() == (20, 20 - 12)
    t.to("End")
    assert t.names().count("Living Laser") == 1
    t = Chooser(["Living Laser"])
    t.attack("Living Laser")
    assert t.names() == ["Living Laser"]


def test_visions_of_the_dead() -> None:
    t = Chooser([], ["Foggy Swamp Visions"], graveyard=[BEAR, ANGEL, GIANT])
    t.cast("Foggy Swamp Visions", 2, BEAR, ANGEL)
    assert t.names() == [BEAR, ANGEL] and t.names("exile") == [BEAR, ANGEL]
    t.to("End")
    assert t.names() == [] and GIANT in t.names("graveyard")


def test_it_flickers_with_its_auras() -> None:
    t = Chooser([BEAR], ["Flickerform", "Holy Strength"])
    t.cast("Flickerform", BEAR)
    t.cast("Holy Strength", BEAR)
    t.activate("Flickerform")
    assert t.names() == [] and len(t.names("exile")) == 3
    t.to("End")
    assert set(t.names()) == {BEAR, "Flickerform", "Holy Strength"} and t.size(BEAR) == (3, 4)


def test_a_form_of_what_is_on_top() -> None:
    t = Chooser(["Deceiver of Form", BEAR, ELF], library={ANGEL: 20})
    t.to("BeginCombat")
    assert t.names().count(ANGEL) == 2 and "Deceiver of Form" in t.names()
    t.to("End")
    t.to("Upkeep")
    assert set(t.names()) == {"Deceiver of Form", BEAR, ELF}
    t = Chooser(["Deceiver of Form", BEAR], library={"Shock": 20})
    t.to("BeginCombat")
    assert BEAR in t.names()


# ---- Control ----


def test_a_falcon_takes_and_gives() -> None:
    t = Chooser(["Coveted Falcon", BEAR], ["Fateful Handoff"], [ELF])
    t.cast("Fateful Handoff", BEAR)
    assert t.names(player=1) == [ELF, BEAR]
    t.attack("Coveted Falcon")
    assert t.names() == ["Coveted Falcon", BEAR] and t.names(player=1) == [ELF]


def test_a_falcon_gives_away() -> None:
    t = Chooser([BEAR, GIANT], ["Coveted Falcon"], [ELF])
    t.do(T.CastAs, "Coveted Falcon")
    (up,) = [
        i
        for i, o in enumerate(t.game.decision.kind.options)  # type: ignore[union-attr]
        if isinstance(o, T.TurnFaceUp)
    ]
    t.game.submit(T.Choose(up))
    t.settle(BEAR, GIANT)
    assert set(t.names(player=1)) == {ELF, BEAR, GIANT} and t.drawn() == 2


def test_an_exchange() -> None:
    t = Chooser(["Puca's Mischief", GIANT], [], [BEAR, ANGEL])
    t.to("End")
    t.to("Upkeep")
    t.to("End")
    t.to("Upkeep", GIANT, BEAR)
    assert set(t.names()) == {"Puca's Mischief", BEAR} and set(t.names(player=1)) == {GIANT, ANGEL}


def test_a_handoff() -> None:
    t = Chooser([ANGEL], ["Fateful Handoff"])
    t.cast("Fateful Handoff", ANGEL)
    assert t.drawn() == 5 and t.names(player=1) == [ANGEL]


def test_what_was_attached() -> None:
    t = Chooser([GIANT, "Bonesplitter"], ["Fumble", "Holy Strength"], [BEAR])
    t.cast("Holy Strength", BEAR)
    t.cast("Fumble", BEAR, GIANT)
    assert t.size(GIANT) == (4, 5) and hand(t) == 1
    t = Chooser([GIANT], ["Fumble"], [BEAR])
    t.cast("Fumble", BEAR)
    assert t.size(GIANT) == (3, 3) and hand(t) == 1


def test_a_dinosaur_and_a_land() -> None:
    t = Chooser([], ["Swooping Pteranodon"], [GIANT])
    t.cast("Swooping Pteranodon", GIANT)
    assert GIANT in t.names() and "Flying" in t.keywords(GIANT)
    t.to("End", "Plains")
    assert t.names("graveyard", 1) == [GIANT]


# ---- Numbers ----


def test_twice_with_flying() -> None:
    for name, left in ((GIANT, False), (ANGEL, False), ("Wall of Air", True)):
        t = Chooser([], ["Cut Propulsion"], [name])
        t.cast("Cut Propulsion", name)
        assert (name in t.names(player=1)) == left


def test_the_greatest() -> None:
    t = Chooser(["Fall of the Impostor", BEAR], [], [GIANT, ELF])
    for step in ("End", "Upkeep", "End", "Upkeep"):
        t.to(step)
    t.to("PrecombatMain", BEAR)
    for step in ("End", "Upkeep", "End", "Upkeep"):
        t.to(step)
    t.to("PrecombatMain", THEM)
    assert t.names(player=1) == [ELF] and t.names("exile", 1) == [GIANT]


def test_rivals() -> None:
    t = Chooser([GIANT, "Isamaru, Hound of Konda", BEAR], ["Friendly Rivalry"], [ANGEL])
    t.cast("Friendly Rivalry", GIANT, "Isamaru, Hound of Konda", ANGEL)
    assert t.names("graveyard", 1) == [ANGEL]
    t = Chooser([GIANT, BEAR], ["Friendly Rivalry"], [ANGEL])
    t.cast("Friendly Rivalry", GIANT, ANGEL)
    assert t.names(player=1) == [ANGEL]


def test_inspired() -> None:
    t = Chooser([BEAR], ["Candlekeep Inspiration"], [GIANT], graveyard=["Shock"] * 4 + [ELF])
    t.cast("Candlekeep Inspiration")
    assert t.size(BEAR) == (4, 4) and t.size(GIANT) == (3, 3)


def test_three_types_for_a_witch() -> None:
    t = Chooser(["Baba Lysaga, Night Witch", BEAR, "Bonesplitter"])
    t.activate("Baba Lysaga, Night Witch", BEAR, "Bonesplitter", "Forest")
    assert t.life() == (23, 17) and t.drawn() == 3
    t = Chooser(["Baba Lysaga, Night Witch", BEAR, GIANT])
    t.activate("Baba Lysaga, Night Witch", BEAR, GIANT, "Forest")
    assert t.life() == (20, 20) and t.drawn() == 0


def test_a_wolf_that_eats_the_realm() -> None:
    t = Chooser(["Sarulf, Realm Eater", BEAR], ["Shock", "Doom Blade"], [ELF, GIANT, ANGEL])
    t.cast("Shock", ELF)
    t.cast("Doom Blade", GIANT)
    assert t.size("Sarulf, Realm Eater") == (5, 5)
    t.to("End")
    t.to("Upkeep")
    t.to("End")
    t.to("Upkeep")
    assert t.names() == ["Sarulf, Realm Eater"] and t.size("Sarulf, Realm Eater") == (3, 3)
    assert t.names(player=1) == [ANGEL]


def test_verses() -> None:
    t = Chooser(["Lost Isle Calling"], ["Opt", "Opt"])
    t.cast("Opt")
    t.cast("Opt")
    drawn = t.drawn()
    t.activate("Lost Isle Calling")
    assert t.drawn() == drawn + 2 and t.names("exile") == ["Lost Isle Calling"]
    t.to("End")
    t.to("Upkeep")
    assert t.game.observe(0).active == 1


# ---- Triggers and others ----


def test_each_puts_something_into_play() -> None:
    t = against({"Shock": 20}, ["Gate to the Aether"], [])
    t.to("End")
    t.to("Upkeep")
    assert t.names(player=1) == []
    t = against({BEAR: 20}, ["Gate to the Aether"], [])
    t.to("End")
    t.to("Upkeep")
    assert t.names(player=1) == [BEAR] and t.names() == ["Gate to the Aether"]


def test_nobody_draws() -> None:
    t = against({BEAR: 20}, ["Omen Machine"], ["Opt"])
    t.cast("Opt")
    assert t.names("hand") == [] and t.drawn() == 0
    t.to("End")
    t.to("PrecombatMain")
    assert t.names(player=1) == [BEAR] and hand(t) == 0


def test_blood_for_a_vampire() -> None:
    for shocked, size in ((True, (5, 4)), (False, (2, 1))):
        t = Chooser(["Bloodlord of Vaasgoth"], ["Shock", "Vampire Interloper", BEAR])
        if shocked:
            t.cast("Shock", THEM)
        t.cast("Vampire Interloper")
        t.cast(BEAR)
        assert t.size("Vampire Interloper") == size and t.size(BEAR) == (2, 2)


def test_the_top_of_the_library_or_energy() -> None:
    t = Chooser(["Synth Eradicator"], library={"Shock": 20})
    t.attack("Synth Eradicator")
    assert t.names("exile") == ["Shock"]
    t.to("PostcombatMain")
    with pytest.raises((AssertionError, IndexError, ValueError)):
        t.cast("Shock", THEM)  # They took the energy.


def test_dancing_for_one_of_them() -> None:
    t = Chooser(["Kitt Kanto, Mayhem Diva", BEAR, ELF], [], [GIANT])
    t.to("BeginCombat", BEAR, ELF, "Kitt Kanto, Mayhem Diva")
    assert t.the(BEAR).tapped and t.the(ELF).tapped
    assert t.size("Kitt Kanto, Mayhem Diva") == (5, 5)


def test_only_the_dead_of_the_poisoned() -> None:
    t = against(LIBRARY, [], ["Geth's Summons"], graveyard=[BEAR], their_graveyard=[ANGEL])
    t.cast("Geth's Summons", BEAR)
    assert t.names() == [BEAR] and t.names("graveyard", 1) == [ANGEL]


def test_all_others_are_dismissed() -> None:
    t = Chooser([], ["Summary Dismissal"], [BEAR])
    t.cast("Summary Dismissal")
    assert t.names("graveyard") == ["Summary Dismissal"] and t.names(player=1) == [BEAR]


def test_not_lost_yet() -> None:
    t = Chooser([], ["Stunning Reversal", "Toxic Deluge"])
    t.cast("Stunning Reversal")
    assert t.names("exile") == ["Stunning Reversal"] and t.drawn() == 0
    t.cast("Toxic Deluge", 20)
    assert t.life() == (1, 20) and t.drawn() == 7
    t = Chooser([], ["Stunning Reversal", "Toxic Deluge"])
    t.cast("Stunning Reversal")
    t.to("End")
    assert t.life() == (20, 20) and t.drawn() == 0


def test_when_nothing_has_left() -> None:
    t = Chooser([BEAR], ["Hymn of the Faller"])
    t.cast("Hymn of the Faller")
    assert t.drawn() == 1 and t.life() == (19, 20)
    t = Chooser([BEAR], ["Shock", "Hymn of the Faller"])
    t.cast("Shock", BEAR)
    t.cast("Hymn of the Faller")
    assert t.drawn() == 2 and t.life() == (19, 20)


def test_a_vehicle_finds_another() -> None:
    for name, there in (("Bonesplitter", True), ("Goblin Charbelcher", False)):
        t = Finder([], ["Guidelight Pathmaker"], library={name: 20})
        t.cast("Guidelight Pathmaker")
        assert (name in t.names()) == there and (name in t.names("hand")) != there


def test_storks_attack() -> None:
    t = Chooser([], ["Furygale Flocking"])
    t.cast("Furygale Flocking")
    made = [c for c in t.cards() if c.power is not None]
    assert [(c.power, c.toughness) for c in made] == [(3, 3)] * 2
    while (d := t.game.decision) and d.reason != "Attackers":
        t.game.submit(T.Choose(0))
    # They have to attack.
    with pytest.raises(ValueError, match="requirements"):
        t.game.submit(T.Attack({}))
    with pytest.raises(ValueError, match="requirements"):
        t.game.submit(T.Attack({made[0].id: THEM}))
    t.game.submit(T.Attack({c.id: THEM for c in made}))
    t.to("End")
    assert t.life() == (20, 14)


def test_a_plan() -> None:
    t = Chooser([], ["Plan for All Outcomes"], [BEAR])
    t.cast("Plan for All Outcomes", BEAR)
    assert t.names(player=1) == [] and t.drawn(1) == -1


@pytest.mark.parametrize(
    "text",
    [
        "{T}: Exile a creature with the greatest power among creatures target opponent owns.",
        "When this creature enters, return target creature to its owner's hand. Gain control of all "
        "Auras and Equipment that were attached to it, then attach them to an opponent.",
    ],
)
def test_nearly_the_same(text: str) -> None:
    refused(text)
