"""Single cards that are seldom played, in play: what enters, attacks, dies, and is cast. What is expected
was written from the texts and the rules."""

import json

import pytest
from test_library import BASICS, LANDS, LIBRARY
from test_rules_choices import Chooser, Mode
from test_rules_lines_exchanges_and_copies import may_play, play_it
from test_rules_single_mass_effects import against, hand
from test_rules_single_returned_and_counters import counters, my_next

from mtg_sim import Game, Position, Side
from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
SHOCK, BOLT, BLADE = "Shock", "Lightning Bolt", "Doom Blade"
ME, THEM = T.Player(0), T.Player(1)


def upkeep(t: Chooser, *picks: object, yes: bool = True) -> None:
    """My next upkeep, in which this is chosen."""
    for s in ("End", "Upkeep", "End"):
        t.to(s)
    t.to("Upkeep", *picks, yes=yes)


# ---- Whenever a spell is cast ----


def test_myra_and_the_text_of_a_copy() -> None:
    m = "Myra the Magnificent"
    t = Chooser([m], [], graveyard=[SHOCK])
    t.activate(m, 1)
    assert t.names("exile") == [SHOCK]  # There is no Attraction, which costs nothing.


def test_the_fantastic_four() -> None:
    f = "The Fantastic Four"
    t = Chooser([], [f, ANGEL, GIANT, SHOCK])
    t.cast(f, Mode(1))
    assert t.life() == (20, 17)
    drawn = t.drawn()
    t.cast(ANGEL, Mode(3))  # Its power is 4.
    assert t.drawn() == drawn + 1
    t.cast(GIANT, Mode(0))  # So is the mana value of this one.
    assert "Wall" in str([c.subtypes for c in t.cards()])
    t.cast(SHOCK, THEM)
    assert t.life() == (20, 15)


def test_kurkesh() -> None:
    k = "Kurkesh, Onakke Ancient"
    t = Chooser([k, "Rod of Ruin"], [], [BEAR])
    t.activate("Rod of Ruin", THEM, THEM)
    assert t.life() == (20, 18)
    t = Chooser([k, "Rod of Ruin"], [], [BEAR])
    t.activate("Rod of Ruin", THEM, yes=False)
    assert t.life() == (20, 19)


@pytest.mark.parametrize(("kicked", "life"), [(False, 16), (True, 14)])
def test_a_stormcaller(kicked: bool, life: int) -> None:
    s = "Sea Gate Stormcaller"
    t = Chooser([], [s, SHOCK, SHOCK])
    t.cast(s, kicked=kicked)
    t.cast(SHOCK, *[THEM] * (3 if kicked else 2))
    assert t.life() == (20, life)
    t.cast(SHOCK, THEM)
    assert t.life() == (20, life - 2)


def test_photons() -> None:
    p = "Photon Blast Barrage"
    t = Chooser([], [p], [GIANT])
    t.cast(p, 2)
    assert GIANT in t.names("graveyard", 1)
    t = Chooser([], [p], [GIANT])
    t.cast(p, 1)
    assert GIANT in t.names(player=1)


def test_speedball() -> None:
    s = "Speedball, New Warrior"
    t = Chooser([s], [SHOCK], [BEAR])
    t.cast(SHOCK, s)
    assert t.size(s) == (4, 4)


def test_a_shrine() -> None:
    c = "Cephalid Shrine"
    t = Chooser([c], [SHOCK, BOLT], graveyard=[SHOCK, SHOCK])
    t.cast(SHOCK, THEM, yes=False)
    assert t.life() == (20, 20)
    t.cast(BOLT, THEM)  # {0} can always be paid.
    assert t.life() == (20, 17)


def test_a_thought_prison() -> None:
    p = "Thought Prison"
    t = Chooser([], [p, "Lava Spike", ELF, GIANT], their_hand=[BOLT, "Forest"])
    t.cast(p, THEM)
    assert t.names("exile", 1) == [BOLT]
    t.cast(ELF)  # Its mana value is the same.
    assert t.life() == (18, 20)
    t.cast(GIANT)  # And this one is red.
    assert t.life() == (16, 20)


def test_a_charlatan() -> None:
    m = "Meletis Charlatan"
    t = Chooser([m], [SHOCK])
    t.game.submit(T.Choose(t.options(T.Cast, SHOCK)[0]))
    left: list[object] = [THEM]
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer(left, True, False)
    t.activate(m, THEM)
    assert t.life() == (20, 16)


# ---- Attacks ----


def test_tahngarth() -> None:
    k = "Tahngarth, First Mate"
    t = Chooser([k], [], [BEAR])
    t.attack(k)
    before = t.life()
    # They attack me with their bear, and get Tahngarth, which is still tapped.
    done = False
    while not (t.game.observe(0).step == "PostcombatMain" and t.game.observe(0).active == 1):
        d = t.game.decision
        assert d
        if d.reason == "Attackers" and d.player == 1:
            t.game.submit(T.Attack({t.the(BEAR).id: ME}))
            done = True
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert done and t.life()[0] == before[0] - 7 and k in t.names()


def test_squall() -> None:
    s = "Squall, Gunblade Duelist"
    t = Chooser([BEAR, GIANT], [s])
    t.cast(s, 2)
    t.attack(BEAR)
    assert t.life() == (20, 15)
    t = Chooser([BEAR, GIANT], [s])
    t.cast(s, 4)
    t.attack(BEAR)
    assert t.life() == (20, 18)


def test_glorfindel() -> None:
    g = "Glorfindel, Dauntless Rescuer"
    t = Chooser([g], ["Opt"], [BEAR])
    t.cast("Opt", Mode(0))
    assert t.size(g) == (4, 3)


def test_immard() -> None:
    i = "Immard, the Stormcleaver"
    t = Chooser([], [i])
    t.cast(i)
    assert counters(t, i) == {"charge": 1}
    my_next(t, "PrecombatMain")
    t.attack(i, picks=[Mode(1), Mode(0), THEM])
    assert counters(t, i) == {} and t.life() == (20, 12)


def test_a_cloak_of_confusion() -> None:
    c = "Cloak of Confusion"
    t = Chooser([BEAR], [c], their_hand=[SHOCK, BOLT])
    t.cast(c, BEAR)
    t.attack(BEAR)
    assert t.life() == (20, 20) and hand(t) == 1


def test_scalpelexis() -> None:
    s = "Scalpelexis"
    t = against({BEAR: 9}, [s], [])
    t.attack(s)
    assert len(t.cards("exile", 1)) == 9
    t = against({BEAR: 1, GIANT: 1, ELF: 1, ANGEL: 1}, [s], [])
    t.attack(s)
    assert len(t.cards("exile", 1)) == 4


def test_a_courier() -> None:
    c = "Canal Courier"
    t = Chooser([c, BEAR], [], [GIANT])
    t.attack(c, BEAR)  # Only one player is attacked.
    assert t.life() == (20, 15)


def test_kookus() -> None:
    k = "Kookus"
    t = Chooser([k])
    upkeep(t)
    assert t.life() == (17, 20)


def test_kookus_and_its_keeper() -> None:
    t = Chooser(["Kookus", "Keeper of Kookus"])
    upkeep(t)
    assert t.life() == (20, 20)


# ---- What dies or leaves ----


def test_lucius() -> None:
    k = "Lucius the Eternal"
    t = Chooser([k], [BLADE, "Murder", SHOCK], [BEAR])
    t.cast("Murder", k, BEAR)
    assert t.names("exile") == [k]
    t.cast(SHOCK, BEAR)
    assert t.names() == [k] and not t.names("exile")


def test_melira() -> None:
    m = "Melira, the Living Cure"
    t = Chooser([m, BEAR], [SHOCK])
    t.activate(m, BEAR)
    t.cast(SHOCK, BEAR)
    assert t.names() == [BEAR]
    t.to("Upkeep")
    assert t.names("exile") == [m]


def test_a_desecrator() -> None:
    c = "Cemetery Desecrator"
    t = Chooser([], [c], [GIANT, ANGEL], graveyard=[ANGEL])
    t.cast(c, ANGEL, Mode(1), GIANT)
    assert t.names(player=1) == [ANGEL] and t.names("exile") == [ANGEL]


def test_a_desecrator_and_empty_graveyards() -> None:
    c = "Cemetery Desecrator"
    t = Chooser([], [c], [GIANT])
    t.cast(c)
    assert t.names(player=1) == [GIANT]


def test_an_infectious_rage() -> None:
    i = "Infectious Rage"
    t = Chooser([], [i, SHOCK], [BEAR, GIANT])
    t.cast(i, BEAR)
    assert t.size(BEAR) == (4, 1)
    t.cast(SHOCK, BEAR)
    assert t.size(GIANT) == (5, 2)


def test_a_blazing_effigy() -> None:
    b = "Blazing Effigy"
    t = Chooser([b], [SHOCK, SHOCK], [ANGEL, GIANT])
    t.cast(SHOCK, b)
    t.cast(SHOCK, b, ANGEL)
    assert ANGEL in t.names(player=1) and t.the(ANGEL).damage == 3


def test_two_blazing_effigies() -> None:
    b = "Blazing Effigy"
    t = Chooser([b], [SHOCK, SHOCK], [b, ANGEL])
    [mine] = [c.id for c in t.cards() if c.name == b]
    [theirs] = [c.id for c in t.cards(player=1) if c.name == b]
    t.cast(SHOCK, mine)
    t.cast(SHOCK, mine, theirs, ANGEL)
    # Three to theirs, which then deals six.
    assert t.names("graveyard", 1) == sorted([b, ANGEL])


def test_a_spy() -> None:
    s = "Spider-Woman, Secret Agent"
    t = Chooser([], [s, "Murder"], [BEAR])
    t.cast(s)
    assert t.the(BEAR).tapped
    t.to("Upkeep")
    assert t.the(BEAR).tapped  # Of their own turn.
    t.to("End")
    t.to("Upkeep")
    t.to("PrecombatMain")
    t.cast("Murder", s)
    t.to("Upkeep")
    assert not t.the(BEAR).tapped


def test_a_secret_invasion() -> None:
    s = "Secret Invasion"
    t = Chooser([BEAR], [s, "Disenchant"], [ANGEL])
    [mine] = [c.id for c in t.cards() if c.name == BEAR]
    t.cast(s, BEAR, ANGEL)
    assert t.names() == sorted([ANGEL, s]) and t.names("exile", 1) == [ANGEL]
    assert "Flying" in t.keywords(ANGEL) and t.the(ANGEL).id == mine
    t.cast("Disenchant", s)
    assert t.names() == [BEAR] and t.names(player=1) == [ANGEL]


# ---- Loot from libraries and hands ----


def test_a_doctor() -> None:
    f = "The Fourteenth Doctor"
    t = Chooser([], [f], library={"The Eleventh Doctor": 1, "Forest": 13})
    t.cast(f, "The Eleventh Doctor")
    assert t.names() == ["The Eleventh Doctor"] and "Haste" in t.keywords("The Eleventh Doctor")
    assert t.names("graveyard") == ["The Eleventh Doctor"]


def test_no_doctor() -> None:
    f = "The Fourteenth Doctor"
    t = Chooser([], [f], graveyard=["The Eleventh Doctor"])
    t.cast(f)
    # It wasn't put there from the library this turn.
    assert t.names() == [f] and t.size(f) == (3, 4)


@pytest.mark.parametrize("seed", range(1, 9))
def test_a_journey(seed: int) -> None:
    j = "Journey to the Lost City"
    t = Chooser([j], seed=seed)
    before = len(t.cards())
    upkeep(t, *[])
    exiled = len(t.cards("exile"))
    wolves = [c for c in t.cards() if "Wolf" in c.subtypes]
    if wolves:
        assert (wolves[0].power, exiled) == (2, 4)
    elif exiled == 0:
        assert j in t.names("graveyard") and len(t.cards()) == before - 1 + 4
    else:
        assert exiled in (3, 4)


@pytest.mark.parametrize(("kind", "name"), [(0, "Forest"), (1, SHOCK)])
def test_chekov(kind: int, name: str) -> None:
    c = "Pavel Chekov, First Posting"
    library = {SHOCK: 1, "Forest": 20} if kind == 0 else {"Forest": 5, SHOCK: 20}
    t = Chooser([c], ["Divination"], library=library)
    t.cast("Divination", Mode(kind), Mode(kind))
    assert [x.name for x in t.cards("hand")] == [name] * 2


def test_chekov_who_may() -> None:
    c = "Pavel Chekov, First Posting"
    t = Chooser([c], ["Divination"], library={"Forest": 20})
    t.cast("Divination", yes=False)
    assert len(t.cards("hand")) == 2


def test_a_tome() -> None:
    m = "Mangara's Tome"
    t = Chooser([], [m, "Divination"], library={SHOCK: 5, "Forest": 20})
    t.cast(m, *[SHOCK] * 5)
    assert len(t.cards("exile")) == 5
    t.activate(m)
    t.cast("Divination")
    assert SHOCK in t.names("hand") and len(t.cards("exile")) == 4 and hand(t, 0) == 2


def test_an_elkin_lair() -> None:
    e = "Elkin Lair"
    t = Chooser([e], [SHOCK])
    t.to("End")
    for s in ("Upkeep", "End", "Upkeep"):
        t.to(s)
    assert t.names("exile") == [SHOCK] or len(t.cards("exile")) == 1
    [card] = t.cards("exile")
    if card.name == SHOCK:
        play_it(t, SHOCK, THEM)
        assert t.life() == (20, 18)


def test_an_elkin_lair_and_what_is_not_played() -> None:
    e = "Elkin Lair"
    t = Chooser([e], [SHOCK])
    upkeep(t)
    t.to("End")
    assert not t.cards("exile") and len(t.cards("graveyard")) == 1


def test_a_scepter() -> None:
    j = "Jester's Scepter"
    t = against({SHOCK: 20}, [], [j, SHOCK, BOLT])
    t.cast(j, THEM)
    assert len(t.cards("exile", 1)) == 5
    t.game.submit(T.Choose(t.options(T.Cast, SHOCK)[0]))
    left: list[object] = [THEM]
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer(left, True, False)
    t.activate(j)
    assert t.life() == (20, 20) and t.names("graveyard", 1) == [SHOCK]


def test_a_grimoire_thief() -> None:
    g = "Grimoire Thief"
    t = against({SHOCK: 20}, [g], [SHOCK, BOLT])
    t.attack(g)
    assert len(t.cards("exile", 1)) == 3
    t.game.submit(T.Choose(t.options(T.Cast, SHOCK)[0]))
    left: list[object] = [THEM]
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer(left, True, False)
    t.activate(g)
    assert t.life() == (20, 18) and t.names("exile", 1) == [SHOCK] * 3


def test_a_dementia_sliver() -> None:
    d = "Dementia Sliver"
    t = Chooser([d], [BOLT], their_hand=[BOLT])
    t.activate(d, BOLT)
    assert t.names("graveyard", 1) == [BOLT]


def test_an_amplifire() -> None:
    a = "Amplifire"
    t = Chooser([a], library={GIANT: 1, "Forest": 0} | {BEAR: 30})
    upkeep(t)
    assert t.size(a) in [(4, 4), (6, 6)]
    t.to("End")
    t.to("Upkeep")
    assert t.size(a) in [(4, 4), (6, 6)]
    t.to("End")


def test_a_librarian() -> None:
    o = "Orcish Librarian"
    t = Chooser([o])
    t.activate(o)
    assert len(t.cards("exile")) == 4 and t.drawn() == 4


def test_a_lamp() -> None:
    a = "Aladdin's Lamp"
    t = Chooser([a], ["Divination"], library={SHOCK: 1, "Forest": 3})
    t.activate(a, 4)
    t.cast("Divination", SHOCK)
    assert t.names("hand") == [SHOCK] and hand(t, 0) == 2


def test_an_outfitter() -> None:
    a = "Agency Outfitter"
    t = Chooser([], [a, "Thinking Cap"], graveyard=["Magnifying Glass"])
    t.cast(a, Mode(3), "Thinking Cap")  # In the graveyard and the hand.
    assert t.names() == sorted([a, "Magnifying Glass", "Thinking Cap"])


def test_kotose() -> None:
    k = "Kotose, the Silent Spider"
    t = against({SHOCK: 4, "Forest": 10}, [], [k, "Murder"], their_graveyard=[SHOCK, SHOCK])
    t.cast(k)
    assert t.names("exile", 1) == [SHOCK] * 6 and not t.names("graveyard", 1)
    play_it(t, SHOCK, THEM, owner=1)
    assert t.life() == (20, 18) and not may_play(t, T.Cast, SHOCK, 1)


def test_pick_the_brain() -> None:
    p = "Pick the Brain"
    t = against({SHOCK: 4, "Forest": 10}, [], [p, "Mind Rot"], their_graveyard=[SHOCK])
    t.cast(p)
    assert not t.cards("exile", 1)  # Nothing was in hand.


@pytest.mark.parametrize("delirium", [True, False])
def test_pick_the_brain_and_more(delirium: bool) -> None:
    p = "Pick the Brain"
    dead = [BEAR, SHOCK, "Glorious Anthem", "Forest"] if delirium else [BEAR]
    t = Chooser([], [p], their_hand=[SHOCK, SHOCK, BOLT], graveyard=dead)
    t.cast(p, SHOCK, *([SHOCK] if delirium else []))
    assert t.names("exile", 1) == [SHOCK] * (2 if delirium else 1)


def test_search_the_city() -> None:
    s = "Search the City"
    t = Chooser([], [s, SHOCK, "Forest"], library={SHOCK: 5})
    t.cast(s)
    assert len(t.cards("exile")) == 5
    t.land("Forest")
    assert len(t.cards("exile")) == 5
    t.cast(SHOCK, THEM, SHOCK)
    assert len(t.cards("exile")) == 4 and t.names("hand") == [SHOCK] and s in t.names()


# ---- Several things at once ----


@pytest.mark.parametrize("seed", range(1, 6))
def test_an_efreet(seed: int) -> None:
    c = "Capricious Efreet"
    t = Chooser([c], [], [BEAR, GIANT], seed=seed)
    upkeep(t, BEAR, GIANT)
    assert len(t.names()) + len(t.names(player=1)) == 2


def test_fight_with_fire() -> None:
    f = "Fight with Fire"
    t = Chooser([], [f], [ANGEL])
    t.cast(f)
    assert t.names(player=1) == []
    t = Chooser([], [f], [ANGEL])
    t.cast(f, THEM, kicked=True)
    assert t.names(player=1) == [ANGEL] and t.life() == (20, 10)


def test_a_pollen_remedy() -> None:
    p = "Pollen Remedy"
    t = Chooser([BEAR], [p, SHOCK, SHOCK])
    t.cast(p, BEAR)
    t.cast(SHOCK, BEAR)
    assert BEAR in t.names() and t.the(BEAR).damage == 0
    t.cast(SHOCK, BEAR)
    assert t.the(BEAR).damage == 1


def test_equipoise() -> None:
    t = Chooser(["Equipoise", BEAR], [], [ANGEL, GIANT, "Glorious Anthem"])
    upkeep(t, THEM)
    assert len(t.names(player=1)) == 2 and "Glorious Anthem" in t.names(player=1)


def test_a_teferis_realm() -> None:
    r = "Teferi's Realm"
    t = Chooser([r], [], [BEAR])
    t.to("End")
    t.to("Upkeep", Mode(1))
    assert t.names(player=1) == [] and r in t.names()


def test_a_teferis_realm_phases_itself() -> None:
    r = "Teferi's Realm"
    t = Chooser([r], [], [BEAR])
    t.to("End")
    t.to("Upkeep", Mode(3))
    assert t.names(player=1) == [BEAR] and t.names() == []


def test_a_haphazard_bombardment() -> None:
    h = "Haphazard Bombardment"
    t = Chooser([], [h], [BEAR, GIANT])
    t.cast(h, BEAR, GIANT)
    marked = [c for c in t.cards(player=1) if dict(c.counters)]
    assert len(marked) == 4
    t.to("End")
    assert len([c for c in t.cards(player=1) if dict(c.counters)]) == 3


def test_tpring() -> None:
    p = "T'Pring, Never Parted"
    t = Chooser([GIANT], [p], [BEAR])
    before = t.drawn()
    t.cast(p)
    assert t.names(player=1) == [] and t.drawn() == before + 1 and GIANT in t.names()


def test_an_eye() -> None:
    e = "Eye of Singularity"
    t = Chooser([BEAR, GIANT], [e, GIANT], [BEAR])
    t.cast(e)
    assert t.names() == sorted([e, GIANT]) and t.names(player=1) == []
    old = t.the(GIANT).id
    t.cast(GIANT)
    assert t.the(GIANT).id != old


def test_a_rite() -> None:
    r = "Rite of Ruin"
    t = Chooser([BEAR, GIANT, "Ornithopter"], [r], [BEAR, GIANT, ELF])
    t.cast(r, Mode(3))  # One creature, two lands, three artifacts.
    assert "Ornithopter" not in t.names() and len(t.names(player=1)) == 2
    assert sum(c.name in BASICS for c in t.cards(player=1)) == 23


def test_a_titan() -> None:
    s = "Sundering Titan"
    t = Chooser([], [s], [])
    t.cast(s)
    assert len([c for p in (0, 1) for c in t.cards(player=p) if c.name in BASICS]) == 45


# ---- Counters ----


def test_scott() -> None:
    c = "Chief Montgomery Scott"
    t = Chooser([c], [BEAR])
    t.activate(c, BEAR)
    assert counters(t, BEAR) == {"+1/+1": 5}


def test_a_suncleanser() -> None:
    s = "Suncleanser"
    t = Chooser([], ["Battlegrowth", s, "Battlegrowth", "Murder", "Battlegrowth"], [BEAR])
    t.cast("Battlegrowth", BEAR)
    t.cast(s, Mode(0), BEAR)
    assert counters(t, BEAR) == {}
    t.cast("Battlegrowth", BEAR)
    assert counters(t, BEAR) == {}
    t.cast("Murder", s)
    t.cast("Battlegrowth", BEAR)
    assert counters(t, BEAR) == {"+1/+1": 1}


def test_a_suncleanser_of_players() -> None:
    s = "Suncleanser"
    t = Chooser([], ["Caress of Phyrexia", s, "Caress of Phyrexia"])
    t.cast("Caress of Phyrexia", THEM)
    assert dict(t.game.observe(0).players[1].counters) == {"poison": 3}
    t.cast(s, Mode(1))
    assert dict(t.game.observe(0).players[1].counters) in ({}, {"poison": 0})
    t.cast("Caress of Phyrexia", THEM)
    assert dict(t.game.observe(0).players[1].counters) in ({}, {"poison": 0})


def test_a_giant_oyster() -> None:
    o = "Giant Oyster"
    t = Chooser([o, "Icy Manipulator"], ["Murder"], [GIANT])
    t.activate("Icy Manipulator", GIANT)
    t.activate(o, GIANT)
    for s in ("End", "Upkeep"):
        t.to(s)
    assert t.the(GIANT).tapped
    t.to("End")
    t.to("Draw", o)
    assert counters(t, GIANT) == {"-1/-1": 1}
    t.to("PrecombatMain")
    t.cast("Murder", o)
    assert counters(t, GIANT) == {}


# ---- Dice, coins, and what is put on the stack ----


@pytest.mark.parametrize("seed", range(1, 7))
def test_a_troll(seed: int) -> None:
    k = "Loathsome Troll"
    t = table(seed, graveyard=[k])
    t.activate(k)
    there = [k in t.names(z) for z in ("hand", "battlefield")]
    assert sum(there) <= 1 and k not in t.names("graveyard")
    if not any(there):
        assert t.drawn() == -1


def table(seed: int, **mine: list[str]) -> Chooser:
    t = Chooser([*mine.get("graveyard", [])])
    me = Side(LANDS, graveyard=mine.get("graveyard", []), library=LIBRARY)
    t.game = Game(
        Position([me, Side(LANDS, library=LIBRARY)], step="PrecombatMain", turn=5),
        seed=seed,
        auto_forced=False,
        check_invariants=True,
    )
    return t


@pytest.mark.parametrize("seed", range(1, 5))
def test_a_goblin_with_a_long_name(seed: int) -> None:
    g = '"Name Sticker" Goblin'
    t = Chooser([], [g], seed=seed)
    t.cast(g)
    seen = json.loads(t.game._game.observe(0))["players"][0]
    assert json.dumps(seen).count('"Red"') in (4, 5, 6)


def test_atalya() -> None:
    a = "Atalya, Samite Master"
    t = Chooser([a, BEAR], [BOLT])
    t.activate(a, Mode(1), 5)
    assert t.life() == (25, 20)


def test_gnostro() -> None:
    g = "Gnostro, Voice of the Crags"
    t = Chooser([g], [SHOCK, SHOCK])
    t.cast(SHOCK, THEM)
    t.cast(SHOCK, THEM)
    t.activate(g, Mode(2))
    assert t.life() == (22, 16)


def test_an_elder() -> None:
    e = "Samite Elder"
    t = Chooser([e, BEAR, "Glorious Anthem"], [SHOCK, BLADE], [])
    t.activate(e, "Glorious Anthem")
    assert "Protection" in str(t.game._game.observe(0))


def test_vendors() -> None:
    s = "Stadium Vendors"
    t = Chooser([], [s])
    t.cast(s, ME)
    assert t.game.observe(0).step == "PrecombatMain"


def test_a_splicer() -> None:
    p = "Phyrexian Splicer"
    t = Chooser([p, BEAR], [], [ANGEL])
    t.activate(p, Mode(0), ANGEL, BEAR)
    assert "Flying" in t.keywords(BEAR) and "Flying" not in t.keywords(ANGEL)


def test_gabriel() -> None:
    g = "Gabriel Angelfire"
    t = Chooser([g])
    upkeep(t, Mode(0))
    assert "Flying" in t.keywords(g)
    upkeep(t, Mode(2))
    assert t.keywords(g) == {"Trample"}


def test_a_regulator() -> None:
    c = "Celestial Regulator"
    t = Chooser([], [c], [BEAR])
    t.cast(c)
    t.to("Upkeep")
    assert not t.the(BEAR).tapped
    t = Chooser([BEAR], ["Battlegrowth", c], [GIANT])
    t.cast("Battlegrowth", BEAR)
    t.cast(c)
    t.to("Upkeep")
    assert t.the(GIANT).tapped


def test_guard_dogs() -> None:
    g = "Guard Dogs"
    t = Chooser([g, BEAR, ELF])
    t.activate(g, BEAR, ELF)
    t.attack(BEAR)
    assert t.life() == (20, 20)
    t = Chooser([g, BEAR])
    t.activate(g, BEAR, g)
    t.attack(BEAR)
    assert t.life() == (20, 18)


def test_a_pyramid() -> None:
    p = "Pyramids"
    t = Chooser([p], ["Stone Rain", "Stone Rain"])
    [forest, *_] = [c.id for c in t.cards(player=1) if c.name == "Forest"]
    t.activate(p, Mode(1), forest)
    t.cast("Stone Rain", forest)
    assert forest in [c.id for c in t.cards(player=1)]
    t.cast("Stone Rain", forest)
    assert forest not in [c.id for c in t.cards(player=1)]


def test_a_hero() -> None:
    h = "Tenth District Hero"
    t = Chooser([h, BEAR], [], graveyard=[ANGEL, ANGEL, ANGEL])
    t.activate(h)
    assert t.size(h) == (4, 4) and t.keywords(h) == {"Vigilance"}
    t.activate(h, nth=1)
    k = "Mileva, the Stalwart"
    assert t.size(k) == (5, 5) and t.keywords(BEAR) == {"Indestructible"}
    assert "Legendary" in t.the(k).supertypes


def test_a_hero_who_is_no_detective() -> None:
    h = "Tenth District Hero"
    t = Chooser([h, BEAR], [], graveyard=[ANGEL])
    t.activate(h, nth=1)
    assert t.size(h) == (2, 3)


def test_sunsingers() -> None:
    c = "Cylian Sunsinger"
    t = Chooser([c, c, BEAR], [])
    t.activate(c)
    assert [x.power for x in t.cards() if x.name == c] == [5, 5] and t.size(BEAR) == (2, 2)


def test_a_valley() -> None:
    s = "Sheltered Valley"
    t = Chooser([s, BEAR], [s])
    t.land(s)
    assert t.names() == [BEAR, s] and t.names("graveyard") == [s]


def test_linessa() -> None:
    k = "Linessa, Zephyr Mage"
    t = Chooser([k], [k], [BEAR, "Ornithopter"])
    t.activate(k, THEM, BEAR, "Ornithopter", nth=1)
    assert t.names(player=1) == [] and hand(t) == 3


def test_a_nosferatu() -> None:
    s = "Sengir Nosferatu"
    t = Chooser([s])
    t.activate(s)
    assert t.names("exile") == [s]
    t.activate([c.name for c in t.cards() if "Bat" in c.subtypes][0])
    assert t.names() == [s] and not t.names("exile")


def test_brothers() -> None:
    b = "Brothers Yamazaki"
    t = Chooser([b], [b, b])
    t.cast(b)
    assert [(c.power, c.toughness) for c in t.cards() if c.name == b] == [(4, 3)] * 2
    t.cast(b, b)
    assert t.names() == [b]


def test_a_command() -> None:
    c = "Command the Stage"
    t = Chooser([], [c, SHOCK], [])
    t.cast(c)
    assert "Cadet" in t.names()
    t.cast(SHOCK, THEM)
    t.to("Upkeep")
    assert t.names("hand") == [c]


def test_a_command_and_no_damage() -> None:
    c = "Command the Stage"
    t = Chooser([], [c], [])
    t.cast(c)
    t.to("Upkeep")
    assert t.names("hand") == [] and c in t.names("graveyard")


def test_a_recruitment() -> None:
    r = "Recursive Recruitment"
    t = Chooser([], [], graveyard=[r, *[SHOCK] * 6])
    t.cast(r)
    assert [c.power for c in t.cards() if c.name == "Cadet"] == [4, 4]
    t = Chooser([], [r], graveyard=[SHOCK] * 6)
    t.cast(r)
    assert [c.power for c in t.cards() if c.name == "Cadet"] == [2, 2]


def test_an_eelectrocute() -> None:
    e = "Eelectrocute"
    t = Chooser([], [], graveyard=[e])
    assert not t.options(T.Cast, e)


def test_mikey_and_mona() -> None:
    m = "Mikey & Mona, Mutant Sitters"
    t = Chooser([BEAR], [m], [], graveyard=[ELF])
    t.cast(m, Mode(0), Mode(1), THEM, ME)
    assert t.names("hand") == [ELF]


def test_casey_and_raph() -> None:
    c = "Casey & Raph, Hotheads"
    t = Chooser([], [c], library={SHOCK: 30})
    t.cast(c, Mode(0), ME)
    assert may_play(t, T.Cast, SHOCK)


def test_troi() -> None:
    c = "Cmdr. Troi, Outgoing Empath"
    t = Chooser([c])
    assert not t.options(T.Activate, c)  # It is no opponent's turn.


def test_a_moloid() -> None:
    r = "Return of the Mole Man"
    t = Chooser([r], graveyard=[BEAR, ELF, SHOCK])
    t.activate(r)
    assert t.names() == ["Moloid"] * 3  # The enchantment is there by then, too.


def test_a_song() -> None:
    s = "Song of Inspiration"
    t = Chooser([], [s], graveyard=[ANGEL, ANGEL])
    t.cast(s, ANGEL, ANGEL)
    # Ten and a roll: with 5 or more, life is gained.
    assert t.names("hand") == [ANGEL, ANGEL] and t.life() in ((20, 20), (30, 20))


def test_a_marauder() -> None:
    b = "Bloodbraid Marauder"
    t = Chooser(
        [],
        [b],
        graveyard=[ELF, SHOCK, "Glorious Anthem", "Forest"],
        library={"Forest": 3, SHOCK: 1},
    )
    t.cast(b, SHOCK, THEM)
    assert t.life() == (20, 18) and b in t.names()


def test_a_marauder_alone() -> None:
    b = "Bloodbraid Marauder"
    t = Chooser([], [b], graveyard=[ELF], library={SHOCK: 5})
    t.cast(b)
    assert t.life() == (20, 20) and b in t.names()


def test_a_blade() -> None:
    e = "Enormous Energy Blade"
    t = Chooser([e, BEAR])
    t.activate(e, BEAR)
    assert t.size(BEAR) == (6, 2) and t.the(BEAR).tapped


def test_rex() -> None:
    r = "Captain Rex Nebula"
    t = Chooser([r, "Glorious Anthem"])
    t.to("BeginCombat", "Glorious Anthem")
    a = t.the("Glorious Anthem")
    assert (set(a.types), a.subtypes) == ({"Artifact"}, ("Vehicle",))


def test_an_angel_of_the_legion() -> None:
    a = "Legion Angel"
    t = Chooser([], [a])
    t.cast(a)
    assert t.names() == [a] and hand(t, 0) == 0


def test_an_aid() -> None:
    a = "Ajani's Aid"
    t = Chooser([], [a], [GIANT], graveyard=["Ajani, Valiant Protector"])
    t.cast(a, Mode(1))
    assert t.names("hand") == ["Ajani, Valiant Protector"]
    t.activate(a, GIANT)


def test_darigaaz() -> None:
    d = "Darigaaz, the Igniter"
    t = Chooser([d], [], their_hand=[SHOCK, BOLT, BEAR])
    t.attack(d, picks=["Red"])
    assert t.life() == (20, 12)


def test_sphinx() -> None:
    s = "Sphinx of the Chimes"
    assert not Chooser([s], [SHOCK, BOLT]).options(T.Activate, s)
    t = Chooser([s], [SHOCK, SHOCK, BOLT])
    t.activate(s)
    assert t.names("graveyard") == [SHOCK] * 2 and hand(t, 0) == 5


def test_tuvok() -> None:
    k = "Tuvok, Chief Tactical Officer"
    t = Chooser([], [k])
    t.cast(k)
    assert t.names() == [k]


def test_verazol() -> None:
    v = "Verazol, the Split Current"
    t = Chooser([], [v, "Burst Lightning", SHOCK])
    t.cast(v, 2)
    assert counters(t, v) == {"+1/+1": 4}
    t.cast(SHOCK, THEM)
    assert t.life() == (20, 18) and counters(t, v) == {"+1/+1": 4}
    t.cast("Burst Lightning", THEM, THEM, kicked=True)
    assert t.life() == (20, 10) and counters(t, v) == {"+1/+1": 2}


def test_a_coralhelm_chronicler() -> None:
    c = "Coralhelm Chronicler"
    t = Chooser([], [c], library={"Everflowing Chalice": 5, "Forest": 0} | {BEAR: 0})
    t.cast(c, "Everflowing Chalice")
    assert t.names("hand") == ["Everflowing Chalice"]
