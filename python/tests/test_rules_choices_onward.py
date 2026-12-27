"""More single cards, played: what attacks and is attacked, what comes back, and what is cast from somewhere
else. What is expected was written from the texts, the rulings, and the rules."""

import pytest
from test_rules_choices import Chooser, Mode
from test_rules_choices_alone import against, hand
from test_rules_choices_latest import begun
from test_rules_choices_solo import counters, my_next

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
ZOMBIE = "Walking Corpse"
ME, THEM = T.Player(0), T.Player(1)


# ---- Cast from somewhere else ----


def test_a_pool() -> None:
    k = "Knowledge Pool"
    t = Chooser([], [k, "Shock"], library={"Lightning Bolt": 20})
    t.cast(k)
    assert t.names("exile") == ["Lightning Bolt"] * 3
    t.cast("Shock", THEM, "Lightning Bolt", THEM)
    assert t.life() == (20, 17)
    assert t.names("exile") == ["Lightning Bolt"] * 2 + ["Shock"]


def test_bilbo() -> None:
    b = "Bilbo, Thief in the Night"
    t = Chooser([b], graveyard=["Shock", BEAR])
    t.attack(b, picks=["Shock", THEM])
    assert t.life() == (20, 16) and t.names("exile") == ["Shock"]


def test_bilbo_and_an_artifact() -> None:
    b = "Bilbo, Thief in the Night"
    t = Chooser([b], graveyard=["Bonesplitter"])
    t.attack(b, picks=["Bonesplitter", "Bonesplitter"])
    assert "Bonesplitter" in t.names()


@pytest.mark.parametrize("casts", [True, False])
def test_kaervek(casts: bool) -> None:
    k = "Kaervek, the Punisher"
    t = Chooser([k], ["Shock"], graveyard=["Sign in Blood", "Divination"])
    more = ["Sign in Blood", THEM] if casts else []
    t.cast("Shock", THEM, "Sign in Blood", *more, yes=casts)
    assert t.names("exile") == ["Sign in Blood"]
    assert t.life() == ((18, 16) if casts else (20, 18))


def test_rocco() -> None:
    r = "Rocco, Street Chef"
    t = Chooser([r], library={"Mountain": 40})
    t.to("End")
    t.to("PrecombatMain")
    t.to("End")
    t.to("PrecombatMain")
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    mine = {c.id for c in t.cards("exile")}
    (land,) = [i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) in mine]
    t.game.submit(T.Choose(land))
    t.settle(r)
    assert counters(t, r) == {"+1/+1": 1} and "Food Token" in t.names()


@pytest.mark.parametrize("where", ["hand", "graveyard"])
def test_anrakyr(where: str) -> None:
    a = "Anrakyr the Traveller"
    held = {"hand": ["Bonesplitter"]} if where == "hand" else {}
    dead = {"graveyard": ["Bonesplitter"]} if where == "graveyard" else {}
    t = Chooser([a], held.get("hand", []), **dead)
    t.attack(a, picks=["Bonesplitter", "Bonesplitter"])
    assert "Bonesplitter" in t.names() and t.life()[0] == 19


def test_a_dragon() -> None:
    d = "Transcendent Dragon"
    t = Chooser([], [d, "Lightning Bolt"])
    begun(t, "Lightning Bolt", ME)
    t.cast(d, "Lightning Bolt", "Lightning Bolt", THEM)
    assert t.life() == (20, 17) and not t.names("exile")


def test_marvo() -> None:
    m = "Marvo, Deep Operative"
    t = Chooser([m], [ANGEL], library={ANGEL: 20})
    t.attack(m, picks=[ANGEL, ANGEL])
    assert ANGEL in t.names() and t.names("hand") == [ANGEL]


def test_marvo_loses() -> None:
    m = "Marvo, Deep Operative"
    t = against({ANGEL: 20}, [m], [ANGEL])
    t.attack(m)
    assert t.names("hand") == [ANGEL] and ANGEL not in t.names()


def test_azula() -> None:
    a = "Azula, Cunning Usurper"
    t = against({"Plains": 20}, [], [a], theirs=[BEAR], their_graveyard=["Shock", "Plains"])
    t.cast(a)
    assert t.names("exile", 1) == [BEAR, "Shock"]
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    ids = {c.id: c.name for c in t.cards("exile", 1)}
    there = {ids.get(getattr(o, "card", None)) for o in d.kind.options if isinstance(o, T.Cast)}
    assert {BEAR, "Shock"} <= there


def test_ragavan() -> None:
    b = "Baral and Kari Zev"
    t = Chooser([b], ["Lightning Helix", "Shock", "Divination"])
    t.cast("Lightning Helix", THEM, "Shock", THEM)
    assert t.life() == (23, 15) and "First Mate Ragavan" not in t.names()
    t.cast("Divination")
    assert "First Mate Ragavan" not in t.names()


def test_no_lesser_spell() -> None:
    b = "Baral and Kari Zev"
    t = Chooser([b], ["Shock", "Lightning Bolt"])
    t.cast("Shock", THEM)
    assert t.size("First Mate Ragavan") == (2, 1)
    assert "Haste" in t.keywords("First Mate Ragavan") and t.names("hand") == ["Lightning Bolt"]


def test_bre() -> None:
    b = "Bre of Clan Stoutarm"
    t = Chooser([b], ["Healing Salve"], library={GIANT: 40})
    t.cast("Healing Salve", Mode(0), ME)
    t.to("End")
    assert GIANT in t.names("hand") and GIANT not in t.names()


def test_bre_casts() -> None:
    b = "Bre of Clan Stoutarm"
    t = Chooser([b], ["Healing Salve"], library={BEAR: 40})
    t.cast("Healing Salve", Mode(0), ME)
    t.to("End", BEAR)
    assert BEAR in t.names() and not t.names("hand")


def test_bre_gains_nothing() -> None:
    t = Chooser(["Bre of Clan Stoutarm"], library={BEAR: 40})
    t.to("End")
    assert BEAR not in t.names() and not t.names("exile")


def test_a_mindleech() -> None:
    m = "Mindleech Mass"
    t = Chooser([m], theirs=[], their_hand=[BEAR, "Plains"])
    t.attack(m, picks=[BEAR])
    assert BEAR in t.names() and hand(t) == 1


def test_kethis() -> None:
    k = "Kethis, the Hidden Hand"
    kin = ["Isamaru, Hound of Konda", "Thalia, Guardian of Thraben", "Goblin Chieftain"]
    t = Chooser([k], graveyard=["Thalia, Heretic Cathar", "Karakas", *kin])
    assert not t.options(T.Cast, kin[0])
    t.activate(k, "Thalia, Heretic Cathar", kin[1])
    assert t.options(T.PlayLand, "Karakas") and not t.options(T.Cast, "Goblin Chieftain")
    t.cast(kin[0])
    assert kin[0] in t.names()


def test_a_mist() -> None:
    p = "Primordial Mist"
    t = Chooser([p], library={BEAR: 40})
    t.to("End")
    assert any(c.face_down for c in t.cards())
    my_next(t, "PrecombatMain")
    before = t.names("hand").count(BEAR)
    t.activate(p)
    assert t.names("exile") == [BEAR]
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    (one,) = [c.id for c in t.cards("exile")]
    (i, *_) = [i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) == one]
    t.game.submit(T.Choose(i))
    t.settle()
    assert BEAR in t.names() and t.names("hand").count(BEAR) == before


def test_kotis() -> None:
    k = "Kotis, Sibsig Champion"
    t = Chooser([k], graveyard=[BEAR, GIANT, "Shock", "Divination", "Plains"])
    t.cast(BEAR, "Shock", "Divination", "Plains")
    assert BEAR in t.names() and counters(t, k) == {"+1/+1": 2}
    assert len(t.cards("exile")) == 3


def test_kotis_from_the_hand() -> None:
    k = "Kotis, Sibsig Champion"
    t = Chooser([k], [BEAR])
    t.cast(BEAR)
    assert not counters(t, k)


# ---- Copies ----


def test_a_dynamo() -> None:
    p = "The Peregrine Dynamo"
    t = Chooser([p, "Niv-Mizzet, the Firemind", "Prodigal Sorcerer"])
    begun_ability(t, "Niv-Mizzet, the Firemind")
    t.activate(p, one_on_the_stack(t))
    assert t.drawn() == 2


def begun_ability(t: Chooser, name: str, *picks: object) -> None:
    t.game.submit(T.Choose(t.options(T.Activate, name)[0]))
    left = list(picks)
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(left, True, False)
    assert not left


def one_on_the_stack(t: Chooser) -> object:
    return t.game.observe(0).stack[-1].id


def test_a_dynamo_wants_a_legend() -> None:
    p = "The Peregrine Dynamo"
    t = Chooser([p, "Prodigal Sorcerer"])
    begun_ability(t, "Prodigal Sorcerer", THEM)
    assert not t.options(T.Activate, p)


@pytest.mark.parametrize("pays", [True, False])
def test_satya(pays: bool) -> None:
    s = "Satya, Aetherflux Genius"
    t = Chooser([s, BEAR])
    t.attack(s, picks=[BEAR])
    assert t.names().count(BEAR) == 2 and t.life() == (20, 15)
    t.to("End", yes=pays)
    assert t.names().count(BEAR) == (2 if pays else 1)


def test_the_verse() -> None:
    s = "Spider-Verse"
    t = Chooser([s], graveyard=["Firebolt", "Faithless Looting"])
    t.cast("Firebolt", THEM, THEM)
    assert t.life() == (20, 16)


def test_the_verse_and_the_hand() -> None:
    t = Chooser(["Spider-Verse"], ["Shock"])
    t.cast("Shock", THEM)
    assert t.life() == (20, 18)


@pytest.mark.parametrize("x", [1, 5])
def test_a_red_twilight(x: int) -> None:
    r = "Red Sun's Twilight"
    t = Chooser([], [r], ["Bonesplitter", "Sol Ring"])
    t.cast(r, x, "Bonesplitter", *(["Sol Ring"] if x > 1 else []))
    assert t.names(player=1) == (["Sol Ring"] if x == 1 else [])
    assert t.names() == (["Bonesplitter", "Sol Ring"] if x > 1 else [])
    t.to("End")
    assert not t.names()


def test_a_mirror_lake() -> None:
    m = "Littjara Mirrorlake"
    t = Chooser([m, BEAR])
    t.activate(m, nth=0)
    assert sorted(c.power for c in t.cards() if c.name == BEAR) == [2, 3]


def test_arna() -> None:
    a = "Arna Kennerüd, Skycaptain"
    t = Chooser([a, BEAR, "Bonesplitter"], ["Battlegrowth"])
    t.cast("Battlegrowth", BEAR)
    t.activate("Bonesplitter", BEAR)
    t.attack(BEAR)
    assert counters(t, BEAR) == {"+1/+1": 2} and t.names().count("Bonesplitter") == 2
    assert t.life() == (20, 12)


def test_taskmaster() -> None:
    m = "Taskmaster, Mercenary Mimic"
    t = Chooser([m], theirs=[ANGEL])
    t.to("End")
    t.to("Upkeep")
    t.to("End")
    t.to("PrecombatMain", ANGEL)
    assert t.size(m) == (4, 4) and "Flying" in t.keywords(m)
    assert set(t.the(m).subtypes) == {"Human", "Mercenary", "Villain"}


@pytest.mark.parametrize("yes", [True, False])
def test_the_mimeoplasm(yes: bool) -> None:
    m = "The Mimeoplasm"
    t = Chooser([BEAR], [m], graveyard=[ANGEL, GIANT])
    if yes:
        t.cast(m, ANGEL, GIANT, ANGEL)
        assert t.size(ANGEL) == (7, 7) and t.names("exile") == [GIANT, ANGEL]
    else:
        t.cast(m, yes=False)
        assert m in t.names("graveyard") and not t.names("exile")


# ---- What attacks ----


def test_hylda() -> None:
    t = Chooser(["Hylda of the Icy Crown", BEAR], ["Pressure Point"], [GIANT])
    t.cast("Pressure Point", GIANT, Mode(1))
    assert t.size(BEAR) == (3, 3)


def test_hylda_and_your_own() -> None:
    t = Chooser(["Hylda of the Icy Crown", BEAR], ["Pressure Point"])
    t.cast("Pressure Point", BEAR)
    assert not counters(t, "Hylda of the Icy Crown")


def test_sharae() -> None:
    t = Chooser(["Sharae of Numbing Depths"], ["Pressure Point", "Pressure Point"], [GIANT, BEAR])
    t.cast("Pressure Point", GIANT)
    assert t.drawn() == 2
    t.cast("Pressure Point", BEAR)
    assert t.drawn() == 3


@pytest.mark.parametrize("yes", [True, False])
def test_a_heavy(yes: bool) -> None:
    s = "Shakedown Heavy"
    t = Chooser([s])
    d = None
    while not (d and d.reason == "Attackers"):
        t.game.submit(T.Choose(0)) if d else None
        d = t.game.decision
    t.game.submit(T.Attack({t.the(s).id: THEM}))
    t.settle(yes=yes)
    t.to("End")
    assert t.life() == (20, 20 if yes else 14) and t.drawn() == yes
    assert t.the(s).tapped != yes


def test_a_mastiff() -> None:
    m = "Iron Mastiff"
    seen = set()
    for seed in range(1, 25):
        t = Chooser([m], [], [], seed=seed)
        t.attack(m)
        seen.add(t.life())
    assert seen <= {(16, 16), (20, 12)} and len(seen) == 2


def test_fangorn() -> None:
    f = "Fangorn, Tree Shepherd"
    t = Chooser([f, "Bosk Banneret"])
    t.attack(f, "Bosk Banneret")
    assert t.game.observe(0).players[0].mana == ("Green",) * 4


def test_a_launcher() -> None:
    n = "Nuka-Nuke Launcher"
    t = Chooser([n, BEAR], [], their_hand=["Shock"])
    t.activate(n, BEAR)
    t.attack(BEAR)
    t.to("End")
    t.to("PrecombatMain")
    t.cast("Shock", ME)
    assert dict(t.game.observe(0).players[1].counters) == {"rad": 2}


def test_the_witch_king() -> None:
    w = "Witch-king, Bringer of Ruin"
    t = Chooser([w], theirs=[ANGEL, BEAR, GIANT])
    t.attack(w)
    assert t.names(player=1) == [GIANT, ANGEL]


@pytest.mark.parametrize(("held", "drawn", "enters"), [(1, 2, False), (3, 0, True)])
def test_mr_foxglove(held: int, drawn: int, enters: bool) -> None:
    f = "Mr. Foxglove"
    t = Chooser([f], [BEAR] * held, their_hand=["Plains"] * 3)
    t.attack(f, picks=[BEAR] if enters else [])
    assert t.drawn() == drawn and (BEAR in t.names()) == enters


def test_scriv() -> None:
    s = "Scriv, the Obligator"
    t = Chooser([], [s], [BEAR])
    t.cast(s, BEAR)
    assert "Contract" in t.names()
    t.to("End")
    while not (t.game.decision and t.game.decision.reason == "Attackers"):
        t.game.submit(T.Choose(0))
    t.game.submit(T.Attack({t.the(BEAR).id: ME}))
    t.to("End")
    assert t.life() == (18, 18)


def test_grothama() -> None:
    g = "Grothama, All-Devouring"
    t = Chooser([BEAR, "Craw Wurm"], ["Lightning Bolt"], [g])
    t.attack("Craw Wurm")
    assert "Craw Wurm" not in t.names() and t.the(g).damage == 6
    t.cast("Lightning Bolt", g)
    assert g not in t.names(player=1) and t.drawn() == 9 and t.drawn(1) == 0


def test_a_shredder() -> None:
    s = "Shark Shredder, Killer Clone"
    t = against({"Plains": 20}, [s], [], their_graveyard=[BEAR])
    t.attack(s, picks=[BEAR])
    assert BEAR in t.names() and t.the(BEAR).tapped


# ---- What is dealt, exiled, and destroyed ----


def test_archon() -> None:
    t = Chooser([], ["Archon of Coronation", "Lightning Bolt", "Sign in Blood"])
    t.cast("Archon of Coronation")
    t.cast("Lightning Bolt", ME)
    assert t.life() == (20, 20)
    t.cast("Sign in Blood", ME)
    assert t.life() == (18, 20)


def test_archon_and_no_monarch() -> None:
    t = Chooser(["Archon of Coronation"], ["Lightning Bolt"])
    t.cast("Lightning Bolt", ME)
    assert t.life() == (17, 20)


def test_cair_andros() -> None:
    f = "Fall of Cair Andros"
    t = Chooser([f], ["Lightning Bolt"], [BEAR])
    t.cast("Lightning Bolt", BEAR)
    assert t.size("Orc Army Token") == (1, 1)


@pytest.mark.parametrize("ends", ["End", "Upkeep"])
def test_an_urn(ends: str) -> None:
    c = "Colfenor's Urn"
    walls = ["Hill Giant", "Craw Wurm", ANGEL, "Air Elemental"]
    t = Chooser([c, *walls], ["Damnation"])
    t.cast("Damnation")
    assert t.names("exile") == sorted([ANGEL, "Air Elemental", "Craw Wurm"])
    t.to(ends)
    assert t.names() == sorted([ANGEL, "Air Elemental", "Craw Wurm"])
    assert c in t.names("graveyard")


def test_a_rift() -> None:
    u = "Underdark Rift"
    t = Chooser([u], theirs=[BEAR])
    t.activate(u, nth=0)
    assert not t.names(player=1) and t.names("exile") == [u] and t.drawn(1) == -1


@pytest.mark.parametrize("angel", [True, False])
def test_shilgengar(angel: bool) -> None:
    s = "Shilgengar, Sire of Famine"
    it = ANGEL if angel else BEAR
    t = Chooser([s, it])
    t.activate(s)
    assert t.names().count("Blood Token") == (4 if angel else 1)


def test_a_giver_of_dread() -> None:
    e = "Etrata, the Silencer"
    t = Chooser([e], theirs=[BEAR, GIANT])
    t.attack(e, picks=[GIANT])
    assert t.names(player=1) == [BEAR] and t.names("exile", 1) == [GIANT]
    assert e not in t.names() and t.drawn() == -1 and t.game.decision


def test_a_godsend() -> None:
    g = "Godsend"
    t = Chooser([g, BEAR], [], [GIANT], their_hand=[GIANT, "Shock"])
    t.activate(g, BEAR)
    d = t.game.decision
    while d and d.reason != "Blockers":
        t.game.submit(T.Attack({t.the(BEAR).id: THEM}) if d.reason == "Attackers" else T.Choose(0))
        d = t.game.decision
    t.game.submit(T.Block({t.the(GIANT).id: (t.the(BEAR).id,)}))
    t.settle(GIANT)
    assert t.names("exile", 1) == [GIANT]
    t.to("End")
    t.to("PrecombatMain")
    assert t.options(T.Cast, "Shock") and not t.options(T.Cast, GIANT)


def test_a_behemoth() -> None:
    b = "Behemoth of Vault 0"
    t = Chooser([], [b, "Doom Blade"], [ANGEL, "Bonesplitter"])
    t.cast(b)
    t.cast("Doom Blade", b, "Bonesplitter")
    assert t.names(player=1) == [ANGEL]


def test_a_behemoth_cannot_pay() -> None:
    b = "Behemoth of Vault 0"
    t = Chooser([], [b, "Doom Blade"], [ANGEL])
    t.cast(b)
    t.cast("Doom Blade", b, ANGEL)
    assert t.names(player=1) == [ANGEL]


def test_a_devourer() -> None:
    i = "Intellect Devourer"
    t = Chooser([], [i], their_hand=["Shock"])
    t.cast(i)
    assert t.names("exile", 1) == ["Shock"] and hand(t) == 0
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    (shock,) = [c.id for c in t.cards("exile", 1)]
    assert any(getattr(o, "card", None) == shock for o in d.kind.options)


# ---- What enters and comes back ----


def test_geralf() -> None:
    t = Chooser(["Geralf, the Fleshwright"], [ZOMBIE, ZOMBIE, BEAR])
    t.cast(ZOMBIE)
    assert t.size(ZOMBIE) == (2, 2)
    t.cast(BEAR)
    assert t.size("Zombie Rogue Token") == (3, 3)


@pytest.mark.parametrize("way", [0, 1])
def test_a_raptor(way: int) -> None:
    d = "Deathmist Raptor"
    t = Chooser([], ["Exalted Angel"], graveyard=[d])
    t.do(T.CastAs, "Exalted Angel")
    d_ = t.game.decision
    assert d_ and isinstance(d_.kind, T.ChooseOne)
    (up,) = [i for i, o in enumerate(d_.kind.options) if isinstance(o, T.TurnFaceUp)]
    t.game.submit(T.Choose(up))
    t.settle(Mode(way))
    assert d not in t.names("graveyard")
    assert (d in t.names()) == (way == 0) and any(c.face_down for c in t.cards()) == (way == 1)


@pytest.mark.parametrize("dies", [True, False])
def test_lobelia(dies: bool) -> None:
    o = "Lobelia Sackville-Baggins"
    t = against({"Plains": 20}, [], [o, "Lightning Bolt"], theirs=[GIANT], their_graveyard=[ANGEL])
    if dies:
        t.cast("Lightning Bolt", GIANT)
    t.cast(o)
    assert t.names("exile", 1) == ([GIANT] if dies else [])
    assert t.names().count("Treasure Token") == (3 if dies else 0)


def test_anax() -> None:
    a = "Anax, Hardened in the Forge"
    t = Chooser([a, BEAR, "Craw Wurm"], ["Doom Blade", "Doom Blade"])
    t.cast("Doom Blade", BEAR)
    assert t.names().count("Satyr Token") == 1
    t.cast("Doom Blade", "Craw Wurm")
    assert t.names().count("Satyr Token") == 3


def test_a_baldric() -> None:
    m = "Multiclass Baldric"
    t = Chooser([m, BEAR, "Elvish Visionary", "Goblin Piker"])
    t.activate(m, BEAR)
    assert "Haste" in t.keywords(BEAR) and "Flying" not in t.keywords(BEAR)


def test_sigurd() -> None:
    s = "Sigurd, Jarl of Ravensthorpe"
    t = Chooser([s, BEAR], ["History of Benalia"])
    t.cast("History of Benalia", BEAR)
    assert t.size(BEAR) == (3, 3)
    t.attack(s)
    t.activate(s, "History of Benalia", Mode(1))
    assert not counters(t, "History of Benalia").get("lore")


def test_an_initiative() -> None:
    n = "Legion's Initiative"
    t = Chooser([n, BEAR, ELF])
    t.activate(n)
    assert t.names("exile") == sorted([n, ELF, BEAR]) and not t.names()
    t.to("BeginCombat")
    assert t.names() == [ELF, BEAR] and "Haste" in t.keywords(BEAR)


def test_a_meek_sword() -> None:
    s = "Sword of the Meek"
    t = Chooser([], ["Savannah Lions", "Elvish Visionary"], graveyard=[s])
    t.cast("Savannah Lions")
    assert s in t.names("graveyard")
    t.cast("Elvish Visionary")
    assert s in t.names() and t.size("Elvish Visionary") == (2, 3)


def test_belzenlok() -> None:
    d = "Demonlord Belzenlok"
    t = Chooser([], [d], library={BEAR: 20})
    t.cast(d)
    assert t.names("hand") == [BEAR] and t.life() == (19, 20)


def test_belzenlok_goes_on() -> None:
    d = "Demonlord Belzenlok"
    t = Chooser([], [d], library={"Craw Wurm": 3, "Plains": 2})
    t.cast(d)
    assert t.names("hand") == ["Craw Wurm"] * 3 and t.life() == (17, 20)


@pytest.mark.parametrize("pays", [True, False])
def test_a_racket(pays: bool) -> None:
    t = Chooser(["Protection Racket"], library={GIANT: 40})
    for step in ("End", "Upkeep", "End"):
        t.to(step)
    t.to("Upkeep", yes=pays)
    assert t.life() == (20, 16 if pays else 20)
    assert t.names("exile" if pays else "hand") == [GIANT]


def test_a_desert_war() -> None:
    t = Chooser(["Desert Warfare", *["Desert"] * 5])
    t.to("BeginCombat")
    assert t.names().count("Sand Warrior Token") == 5


def test_a_desert_peace() -> None:
    t = Chooser(["Desert Warfare", *["Desert"] * 4])
    t.to("BeginCombat")
    assert "Sand Warrior Token" not in t.names()


def test_the_great_goblin() -> None:
    t = Chooser(["The Great Goblin", BEAR], ["Battlegrowth", "Battlegrowth"])
    t.cast("Battlegrowth", BEAR)
    assert t.life() == (20, 20)
    t.cast("Battlegrowth", "The Great Goblin", THEM)
    assert t.life() == (20, 18)


def test_a_cyclone() -> None:
    c = "Cyclone Summoner"
    t = Chooser([GIANT, BEAR], [c], [ANGEL, "Bonesplitter"])
    t.cast(c)
    assert t.names() == sorted([GIANT, c]) and not t.names(player=1)
    assert t.names("hand") == [BEAR] and any(x.name == "Plains" for x in t.cards())


@pytest.mark.parametrize("bins", [True, False])
def test_a_prodder(bins: bool) -> None:
    t = Chooser(["Sin Prodder"], library={GIANT: 40})
    for step in ("End", "Upkeep", "End"):
        t.to(step)
    t.to("Upkeep", yes=bins)
    assert t.life() == (20, 16 if bins else 20)
    assert t.names("graveyard" if bins else "hand") == [GIANT]


@pytest.mark.parametrize(("bolt", "daleks"), [("Lightning Bolt", 1), ("Shock", 0)])
def test_davros(bolt: str, daleks: int) -> None:
    t = Chooser(["Davros, Dalek Creator"], [bolt])
    t.cast(bolt, THEM)
    t.to("End", *([Mode(0)] if daleks else []))
    assert t.names().count("Dalek Token") == daleks and t.drawn() == daleks


def test_a_druid() -> None:
    r = "Rootweaver Druid"
    t = against({"Forest": 20}, [], [r])
    mine, theirs = len(t.cards()), len(t.cards(player=1))
    t.cast(r)
    assert len(t.cards()) == mine + 2 and len(t.cards(player=1)) == theirs + 2


def test_a_druid_and_nobody() -> None:
    r = "Rootweaver Druid"
    t = against({"Forest": 20}, [], [r])
    mine, theirs = len(t.cards()), len(t.cards(player=1))
    t.cast(r, yes=False)
    assert len(t.cards()) == mine + 1 and len(t.cards(player=1)) == theirs


def test_lily() -> None:
    b = "Lily Bowen, Raging Grandma"
    t = Chooser([], [b])
    t.cast(b)
    my_next(t, "Upkeep")
    assert counters(t, b) == {"+1/+1": 4}


def test_a_bibliophile() -> None:
    v = "Voracious Bibliophile"
    t = Chooser([v], ["Shock", "Divination"])
    t.cast("Shock", THEM)
    assert t.drawn() == 1
    t.cast("Divination")
    assert t.drawn() == 3


def test_shikari() -> None:
    t = Chooser(["Leonin Shikari", BEAR, "Bonesplitter"])
    t.to("BeginCombat")
    assert t.options(T.Activate, "Bonesplitter")


def test_liliana() -> None:
    n = "Liliana the Repentant"
    t = Chooser([n], graveyard=[BEAR])
    t.activate(n, BEAR)
    assert BEAR in t.names() and counters(t, n) == {"+1/+1": 1} and not t.options(T.Activate, n)


# ---- Instants and sorceries ----


def test_a_laboratory() -> None:
    e = "Empty the Laboratory"
    t = Chooser([ZOMBIE, ZOMBIE], [e], library={"Gravedigger": 2, BEAR: 5})
    t.cast(e, 2, ZOMBIE, ZOMBIE)
    assert t.names().count("Gravedigger") == 2 and BEAR not in t.names()


def test_schemes() -> None:
    s = "Sorceress's Schemes"
    t = Chooser([], [s], graveyard=["Shock", BEAR])
    t.cast(s, "Shock")
    assert t.names("hand") == ["Shock"] and t.game.observe(0).players[0].mana == ("Red",)


def test_negotiations() -> None:
    h = "Hostile Negotiations"
    t = Chooser([], [h], library={BEAR: 40})
    t.cast(h, Mode(0), Mode(1))
    assert t.names("hand") == [BEAR] * 3 and t.names("graveyard").count(BEAR) == 3
    assert t.life() == (17, 20) and not t.names("exile")


def test_warp() -> None:
    w = "Warp World"
    t = Chooser([GIANT], [w], [BEAR, ANGEL], library={ELF: 40})
    n = len(t.cards()), len(t.cards(player=1))
    t.cast(w)
    assert len(t.cards()) == n[0] and len(t.cards(player=1)) <= n[1]
    assert set(t.names()) <= {ELF, GIANT}


def test_a_feat() -> None:
    f = "Irencrag Feat"
    t = Chooser([], [f, "Shock", "Lightning Bolt"])
    t.cast(f)
    assert t.game.observe(0).players[0].mana == ("Red",) * 7
    t.cast("Shock", THEM)
    assert not t.options(T.Cast, "Lightning Bolt") and t.life() == (20, 18)


@pytest.mark.parametrize("top", [True, False])
def test_a_detour(top: bool) -> None:
    e = "Endless Detour"
    t = Chooser([], [e], [ANGEL])
    t.cast(e, ANGEL, yes=top)
    assert not t.names(player=1) and t.drawn(1) == -1


def test_a_detour_and_a_spell() -> None:
    e = "Endless Detour"
    t = Chooser([], ["Lightning Bolt", e])
    begun(t, "Lightning Bolt", THEM)
    t.cast(e, "Lightning Bolt")
    assert t.life() == (20, 20) and t.names("graveyard") == [e]


def test_a_call() -> None:
    c = "Call for Aid"
    t = Chooser(["Viscera Seer"], [c], [BEAR, GIANT])
    t.cast(c, THEM)
    assert t.names() == sorted([BEAR, GIANT, "Viscera Seer"]) and "Haste" in t.keywords(BEAR)
    t.activate("Viscera Seer")
    assert t.names() == [GIANT, BEAR]
    t.to("PostcombatMain")
    assert t.life() == (20, 20)
    t.to("End")
    t.to("Upkeep")
    assert t.names(player=1) == [GIANT, BEAR]


def test_storm_crows() -> None:
    a = "Attempted Murder"
    t = Chooser([], [a], ["Craw Wurm"])
    t.cast(a, 3, "Craw Wurm")
    crows = t.names().count("Storm Crow")
    gone = "Craw Wurm" not in t.names(player=1)
    down = 4 if gone else counters(t, "Craw Wurm").get("-1/-1", 0)
    assert gone or down == 2 * (3 - crows)


@pytest.mark.parametrize("gift", [True, False])
def test_dewdrops(gift: bool) -> None:
    d = "Dewdrop Cure"
    t = Chooser([], [d], graveyard=[BEAR, ELF, "Savannah Lions", GIANT])
    t.cast(d, BEAR, ELF, *(["Savannah Lions"] if gift else []), kicked=gift)
    assert t.names() == sorted([BEAR, ELF, *(["Savannah Lions"] if gift else [])])
    assert t.drawn(1) == gift


def test_blood_for_bones() -> None:
    b = "Blood for Bones"
    t = Chooser([BEAR], [b], graveyard=[ANGEL, GIANT])
    t.cast(b, ANGEL, BEAR)
    assert t.names() == [ANGEL] and t.names("hand") == [BEAR]


@pytest.mark.parametrize(("mode", "size"), [(0, (3, 2)), (1, (5, 2)), (2, (7, 2))])
def test_a_limit_break(mode: int, size: tuple[int, int]) -> None:
    v = "Vincent's Limit Break"
    t = Chooser([ANGEL], [v, "Shock"])
    t.cast(v, Mode(mode), ANGEL)
    assert t.size(ANGEL) == size
    t.cast("Shock", ANGEL)
    assert t.size(ANGEL) == (4, 4) and t.the(ANGEL).tapped
