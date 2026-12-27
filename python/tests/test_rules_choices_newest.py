"""More of what single cards do, played. What is expected was written from the texts, the rulings, and
the rules."""

import pytest
from test_rules_choices import Chooser, Mode
from test_rules_choices_alone import against, hand
from test_rules_choices_lines import casting
from test_rules_choices_solo import counters, my_next
from test_rules_choices_still import size_of_library

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ME, THEM = T.Player(0), T.Player(1)


def begun(t: Chooser, name: str, *picks: object) -> None:
    """Cast it, and leave it on the stack."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    left = list(picks)
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(left, True, False)
    assert not left


# ---- Spells ----


def test_a_sink() -> None:
    t = Chooser([], ["Shock", "Power Sink"])
    begun(t, "Shock", THEM)
    t.cast("Power Sink", 3, yes=False)
    assert t.life() == (20, 20)
    assert all(c.tapped for c in t.cards())
    t = Chooser([], ["Shock", "Power Sink"])
    begun(t, "Shock", THEM)
    t.cast("Power Sink", 3)
    assert t.life() == (20, 18) and not all(c.tapped for c in t.cards())


def test_inside() -> None:
    t = against({GIANT: 20}, [], ["Inside Information"])
    t.cast("Inside Information", 2)
    assert t.names("exile", 1) == [GIANT] * 2
    (one, _) = t.cards("exile", 1)
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    (i, *_) = [i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) == one.id]
    t.game.submit(T.Choose(i))
    t.settle()
    assert GIANT in t.names() and t.life() == (16, 20)


def test_death_and_taxes() -> None:
    t = Chooser([ANGEL], ["Capital Punishment"], [BEAR, ELF], their_hand=[GIANT, GIANT])
    t.cast("Capital Punishment", Mode(0), Mode(1))
    assert len(t.names(player=1)) == 1 and hand(t) == 1 and t.names() == [ANGEL]


def test_annihilated() -> None:
    t = Chooser(["Fervor", BEAR], ["Decree of Annihilation", GIANT], [BEAR], graveyard=[ELF])
    t.cast("Decree of Annihilation")
    assert [c.name for c in t.cards()] == ["Fervor"] and t.cards(player=1) == []
    assert t.names("graveyard") == ["Decree of Annihilation"] and hand(t, 0) == 0


def test_a_cycled_decree() -> None:
    t = Chooser(["Fervor", BEAR], ["Decree of Annihilation"], [BEAR])
    t.activate("Decree of Annihilation")
    assert t.names() == [BEAR, "Fervor"] or sorted(t.names()) == ["Fervor", BEAR]
    assert len(t.cards()) == 2 and t.names(player=1) == [BEAR] and t.drawn() == 1


def test_fiery() -> None:
    t = Chooser([], ["Fiery Annihilation"], [ANGEL, "Bonesplitter"])
    t.cast("Fiery Annihilation", ANGEL)
    assert t.names("exile", 1) == [ANGEL] and t.names(player=1) == ["Bonesplitter"]


def test_volcanic() -> None:
    t = Chooser([], ["Volcanic Offering"], ["Wastes", "Wasteland", BEAR, ANGEL])
    t.cast("Volcanic Offering", "Wasteland", BEAR, ANGEL)
    assert t.names(player=1) == ["Wastes"]


def test_full_bore() -> None:
    t = Chooser([BEAR], ["Full Bore"])
    t.cast("Full Bore", BEAR)
    assert t.size(BEAR) == (5, 4) and "Trample" not in t.keywords(BEAR)


def test_cut_short() -> None:
    k = "Jace Beleren"
    t = Chooser([k, "Liliana Vess", BEAR], ["Cut Short"])
    t.activate(k)
    t.game.submit(T.Choose(t.options(T.Cast, "Cut Short")[0]))
    while t.game.decision and t.game.decision.reason != "Targets":
        t.answer([], True, False)
    d = t.game.decision
    assert d and isinstance(d.kind, T.SelectObjects)
    assert set(d.kind.candidates) == {t.the(k).id}


def test_excess() -> None:
    t = Chooser([BEAR, ELF, "Goblin Raider"], graveyard=["Indulge"])
    t.attack(BEAR, ELF)
    t.do(T.CastAs, "Indulge // Excess")
    assert t.names().count("Treasure Token") == 2 and len(t.cards("exile")) == 1


def test_consumed() -> None:
    t = Chooser([], ["Consume Spirit"])
    t.cast("Consume Spirit", 4, THEM)
    assert t.life() == (24, 16)


def test_an_evil_one() -> None:
    t = Chooser([], ["Too Evil to Stay Dead"], graveyard=[ANGEL, BEAR])
    t.cast("Too Evil to Stay Dead")
    assert t.names() == [BEAR]
    t = Chooser([ANGEL], ["Too Evil to Stay Dead"], graveyard=["Shivan Dragon"])
    t.cast("Too Evil to Stay Dead", kicked=True)
    assert "Shivan Dragon" in t.names() and t.the(ANGEL).tapped


def test_awakening() -> None:
    e = "Edgar's Awakening"
    t = Chooser([], ["Tormenting Voice", e], graveyard=[BEAR])
    t.cast("Tormenting Voice")
    assert BEAR in t.names("hand") and e in t.names("graveyard")


# ---- Sagas ----


def test_zhalfir() -> None:
    z = "The Phasing of Zhalfir"
    t = Chooser([], [z], [BEAR, GIANT])
    t.cast(z, 1, BEAR)
    assert t.names(player=1) == [GIANT]
    t.to("End")
    t.to("PrecombatMain")
    assert t.names(player=1) == [GIANT]


def test_zhalfirs_end() -> None:
    z = "The Phasing of Zhalfir"
    t = Chooser([ELF], [z], [BEAR, GIANT])
    t.cast(z, 3)
    assert t.names(player=1) == ["Phyrexian Token"] * 2 and t.names() == ["Phyrexian Token"]


@pytest.mark.parametrize(("top", "found"), [("Jace Beleren", 1), (BEAR, 0)])
def test_titans(top: str, found: int) -> None:
    t = Chooser([], ["Urza Assembles the Titans"], library={top: 20})
    t.cast("Urza Assembles the Titans", 1)
    assert hand(t, 0) == found


def test_twice() -> None:
    u, k = "Urza Assembles the Titans", "Jace Beleren"
    t = Chooser([k], [u])
    t.cast(u, 3)
    for _ in range(2):
        t.activate(k)
    assert t.drawn() == 2 and not t.options(T.Activate, k)


def test_a_frightful_return() -> None:
    b = "Braids's Frightful Return"
    t = Chooser([], [b], [BEAR])
    t.cast(b, 3)
    assert t.names(player=1) == [] and t.life() == (20, 20) and t.drawn() == 0
    t = Chooser([], [b])
    t.cast(b, 3)
    assert t.life() == (20, 18) and t.drawn() == 1


# ---- Planeswalkers ----


def test_an_usurper() -> None:
    k = "Kaya, Orzhov Usurper"
    t = Chooser([k], graveyard=[BEAR, "Shock"])
    t.activate(k, BEAR, "Shock")
    assert sorted(t.names("exile")) == [BEAR, "Shock"] and t.life() == (22, 20)
    t = Chooser([k], graveyard=["Shock"])
    t.activate(k, "Shock")
    assert t.life() == (20, 20)


def test_will() -> None:
    k = "Will Kenrith"
    t = Chooser([k], ["Divination", BEAR])
    t.activate(k, ME, nth=1)
    assert t.drawn() == 2
    before = sum(c.tapped for c in t.cards())
    t.cast("Divination")
    assert sum(c.tapped for c in t.cards()) - before == 1


def test_estrids_mask() -> None:
    k = "Estrid, the Masked"
    t = Chooser([k, BEAR])
    t.activate(k, BEAR, nth=1)
    t.the("Mask")
    t.cast  # noqa: B018
    t.to("Upkeep")
    assert "Mask" in t.names()


def test_flame() -> None:
    k = "Chandra, Flame's Catalyst"
    t = Chooser([k], graveyard=["Shock", "Divination"])
    t.activate(k, "Shock", "Shock", THEM, nth=1)
    assert t.life() == (20, 18) and t.names("exile") == ["Shock"]


def test_the_gifted() -> None:
    k = "Saheeli, the Gifted"
    t = Chooser([k, "Bottle Gnomes", BEAR])
    for _ in range(3):
        t.activate(k, nth=0)
        my_next(t, "PrecombatMain")
    t.activate(k, nth=2)
    assert t.names().count("Bottle Gnomes") == 2 and t.names().count(BEAR) == 1
    t.to("End")
    t.settle()
    assert t.names().count("Bottle Gnomes") == 1


def test_oko() -> None:
    k, back = "Oko, Lorwyn Liege", "Oko, Shadowmoor Scion"
    t = Chooser([k, BEAR, ELF], library={"Shock": 60})
    t.to("BeginCombat")
    assert back in t.names()


# ---- Permanents ----


def test_you_win() -> None:
    f = "Fblthp, Impossibly Lost"
    t = Chooser([f, BEAR])
    t.attack(BEAR)
    assert t.drawn() == 1 and f not in t.names()  # Two were drawn, and it went back.
    t = Chooser([f, BEAR], library={ELF: 2})
    t.game.submit(T.Choose(0))
    while t.game.outcome is None:
        d = t.game.decision
        assert d and t.game.observe(0).active == 0
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(BEAR).id: THEM}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)


def test_from_the_grave() -> None:
    for giant, life in ((True, 18), (False, 20)):
        t = Chooser([GIANT if giant else BEAR], graveyard=["Quakebringer"])
        my_next(t, "Upkeep")
        t.settle()
        assert t.life() == (20, life)


def test_visions() -> None:
    v = "Visions of Phyrexia"
    t = Chooser([v], library={BEAR: 20})
    t.to("End")
    t.settle()
    assert t.the("Powerstone Token").tapped


def test_an_aura_of_hers() -> None:
    t = Chooser(["Siona, Captain of the Pyleas", BEAR], ["Pacifism", "Bonesplitter"], [ELF])
    t.cast("Pacifism", ELF)
    assert "Human Soldier Token" not in t.names()
    t = Chooser(["Siona, Captain of the Pyleas", BEAR], ["Pacifism"])
    t.cast("Pacifism", BEAR)
    assert "Human Soldier Token" in t.names()


def test_archnemesis() -> None:
    a = "Archnemesis"
    t = Chooser([BEAR], [a])
    t.cast(a)
    t.attack(BEAR)
    assert t.life() == (22, 20 - 2 - 2) and t.drawn() == 1


def test_a_friend() -> None:
    f = "Animal Friend"
    t = Chooser([BEAR, "Bonesplitter"], [f])
    t.cast(f, BEAR)
    t.activate("Bonesplitter")
    t.attack(BEAR)
    assert counters(t, "Squirrel Token") == {"+1/+1": 1}


def test_a_dj() -> None:
    d = "Three Dog, Galaxy News DJ"
    t = Chooser([d, BEAR, ELF], ["Unholy Strength"])
    t.cast("Unholy Strength", d)
    t.attack(d, BEAR, ELF)
    assert t.names().count("Unholy Strength") == 2 and t.size(BEAR) == (4, 3)


def test_a_settlement() -> None:
    t = Chooser(["Preston Garvey, Minuteman"])
    t.to("BeginCombat", "Forest")
    assert "Settlement" in t.names()


def test_was_enchanted() -> None:
    g = "Gunner Conscript"
    t = Chooser([g, "Bonesplitter"], ["Murder"])
    t.activate("Bonesplitter")
    t.cast("Murder", g)
    assert t.names().count("Junk Token") == 1
    t = Chooser([g], ["Murder"])
    t.cast("Murder", g)
    assert "Junk Token" not in t.names()
    t = Chooser([g, "Bonesplitter"], ["Murder", "Unholy Strength"])
    t.activate("Bonesplitter")
    t.cast("Unholy Strength", g)
    t.cast("Murder", g)
    assert t.names().count("Junk Token") == 2


def test_a_harbinger() -> None:
    t = Chooser(["Garruk's Harbinger"], library={BEAR: 20})
    t.attack("Garruk's Harbinger", picks=[BEAR])
    assert t.names("hand") == [BEAR] and size_of_library(t) == 19


def test_quanar() -> None:
    t = Chooser(["Icewrought Sentry"], [], [BEAR])
    t.attack("Icewrought Sentry")
    assert t.the(BEAR).tapped and t.life()[1] == 20 - 2 - 2


def test_soil() -> None:
    t = Chooser(["Night Soil"], graveyard=[BEAR])
    assert not t.options(T.Activate, "Night Soil")
    t = Chooser(["Night Soil"], graveyard=[BEAR, ELF])
    t.activate("Night Soil")
    assert "Saproling Token" in t.names() and sorted(t.names("exile")) == [ELF, BEAR]


def test_an_urchin() -> None:
    u = "Shadow Urchin"
    t = Chooser([u], ["Triskelion", "Murder", BEAR, "Murder"], library={"Shock": 20})
    t.cast("Triskelion")
    t.cast("Murder", "Triskelion")
    assert t.names("exile") == ["Shock"] * 3 and casting(t, 0) == ["Shock"] * 3
    t.cast(BEAR)
    t.cast("Murder", BEAR)
    assert t.names("exile") == ["Shock"] * 3


def test_a_widow() -> None:
    g = "Llanowar Greenwidow"
    t = Chooser([], ["Murder"], graveyard=[g])
    before = sum(c.tapped for c in t.cards())
    t.activate(g)
    assert t.the(g).tapped and sum(c.tapped for c in t.cards()) - before - 1 == 8 - 5
    t.cast("Murder", g)
    assert t.names("exile") == [g]


def test_webs() -> None:
    s = "Spiders-Man, Heroic Horde"
    t = Chooser([], [s])
    t.cast(s)
    assert t.names() == [s] and t.life() == (20, 20)


def test_leyline() -> None:
    t = Chooser(["Leyline of Combustion", BEAR], [], their_hand=["Shock"])
    t.to("End")
    while t.game.observe(0).step != "PrecombatMain":
        t.game.submit(T.Choose(0))
    begun(t, "Shock", BEAR)
    t.settle()
    assert t.life() == (20, 18)


def test_an_academy() -> None:
    t = Chooser(["Nephalia Academy"], [BEAR], their_hand=["Mind Rot"])
    t.to("End")
    while t.game.observe(0).step != "PrecombatMain":
        t.game.submit(T.Choose(0))
    begun(t, "Mind Rot", ME)
    t.settle()
    assert t.names("graveyard") == [] and t.names("hand") == [] and size_of_library(t) == 41


def test_a_fire_lord() -> None:
    o = "Fire Lord Ozai"
    t = Chooser([o, BEAR], ["Shock"], library={"Forest": 20})
    t.activate(o)
    assert len(t.cards("exile", 1)) == 1


def test_a_torgaar() -> None:
    t = Chooser([], ["Torgaar, Famine Incarnate"])
    t.cast("Torgaar, Famine Incarnate", THEM)
    assert t.life() == (20, 10)


def test_storm() -> None:
    s = "Storm, Windrider"
    t = Chooser([s, BEAR], ["Giant Growth"])
    t.cast("Giant Growth", BEAR)
    assert "Flying" in t.keywords(BEAR)


def test_ms_marvel() -> None:
    m = "Ms. Marvel, Kamala Khan"
    t = Chooser([m], ["Giant Growth", BEAR, ELF, GIANT])
    t.cast("Giant Growth", m)
    assert t.size(m) == (4 + 3, t.the(m).toughness)


def test_wishes() -> None:
    i = "Illuna, Apex of Wishes"
    for onto in (True, False):
        t = Chooser([BEAR], [i], library={GIANT: 20})
        t.game.submit(T.Choose(t.options(T.Cast, i)[0]))
        t.game.submit(T.Choose(1))  # For its mutate cost.
        t.settle(BEAR, yes=onto)
        assert (GIANT in t.names()) == onto and (GIANT in t.names("hand")) != onto


def test_a_gambit() -> None:
    v = "Vault 21: House Gambit"
    t = Chooser([], [v, *["Shock"] * 4], library={"Shock": 9})
    t.cast(v)
    t.to("End")
    t.to("PrecombatMain")
    assert t.names().count("Treasure Token") == 0


def test_the_master() -> None:
    m = "The Master, Gallifrey's End"
    t = Chooser([m, "Bottle Gnomes"], ["Murder"])
    t.cast("Murder", "Bottle Gnomes", Mode(1))
    assert t.names("exile") == ["Bottle Gnomes"] and "Bottle Gnomes" in t.names()
    assert t.life() == (20, 20)


def test_etratas_cloak() -> None:
    e = "Etrata, Deadly Fugitive"
    t = against({"Lightning Bolt": 20}, [e], [])
    t.attack(e)
    (down,) = [c for c in t.cards() if c.face_down]
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    does = [
        i for i, o in enumerate(d.kind.options) if isinstance(o, T.Activate) and o.source == down.id
    ]
    before = t.life()[1]
    t.game.submit(T.Choose(does[-1]))
    t.settle("Lightning Bolt", THEM)
    assert t.life()[1] == before - 3 and not [c for c in t.cards() if c.face_down]


def test_agrus() -> None:
    a = "Agrus Kos, Eternal Soldier"
    t = Chooser([a, BEAR, ELF, "Benevolent Bodyguard"])
    t.activate("Benevolent Bodyguard", a, "White")
    assert t.names() == sorted([a, BEAR, ELF])
