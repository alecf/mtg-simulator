"""Single cards once more, played: exchanges, copies, and what counts what was just done. What is expected
was written from the texts, the rulings, and the rules."""

import pytest
from test_rules_choices import Chooser, Mode, meaning, refused
from test_rules_choices_alone import against, hand
from test_rules_choices_solo import counters, my_next

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
KNIGHT = "Bloodthrone Vampire"
ME, THEM = T.Player(0), T.Player(1)


def may_play(t: Chooser, kind: type, name: str, owner: int = 0) -> bool:
    """Whether a card with this name in exile can be cast or played now."""
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne) and d.reason == "Priority"
    ids = {c.id for c in t.cards("exile", owner) if c.name == name}
    return any(isinstance(o, kind) and getattr(o, "card", None) in ids for o in d.kind.options)


def play_it(t: Chooser, name: str, *picks: object, owner: int = 0) -> None:
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    ids = {c.id for c in t.cards("exile", owner) if c.name == name}
    (i, *_) = [i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) in ids]
    t.game.submit(T.Choose(i))
    t.settle(*picks)


# ---- Exchanges and what somebody does together ----


def test_a_role_reversal() -> None:
    r = "Role Reversal"
    t = Chooser([ELF], [r], [ANGEL, "Glorious Anthem"])
    t.cast(r, ELF, ANGEL)
    assert ANGEL in t.names() and ELF in t.names(player=1)


def test_roles_of_different_types() -> None:
    t = Chooser([ELF], ["Role Reversal"], ["Glorious Anthem"])
    t.game.submit(T.Choose(t.options(T.Cast, "Role Reversal")[0]))
    d = t.game.decision
    assert d and isinstance(d.kind, T.SelectObjects)
    # Nothing shares a type with either of them, so that only lands can be exchanged.
    assert t.the(ELF).id not in d.kind.candidates
    assert t.the("Glorious Anthem").id not in d.kind.candidates


def test_somebody_ends_the_turn() -> None:
    o = "Obeka, Brute Chronologist"
    t = Chooser([o])
    t.activate(o)
    assert t.game.observe(0).turn == 6


def test_nobody_ends_the_turn() -> None:
    o = "Obeka, Brute Chronologist"
    t = Chooser([o])
    t.activate(o, yes=False)
    assert t.game.observe(0).step == "PrecombatMain"


def test_a_wastewaker() -> None:
    e = "Eumidian Wastewaker"
    t = Chooser([e], ["Forest"], [], their_hand=["Shock"])
    before = t.drawn()
    t.attack(e)
    # Mine or theirs may have been a land, on the battlefield or from the hand.
    lands = [c for p in (0, 1) for c in t.cards("graveyard", p) if "Land" in c.types]
    assert len(t.cards("graveyard")) == 1 and len(t.cards("graveyard", 1)) == 1
    assert t.drawn() - before == len(lands)


def test_parker_luck() -> None:
    p = "Parker Luck"
    t = against({ANGEL: 20}, [p], [])
    t.to("End")
    assert t.life() == (15, 20) and t.names("hand", 1) == [ANGEL]
    assert hand(t) == 1


def test_a_will() -> None:
    t = Chooser([], ["Domineering Will"], [ANGEL, GIANT])
    t.cast("Domineering Will", ME, ANGEL, GIANT)
    assert t.names() == sorted([ANGEL, GIANT])
    t.to("Upkeep")
    assert t.names(player=1) == sorted([ANGEL, GIANT])


# ---- Exile and cast ----


def test_chiss_goria() -> None:
    c = "Chiss-Goria, Forge Tyrant"
    t = Chooser([c, "Ornithopter"], library={"Myr Enforcer": 40})
    t.attack(c)
    assert t.names("exile") == ["Myr Enforcer"] * 5
    play_it(t, "Myr Enforcer")
    assert "Myr Enforcer" in t.names() and not may_play(t, T.Cast, "Myr Enforcer")


def test_chiss_goria_and_no_artifact() -> None:
    c = "Chiss-Goria, Forge Tyrant"
    t = Chooser([c], library={BEAR: 40})
    t.attack(c)
    assert not may_play(t, T.Cast, BEAR)


def test_a_hospitable_curse() -> None:
    c = "Curse of Hospitality"
    t = against({"Lightning Bolt": 20}, [BEAR], [c])
    t.cast(c, THEM)
    t.attack(BEAR)
    assert t.names("exile", 1) == ["Lightning Bolt"]
    play_it(t, "Lightning Bolt", THEM, owner=1)
    assert t.life()[1] == 15


def test_a_bat() -> None:
    b = "Deep-Cavern Bat"
    t = Chooser([], [b, "Doom Blade"], their_hand=["Shock", "Plains", ANGEL])
    t.cast(b, ANGEL)
    assert t.names("exile", 1) == [ANGEL]


def test_a_bat_that_leaves() -> None:
    b = "Deep-Cavern Bat"
    t = Chooser([], [b, "Shock"], their_hand=[ANGEL])
    t.cast(b, ANGEL)
    t.cast("Shock", b)
    assert not t.names("exile", 1) and t.names("hand", 1) == [ANGEL]


def test_hidetsugu_and_kairi() -> None:
    h = "Hidetsugu and Kairi"
    t = Chooser([h], ["Wrath of God"], library={"Divination": 40})
    t.cast("Wrath of God", "Divination")
    assert t.life() == (20, 17) and t.names("graveyard").count("Divination") == 1


def test_hidetsugu_and_a_land() -> None:
    t = Chooser(["Hidetsugu and Kairi"], ["Wrath of God"], library={"Wasteland": 40})
    t.cast("Wrath of God")
    assert t.life() == (20, 20) and t.names("exile") == ["Wasteland"]


def test_ruinous_powers() -> None:
    r = "The Ruinous Powers"
    t = against({"Lightning Bolt": 40}, [r], [])
    my_next(t, "Upkeep")
    assert "Lightning Bolt" in t.names("exile", 1)
    before = t.life()[1]
    play_it(t, "Lightning Bolt", THEM, owner=1)
    assert t.life()[1] == before - 4


@pytest.mark.parametrize("pays", [False, True])
def test_a_burning_curiosity(pays: bool) -> None:
    b = "Burning Curiosity"
    t = Chooser([GIANT], [b], library={"Shock": 40})
    t.cast(b, kicked=pays)
    assert len(t.names("exile")) == (3 if pays else 2)
    assert t.size(GIANT) == ((2, 2) if pays else (3, 3))
    my_next(t, "PrecombatMain")
    play_it(t, "Shock", THEM)
    assert t.life() == (20, 18)
    t.to("Upkeep")
    assert not may_play(t, T.Cast, "Shock")


def test_narset() -> None:
    n = "Narset, Enlightened Master"
    t = Chooser([n], library={"Lightning Bolt": 40})
    t.attack(n)
    for _ in range(4):
        play_it(t, "Lightning Bolt", THEM)
    assert not t.names("exile") and t.life() == (20, 20 - 3 - 12)


@pytest.mark.parametrize("card", [BEAR, "Wasteland"])
def test_narset_and_creatures(card: str) -> None:
    n = "Narset, Enlightened Master"
    t = Chooser([n], library={card: 40})
    t.attack(n)
    assert not may_play(t, T.Cast, card) and not may_play(t, T.PlayLand, card)


def test_intet() -> None:
    i = "Intet, the Dreamer"
    t = Chooser([i], ["Doom Blade"], library={ANGEL: 40})
    t.attack(i)
    (one,) = t.cards("exile")
    assert one.face_down
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    (n,) = [n for n, o in enumerate(d.kind.options) if getattr(o, "card", None) == one.id]
    t.game.submit(T.Choose(n))
    t.settle()
    assert ANGEL in t.names()


def test_intet_is_gone() -> None:
    i = "Intet, the Dreamer"
    t = Chooser([i], ["Murder"], library={ANGEL: 40})
    t.attack(i)
    t.cast("Murder", i)
    (one,) = t.cards("exile")
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    assert not [o for o in d.kind.options if getattr(o, "card", None) == one.id]


def test_the_ur_sphinx() -> None:
    u = "The Ur-Sphinx"
    t = against({"Lightning Bolt": 40}, [u], [])
    t.attack(u, picks=["Lightning Bolt", THEM])
    assert t.life()[1] == 20 - t.size(u)[0] - 3
    assert t.names("graveyard", 1) == ["Lightning Bolt"]


def test_strago_and_relm() -> None:
    s = "Strago and Relm"
    t = against({GIANT: 20}, [s], [])
    t.activate(s, GIANT)
    assert GIANT in t.names() and "Haste" in t.keywords(GIANT)
    t.to("End")
    assert GIANT not in t.names() and t.names("graveyard", 1) == [GIANT]


def test_an_eye() -> None:
    e = "Eye of the Storm"
    t = Chooser([e], ["Shock", "Lightning Bolt"])
    t.cast("Shock", THEM, "Shock", THEM)
    assert t.life() == (20, 18) and t.names("exile") == ["Shock"]
    t.cast("Lightning Bolt", THEM, "Shock", THEM, "Lightning Bolt", THEM)
    assert t.life() == (20, 13) and t.names("exile") == ["Lightning Bolt", "Shock"]


def test_spelltwine() -> None:
    s = "Spelltwine"
    t = against({"Plains": 20}, [], [s], graveyard=["Shock"], their_graveyard=["Lightning Bolt"])
    t.cast(s, "Shock", THEM, THEM)
    assert t.life() == (20, 15)
    assert t.names("exile") == ["Shock", s] and t.names("exile", 1) == ["Lightning Bolt"]


def test_saruman() -> None:
    s = "Saruman of Many Colors"
    t = against({"Lightning Bolt": 20}, [s], ["Healing Salve", "Divination"])
    t.cast("Healing Salve", Mode(0), ME)
    assert not t.names("graveyard", 1)
    t.cast("Divination", "Lightning Bolt", "Lightning Bolt", THEM)
    assert t.life() == (23, 17) and t.names("exile", 1) == ["Lightning Bolt"]


def test_saruman_and_a_lesser_spell() -> None:
    s = "Saruman of Many Colors"
    t = against({"Divination": 20}, [s], ["Healing Salve", "Shock"])
    t.cast("Healing Salve", Mode(0), ME)
    t.cast("Shock", THEM)
    assert t.names("graveyard", 1) == ["Divination"] * 2 and not t.names("exile", 1)


# ---- Copies ----


def test_altair() -> None:
    a = "Altaïr Ibn-La'Ahad"
    k = "Royal Assassin"
    t = Chooser([a], graveyard=[k, BEAR])
    t.attack(a, picks=[k])
    assert t.names("exile") == [k] and k not in t.names()
    assert t.life()[1] == 20 - t.size(a)[0] - 1


def test_shiko_copies() -> None:
    s = "Shiko and Narset, Unified"
    t = Chooser([s], ["Divination", "Shock"])
    t.cast("Divination")
    assert t.drawn() == 2
    t.cast("Shock", THEM, THEM)
    assert t.life() == (20, 16) and t.drawn() == 2


def test_shiko_draws() -> None:
    s = "Shiko and Narset, Unified"
    t = Chooser([s], ["Divination", "Divination"])
    t.cast("Divination")
    t.cast("Divination")
    assert t.drawn() == 5


def test_an_aegis() -> None:
    a = "Assimilation Aegis"
    t = Chooser([ELF], [a], [ANGEL])
    t.cast(a, ANGEL)
    assert t.names("exile", 1) == [ANGEL]
    t.activate(a, ELF)
    assert ANGEL in t.names() and ELF not in t.names()


@pytest.mark.parametrize("yes", [True, False])
def test_a_blade_of_souls(yes: bool) -> None:
    b = "Blade of Shared Souls"
    t = Chooser([b, ELF, ANGEL])
    t.activate(b, ELF, yes=yes)
    assert t.names().count(ANGEL) == (2 if yes else 1)


# ---- Counters ----


def test_runadi() -> None:
    r = "Runadi, Behemoth Caller"
    t = Chooser([r], [ANGEL, GIANT])
    t.cast(ANGEL)
    assert counters(t, ANGEL) == {"+1/+1": 1}
    t.cast(GIANT)
    assert not counters(t, GIANT)


def test_amzu() -> None:
    a = "Amzu, Swarm's Hunger"
    t = Chooser([a], ["Raise Dead", "Raise Dead"], graveyard=[ANGEL, BEAR])
    t.cast("Raise Dead", ANGEL)
    (token,) = [c for c in t.cards() if c.token]
    assert token.counters == {"+1/+1": 5}
    t.cast("Raise Dead", BEAR)
    assert len([c for c in t.cards() if c.token]) == 1


def test_dyadrine() -> None:
    d = "Dyadrine, Synthesis Amalgam"
    t = Chooser([BEAR], [d, "Battlegrowth"])
    t.cast(d, 3)
    assert counters(t, d) == {"+1/+1": 5}
    t.cast("Battlegrowth", BEAR)
    t.attack(BEAR, picks=[d, BEAR])
    assert counters(t, d) == {"+1/+1": 4} and not counters(t, BEAR)
    assert t.drawn() == 1 and [c.name for c in t.cards() if c.token] == ["Robot Token"]


def test_dyadrine_alone() -> None:
    d = "Dyadrine, Synthesis Amalgam"
    t = Chooser([BEAR], [d])
    t.cast(d, 3)
    t.attack(BEAR)
    assert counters(t, d) == {"+1/+1": 5} and not t.drawn()


def test_a_hellkite() -> None:
    g = "Gluttonous Hellkite"
    t = Chooser([BEAR, ELF], [g], [GIANT])
    t.cast(g, 2, BEAR, ELF)
    assert t.names() == [g] and not t.names(player=1)
    assert counters(t, g) == {"+1/+1": 6}


def test_savage_summoning() -> None:
    s = "Savage Summoning"
    t = Chooser([], [s, BEAR, GIANT], step="Upkeep")
    assert not t.options(T.Cast, BEAR)
    t.cast(s)
    t.cast(BEAR)
    assert counters(t, BEAR) == {"+1/+1": 1} and not t.options(T.Cast, GIANT)


def test_recommission() -> None:
    t = Chooser([], ["Recommission"], graveyard=[BEAR])
    t.cast("Recommission", BEAR)
    assert counters(t, BEAR) == {"+1/+1": 1}


def test_recommission_an_artifact() -> None:
    t = Chooser([], ["Recommission"], graveyard=["Bonesplitter"])
    t.cast("Recommission", "Bonesplitter")
    assert not counters(t, "Bonesplitter")


def test_what_must_be_done() -> None:
    w = "What Must Be Done"
    t = Chooser([], [w], graveyard=["Isamaru, Hound of Konda", BEAR])
    t.cast(w, Mode(1), "Isamaru, Hound of Konda")
    assert t.size("Isamaru, Hound of Konda") == (4, 4)


@pytest.mark.parametrize("way", ["remove", "put"])
def test_a_timebug(way: str) -> None:
    j = "Jhoira's Timebug"
    t = Chooser([j], ["Rift Bolt"])
    t.game.submit(T.Choose(suspends(t, "Rift Bolt")))
    t.settle()
    more = ["Rift Bolt", THEM] if way == "remove" else []
    t.activate(j, "Rift Bolt", Mode(int(way == "put")), *more)
    if way == "remove":
        assert not t.names("exile") and t.life() == (20, 17)  # It was the last one.
        return
    (bolt,) = t.cards("exile")
    assert bolt.counters == {"time": 2}


def suspends(t: Chooser, name: str) -> int:
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    ids = {c.id for c in t.cards("hand") if c.name == name}
    return next(
        i
        for i, o in enumerate(d.kind.options)
        if getattr(o, "card", None) in ids and not isinstance(o, T.Cast)
    )


def test_a_beacon() -> None:
    g = "Gatewatch Beacon"
    w = "Jace Beleren"
    t = Chooser([], [g, w])
    t.cast(g)
    had = counters(t, g).get("loyalty", 0)
    assert had
    t.cast(w)
    assert counters(t, w) == {"loyalty": 4} and counters(t, g).get("loyalty", 0) == had - 1


# ---- What comes back ----


def test_blood_on_the_snow() -> None:
    b = "Blood on the Snow"
    t = Chooser([BEAR, *["Snow-Covered Swamp"] * 3], [b], [GIANT], graveyard=[ANGEL, "Ornithopter"])
    t.cast(b, Mode(0), "Ornithopter")
    assert not t.names(player=1) and "Ornithopter" in t.names() and BEAR not in t.names()


def test_yidaro() -> None:
    y = "Yidaro, Wandering Monster"
    t = Chooser([], [y] * 4)
    for n in range(4):
        cycle(t, y)
        assert (y in t.names()) == (n == 3), n
        assert y not in t.names("graveyard")


def cycle(t: Chooser, name: str) -> None:
    t.do(T.Activate, name)


def test_mirko() -> None:
    m = "Mirko, Obsessive Theorist"
    t = Chooser([m], graveyard=[ELF, ANGEL])
    assert t.size(m)[0] == 1
    t.to("End")
    assert ELF not in t.names()
    t = Chooser([m, "Glorious Anthem"], graveyard=[ELF, ANGEL])
    t.to("End")
    assert counters(t, ELF) == {"finality": 1} and ANGEL not in t.names()


@pytest.mark.parametrize("pays", [False, True])
def test_seconds(pays: bool) -> None:
    b = "Back for Seconds"
    t = Chooser(["Bonesplitter"], [b], graveyard=[ANGEL, BEAR])
    t.cast(b, ANGEL, BEAR, *([BEAR] if pays else []), kicked=pays)
    assert (BEAR in t.names()) == pays
    assert t.names("hand") == ([ANGEL] if pays else sorted([ANGEL, BEAR]))


def test_three_trolls() -> None:
    n = "Tom, Bert, and William"
    t = Chooser([n], ["Murder"])
    t.cast("Murder", n)
    assert t.the(n).types == {"Artifact"}


def test_three_trolls_of_stone() -> None:
    n = "Tom, Bert, and William"
    t = Chooser([n], ["Murder", "Shatter"])
    t.cast("Murder", n)
    t.cast("Shatter", n)
    assert t.names() == [] and n in t.names("graveyard")


def test_revivify() -> None:
    r = "Revivify"
    seen = set()
    for seed in range(1, 14):
        t = Chooser([BEAR, GIANT], [r, "Wrath of God"], seed=seed)
        t.cast("Wrath of God")
        t.cast(r)
        assert BEAR not in t.names("graveyard")
        seen.add(BEAR in t.names())
        assert (BEAR in t.names()) == (GIANT in t.names())
    assert seen == {True, False}


@pytest.mark.parametrize("kicked", [False, True])
def test_the_eagles(kicked: bool) -> None:
    e = "The Eagles Are Coming!"
    t = Chooser([BEAR, GIANT], [e])
    t.cast(e, BEAR, *([GIANT] if kicked else []), kicked=kicked)
    n = 2 if kicked else 1
    assert len(t.names("hand")) == n
    t.to("Upkeep")
    assert len([c for c in t.cards() if c.token]) == n


@pytest.mark.parametrize("which", [0, 1])
def test_how_it_ends(which: int) -> None:
    t = Chooser([], ["This Is How It Ends"], [ANGEL, BEAR])
    t.cast("This Is How It Ends", ANGEL, Mode(which))
    assert ANGEL not in t.names(player=1)
    assert t.life()[1] == (20 if which else 15) and (BEAR in t.names(player=1)) == (which == 0)


# ---- Attacks and damage ----


def test_an_incinerator() -> None:
    i = "Incinerator of the Guilty"
    t = Chooser([i], theirs=[BEAR, GIANT], graveyard=[ANGEL, "Shock"])
    t.attack(i, picks=[2, ANGEL])
    assert t.names(player=1) == [GIANT]


def test_a_cuisine() -> None:
    w = "Fierce Witchstalker"
    t = Chooser(["Campsite Cuisine", BEAR, ELF], [w, w])
    t.cast(w)
    t.cast(w)
    t.attack(BEAR, ELF, picks=[2, "Food Token", "Food Token", BEAR, ELF])
    assert t.life() == (20, 20 - 5 - 4) and "Food Token" not in t.names()


def test_a_cuisine_without_food() -> None:
    t = Chooser(["Campsite Cuisine", BEAR])
    t.attack(BEAR)
    assert t.life() == (20, 18)


def test_thorin() -> None:
    n = "Thorin, Mountain-king"
    t = Chooser([BEAR, "Bonesplitter", "Leonin Scimitar"], [n], [GIANT])
    t.cast(n, "Bonesplitter", "Leonin Scimitar", BEAR, GIANT)
    assert t.size(BEAR) == (5, 3) and not t.names(player=1)


def test_thorin_without_equipment() -> None:
    n = "Thorin, Mountain-king"
    t = Chooser([BEAR], [n], [ELF])
    t.cast(n, BEAR)
    assert t.names(player=1) == [ELF]


def test_ratonhnhaketon() -> None:
    r = "Ratonhnhaké꞉ton"
    t = Chooser([r], graveyard=["Bonesplitter"])
    assert "Hexproof" in t.keywords(r)
    t.attack(r, picks=["Bonesplitter"])
    assert "Hexproof" not in t.keywords(r)
    (token,) = [c for c in t.cards() if c.token]
    assert t.the("Bonesplitter").attached == token.id


def test_ria_ivor() -> None:
    r = "Ria Ivor, Bane of Bladehold"
    t = Chooser([r, GIANT])
    t.attack(GIANT, picks=[GIANT])
    assert t.life() == (20, 20) and len([c for c in t.cards() if c.token]) == 3


def test_nettling() -> None:
    n = "Nettling Nuisance"
    t = Chooser([n])
    t.attack(n)
    (pirate,) = [c for c in t.cards(player=1) if c.token]
    assert pirate.power == 4 and pirate.subtypes == ("Pirate",)


def test_a_wire() -> None:
    w = "Tangle Wire"
    t = Chooser([], [w])
    t.cast(w)
    before = len([c for c in t.cards(player=1) if c.tapped])
    t.to("Draw")
    after = len([c for c in t.cards(player=1) if c.tapped])
    assert after - before == 4


def test_a_will_to_block() -> None:
    y = "You Look Upon the Tarrasque"
    t = Chooser([BEAR], [y], [GIANT])
    t.cast(y, Mode(1), BEAR)
    assert t.size(BEAR) == (7, 7) and "Indestructible" in t.keywords(BEAR)


# ---- Others ----


def test_jenson() -> None:
    j = "Jenson Carthalion, Druid Exile"
    t = Chooser([j], ["Fusion Elemental", "Watchwolf"])
    t.cast("Watchwolf")
    assert not [c for c in t.cards() if c.token]
    t.cast("Fusion Elemental")
    (angel,) = [c for c in t.cards() if c.token]
    assert angel.power == 4


def test_tasigur() -> None:
    k = "Tasigur, the Golden Fang"
    t = Chooser([k], graveyard=[BEAR], library={"Shock": 40})
    t.activate(k, BEAR)
    assert t.names("hand") == [BEAR] and t.names("graveyard") == ["Shock"] * 2


@pytest.mark.parametrize(("whom", "lifelink"), [(KNIGHT, True), (BEAR, False)])
def test_a_wedding_invitation(whom: str, lifelink: bool) -> None:
    w = "Wedding Invitation"
    t = Chooser([w, whom])
    t.activate(w, whom)
    assert ("Lifelink" in t.keywords(whom)) == lifelink


def test_a_phoenix() -> None:
    p = "Jaya's Phoenix"
    t = Chooser([p, "Chandra, Pyromaster"])
    t.attack(p)
    before = t.life()[1]
    t.activate("Chandra, Pyromaster", THEM, THEM, nth=0)
    assert t.life()[1] == before - 2


@pytest.mark.parametrize("yes", [True, False])
def test_an_ebony_fly(yes: bool) -> None:
    e = "Ebony Fly"
    t = Chooser([e], seed=3)
    t.activate(e, yes=yes)
    assert ("Creature" in t.the(e).types) == yes
    if yes:
        assert t.the(e).power == t.the(e).toughness and "Flying" in t.keywords(e)


def test_an_onslaught() -> None:
    v = "Valgavoth's Onslaught"
    t = Chooser([], [v], library={GIANT: 40})
    t.cast(v, 2)
    down = [c for c in t.cards() if c.face_down]
    assert [(c.power, c.toughness) for c in down] == [(4, 4)] * 2
    assert t.names("graveyard") == [GIANT, GIANT, v]


def test_an_exarch() -> None:
    p = "Progenitor Exarch"
    t = Chooser([], [p])
    t.cast(p, 2)
    tokens = [c for c in t.cards() if c.token]
    assert [c.counters for c in tokens] == [{"+1/+1": 3}] * 2


def test_an_opportunistic_dragon() -> None:
    o = "Opportunistic Dragon"
    t = Chooser([], [o, "Murder"], ["Sol Ring"])
    t.cast(o, "Sol Ring")
    assert "Sol Ring" in t.names() and not t.options(T.Activate, "Sol Ring")
    t.cast("Murder", o)
    assert "Sol Ring" in t.names(player=1)


def test_tellah() -> None:
    k = "Tellah, Great Sage"
    t = Chooser([k], ["Divination", "Tidings"])
    t.cast("Divination")
    assert k in t.names() and t.drawn() == 2
    t.cast("Tidings")
    assert t.drawn() == 8


def test_a_gateway() -> None:
    c = "Cryptic Gateway"
    t = Chooser([c, ELF, "Elvish Visionary"], ["Elvish Mystic", BEAR])
    t.activate(c, ELF, "Elvish Mystic")
    assert "Elvish Mystic" in t.names()


def test_a_gateway_and_two_kinds() -> None:
    c = "Cryptic Gateway"
    t = Chooser([c, ELF, BEAR], ["Elvish Mystic", "Grizzly Bears"])
    t.activate(c, ELF)
    assert t.names("hand") == ["Elvish Mystic", "Grizzly Bears"]


def test_a_sanctuary() -> None:
    t = Chooser(["Solitary Sanctuary", BEAR], ["Pressure Point", "Pressure Point"], [GIANT])
    t.cast("Pressure Point", GIANT)
    assert counters(t, BEAR) == {"+1/+1": 1}
    t.cast("Pressure Point", GIANT)
    assert counters(t, BEAR) == {"+1/+1": 1}


def test_an_aberration() -> None:
    a = "Angelic Aberration"
    t = Chooser([ELF, BEAR, "Ornithopter"], [a])
    t.cast(a, ELF, "Ornithopter")
    assert sorted(t.names("graveyard")) == sorted([ELF, "Ornithopter"])
    assert len([c for c in t.cards() if c.token and c.power == 4]) == 2


def test_a_pony() -> None:
    b = "Bill the Pony"
    t = Chooser([], [b])
    t.cast(b)
    foods = [c.name for c in t.cards() if c.token]
    assert foods
    power, toughness = t.size(b)
    assert toughness > power


def test_a_turbine() -> None:
    w = "Thran Turbine"
    t = Chooser([w], ["Shock"])
    my_next(t, "Upkeep")
    d = t.game.decision
    assert w in t.names() and d and t.game.observe(0).players[0].mana


@pytest.mark.parametrize("yes", [True, False])
def test_a_concierge(yes: bool) -> None:
    s = "Sinister Concierge"
    t = Chooser([s], ["Murder"], [ANGEL])
    t.cast("Murder", s, ANGEL, yes=yes)
    assert t.names("exile") == ([s] if yes else [])
    assert t.names("exile", 1) == ([ANGEL] if yes else [])
    if yes:
        (angel,) = t.cards("exile", 1)
        assert angel.counters == {"time": 3}
        t.to("End")
        t.to("PrecombatMain")
        (angel,) = t.cards("exile", 1)
        assert angel.counters == {"time": 2}


def test_a_wedding_of_songs() -> None:
    w = "The Wedding of River Song"
    t = Chooser([], [w, GIANT], their_hand=[ANGEL])
    t.cast(w, GIANT, ANGEL)
    (mine,), (theirs,) = t.cards("exile"), t.cards("exile", 1)
    assert (mine.counters, theirs.counters) == ({"time": 4}, {"time": 5})
    assert (t.drawn(), t.drawn(1)) == (2, 2)


def test_a_coordinator() -> None:
    c = "Cloudspire Coordinator"
    t = Chooser([c], ["Smuggler's Copter"])
    t.activate(c)
    assert not [x for x in t.cards() if x.token]
    t = Chooser([c], ["Smuggler's Copter"])
    t.cast("Smuggler's Copter")
    t.activate(c)
    assert len([x for x in t.cards() if x.token]) == 1


def test_a_bauble() -> None:
    b = "Lodestone Bauble"
    t = against({"Plains": 20}, [b], [], their_graveyard=["Island", "Island", "Wasteland"])
    before = len(t.cards("hand", 1))
    t.activate(b, "Island", "Island")
    assert t.names("graveyard", 1) == ["Wasteland"]
    t.to("Upkeep")
    t.to("PrecombatMain")
    assert len(t.cards("hand", 1)) == before + 2  # With that of the draw step.


def test_an_extraction() -> None:
    s = "Surgical Extraction"
    t = against({BEAR: 5, "Plains": 5}, [], [s], their_graveyard=[BEAR])
    t.game.submit(T.Choose(t.options(T.Cast, s)[0]))
    while t.game.decision and (t.game.decision.reason != "Priority" or t.game.observe(0).stack):
        k = t.game.decision.kind
        if isinstance(k, T.SelectObjects):
            t.game.submit(T.Select(tuple(k.candidates)))
        else:
            t.game.submit(T.Choose(0)) if t.game.decision.reason == "Priority" else t.answer(
                [], True, False
            )
    assert t.names("exile", 1) == [BEAR] * 6


@pytest.mark.parametrize("mv", [2, 5])
def test_an_anchor(mv: int) -> None:
    a = "Anchor to Reality"
    victim = "Ornithopter" if mv == 2 else ANGEL
    t = Chooser([victim], [a], library={"Bonesplitter": 40})
    t.cast(a, "Bonesplitter")
    assert "Bonesplitter" in t.names() and victim in t.names("graveyard")


def test_a_haven() -> None:
    f = "Faceless Haven"
    t = Chooser([f, *["Snow-Covered Swamp"] * 3])
    t.activate(f)
    assert t.size(f) == (4, 3) and "Goblin" in t.the(f).subtypes
    assert set(t.the(f).types) == {"Land", "Creature"}


def test_dargo() -> None:
    d = "Dargo, the Shipwrecker"
    t = Chooser([BEAR, ELF], [d])
    t.cast(d, BEAR, ELF)
    assert t.names() == [d]
    assert len([c for c in t.cards() if c.tapped]) == 7 - 4


def test_dargo_later() -> None:
    d = "Dargo, the Shipwrecker"
    t = Chooser([BEAR, "Bloodthrone Vampire"], [d])
    t.activate("Bloodthrone Vampire", BEAR)
    t.cast(d)
    assert len([c for c in t.cards() if c.tapped]) == 7 - 2


@pytest.mark.parametrize("kicked", [False, True])
def test_wilds(kicked: bool) -> None:
    h = "Hunting Wilds"
    t = Chooser([], [h], library={"Forest": 40})
    t.cast(h, "Forest", "Forest", kicked=kicked)
    grown = [c for c in t.cards() if "Creature" in c.types]
    assert len(grown) == (2 if kicked else 0)
    assert all(not c.tapped and c.power == 3 and "Land" in c.types for c in grown)


def test_a_soulfire_master() -> None:
    s = "Soulfire Grand Master"
    t = Chooser([s], ["Shock", "Shock"])
    t.activate(s)
    t.cast("Shock", THEM)
    assert t.names("hand") == ["Shock", "Shock"] and t.life() == (22, 18)
    t.cast("Shock", THEM)
    assert t.names("hand") == ["Shock"]


def test_quintorius() -> None:
    q = "Quintorius, Loremaster"
    t = Chooser([q], graveyard=["Divination", "Shock"])
    t.to("End", "Shock")
    assert t.names("exile") == ["Shock"] and "Spirit Token" in t.names()
    t.activate(q)
    play_it(t, "Shock", THEM)
    assert t.life() == (20, 18) and not t.names("exile")
    assert t.names("graveyard") == ["Divination"]


def test_rosheen() -> None:
    r = "Rosheen, Roaring Prophet"
    t = Chooser([r], ["Blaze", "Shock"])
    t.cast("Blaze", 3, THEM)
    assert t.life() == (20, 17)


def test_gideon_without_an_oath() -> None:
    t = Chooser(["Gideon the Oathless"], ["Beast Within"], [ANGEL])
    t.cast("Beast Within", ANGEL)
    assert t.life() == (20, 19)


def test_a_commander_unbound() -> None:
    from mtg_cards import Parser
    from mtg_cards.parse import all_subtypes
    from mtg_playtest.oracle import Texts

    texts = Texts()
    said = str(Parser(all_subtypes(texts.cards.values())).card(texts.cards["Myth Unbound"]))
    assert "times: TimesLed(Triggering))" in said
    assert "Moves(what: [Commander, OwnedBy(You)], to: Command)" in said


@pytest.mark.parametrize(
    "text",
    [
        "{T}: The player whose turn it is may end the game.",
        "{T}: Choose target permanent or suspended card. If that permanent or card has a time counter on it, you may "
        "remove a time counter from it or put another time counter on it.",
        "When this creature dies, return it to the battlefield. It's an Aura enchantment with enchant creature you control "
        'and "{G}{W}: Enchanted creature gains indestructible until end of turn," and it loses all other abilities.',
    ],
)
def test_what_stays_refused(text: str) -> None:
    refused(text)


def test_abilities_alone() -> None:
    """Not spells, and mana abilities as well. [CR 113.7, 602.1, 605.1a]"""
    assert "of: Opponents, abilities: true" in meaning(
        "This creature can't be the target of abilities your opponents control."
    )
    found = meaning(
        "Whenever you activate an ability of a creature, draw a card. This ability triggers only once each turn."
    )
    assert "mana: true" in found
