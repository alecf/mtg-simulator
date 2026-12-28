"""Spells and a few permanents that are seldom played, in play: cards with the same name, what every
player chooses, stickers. What is expected was written from the texts and the rules."""

import pytest
from test_library import BASICS
from test_rules_choices import Chooser, Mode
from test_rules_lines_exchanges_and_copies import may_play, play_it
from test_rules_single_mass_effects import against, hand
from test_rules_single_returned_and_counters import counters

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
SHOCK, BOLT = "Shock", "Lightning Bolt"
ME, THEM = T.Player(0), T.Player(1)


def lands(t: Chooser, player: int = 0) -> int:
    return sum(c.name in BASICS for c in t.cards(player=player))


# ---- Everybody chooses ----


@pytest.mark.parametrize("way", [0, 1])
def test_an_order(way: int) -> None:
    o = "Order of Succession"
    t = Chooser([BEAR], [o], [GIANT, ANGEL])
    t.cast(o, Mode(way), ANGEL)
    assert t.names() == [ANGEL] and t.names(player=1) == sorted([BEAR, GIANT])


def test_an_order_and_nothing_to_choose() -> None:
    o = "Order of Succession"
    t = Chooser([BEAR], [o])
    t.cast(o, Mode(0))
    assert t.names() == [] and t.names(player=1) == [BEAR]


def test_a_fortunate_few() -> None:
    f = "Fortunate Few"
    t = Chooser([BEAR, ELF], [f], [GIANT, ANGEL])
    t.cast(f, ANGEL, BEAR)
    assert t.names() == [BEAR] and t.names(player=1) == [ANGEL] and lands(t) == 25


def test_a_rebuttal() -> None:
    g = "Grenzo's Rebuttal"
    t = Chooser([BEAR, "Ornithopter"], [g], [GIANT, ANGEL])
    t.cast(g, ANGEL)
    # They choose an artifact creature, a creature, and a land; the Ogre may be the creature.
    assert t.names(player=1) == [GIANT] and (lands(t), lands(t, 1)) == (24, 24)
    assert len(t.names()) in (1, 2)


def test_a_judgment() -> None:
    c = "Celestial Judgment"
    t = Chooser([BEAR, ELF], [c], [BEAR, GIANT, ANGEL])
    mine = t.cards()
    [own] = [x.id for x in mine if x.name == BEAR]
    t.cast(c, own)
    assert t.names() == sorted([BEAR, ELF]) and t.names(player=1) == sorted([GIANT, ANGEL])


def test_natural_balance() -> None:
    n = "Natural Balance"
    t = Chooser([], [n], [])
    t.cast(n)
    assert (lands(t), lands(t, 1)) == (5, 5)


def test_a_tariff() -> None:
    k = "Tariff"
    t = Chooser([BEAR, ANGEL], [k], [GIANT, ELF])
    t.cast(k, yes=False)
    assert t.names() == [BEAR] and t.names(player=1) == [ELF]
    t = Chooser([BEAR, ANGEL], [k], [GIANT, ELF])
    t.cast(k)
    assert len(t.names()) == 2 and len(t.names(player=1)) == 2


def test_a_juxtaposition() -> None:
    j = "Juxtapose"
    t = Chooser([BEAR, ELF, "Mox Pearl"], [j], [ANGEL, GIANT])
    t.cast(j, THEM)
    # They have no artifact, so that mine stays.
    assert t.names() == sorted([ANGEL, ELF, "Mox Pearl"])
    assert t.names(player=1) == sorted([BEAR, GIANT])


def test_vapors() -> None:
    n = "Noxious Vapors"
    t = Chooser([], [n, SHOCK, BOLT, ELF], their_hand=[ANGEL, GIANT, SHOCK, "Forest"])
    t.cast(n, BOLT, GIANT)
    assert t.names("hand") == sorted([BOLT, ELF])
    assert sorted(c.name for c in t.cards("hand", 1)) == sorted([ANGEL, GIANT, "Forest"])


# ---- The same name ----


def test_a_declaration() -> None:
    d = "Declaration in Stone"
    t = Chooser([], [d], [BEAR, BEAR, GIANT])
    t.cast(d, BEAR)
    assert t.names("exile", 1) == [BEAR, BEAR]
    assert t.names(player=1) == sorted(["Clue", "Clue", GIANT]) or len(t.names(player=1)) == 3


def test_an_end() -> None:
    k = "Legion's End"
    t = Chooser([], [k], [BEAR, BEAR, GIANT], their_hand=[BEAR, SHOCK])
    t.cast(k, BEAR)
    assert t.names("exile", 1) == [BEAR] * 3 and t.names("hand", 1) == [SHOCK]


def test_a_chant() -> None:
    d = "Doubling Chant"
    t = Chooser([BEAR, BEAR, GIANT], [d], library={BEAR: 1, GIANT: 3, "Forest": 9})
    t.cast(d, BEAR, BEAR, GIANT, GIANT)
    assert t.names() == sorted([BEAR] * 3 + [GIANT] * 2)


def test_an_ultimatum() -> None:
    c = "Clarion Ultimatum"
    t = Chooser([BEAR, GIANT, ELF], [c], library={BEAR: 2, "Forest": 9})
    ours = [x.id for x in t.cards() if x.name in ("Forest", "Island")][:2]
    t.cast(c, BEAR, GIANT, ELF, *ours, BEAR, BEAR)
    assert t.names().count(BEAR) == 2
    assert sum(x.tapped for x in t.cards() if x.name == BEAR) == 1


def test_a_dichotomy() -> None:
    d = "Dichotomancy"
    t = against({BEAR: 3, GIANT: 3, "Forest": 5}, ["Icy Manipulator"], [d], theirs=[BEAR, GIANT])
    t.activate("Icy Manipulator", BEAR)
    t.cast(d)
    assert t.names() == sorted([BEAR, "Icy Manipulator"])


def test_an_extirpation() -> None:
    e = "Extirpate"
    t = against({SHOCK: 4, "Forest": 5}, [], [e], their_graveyard=[SHOCK, SHOCK, BOLT])
    t.cast(e, SHOCK)
    assert t.names("exile", 1) == [SHOCK] * 6 and t.names("graveyard", 1) == [BOLT]


def test_a_mitotic_manipulation() -> None:
    m = "Mitotic Manipulation"
    t = Chooser([], [m], [BEAR], library={BEAR: 1, SHOCK: 6})
    t.cast(m, BEAR)
    assert t.names() == [BEAR]
    t = Chooser([], [m], [GIANT], library={BEAR: 1, SHOCK: 6})
    t.cast(m)
    assert t.names() == []


# ---- What is done to creatures ----


def test_a_trial() -> None:
    k = "Trial of Agony"
    t = Chooser([], [k], [GIANT, ANGEL])
    t.cast(k, GIANT, ANGEL, GIANT)
    assert t.names(player=1) == [ANGEL]


def test_a_zealot() -> None:
    s = "Sigardian Zealot"
    t = Chooser([s, BEAR, ELF])
    t.to("BeginCombat", s, BEAR, ELF)
    assert (t.size(s), t.size(BEAR), t.size(ELF)) == ((6, 6), (5, 5), (4, 4))
    assert t.keywords(BEAR) == {"Vigilance"}


def test_a_butler() -> None:
    g = "Galion, Elvenking's Butler"
    t = Chooser([g, ELF])
    t.attack(g, picks=[ELF])
    assert t.size(ELF) == (4, 4)


def test_a_standard() -> None:
    s = "Standardize"
    t = Chooser([BEAR], [s], [GIANT])
    t.cast(s, "Goblin")
    assert {t.the(BEAR).subtypes, t.the(GIANT).subtypes} == {("Goblin",)}


def test_a_charm() -> None:
    v = "Vision Charm"
    t = Chooser([], [v])
    t.cast(v, Mode(1), "Forest", "Island")
    assert {c.subtypes for c in t.cards() if c.name == "Forest"} == {("Island",)}


def test_absorbing() -> None:
    a = "Absorbing Man"
    t = Chooser([a, "Glorious Anthem"])
    for s in ("End", "Upkeep", "End"):
        t.to(s)
    t.to("PrecombatMain", "Glorious Anthem")
    man = t.the(a)
    assert man.types == frozenset({"Enchantment", "Creature"}) and "Human" in man.subtypes
    assert t.size(a) == (6, 6)  # 4/4, and both anthems.


def test_a_judgment_of_nissa() -> None:
    n = "Nissa's Judgment"
    t = Chooser([BEAR, ELF, GIANT], [n], [ANGEL])
    t.cast(n, BEAR, ELF, ANGEL)
    # Three and two.
    assert t.names(player=1) == [] and counters(t, BEAR) == {"+1/+1": 1}
    t = Chooser([ELF, "Ornithopter", GIANT], [n], [ANGEL])
    t.cast(n, ELF, "Ornithopter", ANGEL)
    assert t.the(ANGEL).damage == 3  # The giant has no counter.


@pytest.mark.parametrize(("kicked", "target", "life"), [(False, BEAR, 22), (True, ANGEL, 25)])
def test_an_expulsion(kicked: bool, target: str, life: int) -> None:
    e = "Expel the Unworthy"
    t = Chooser([], [e], [BEAR, ANGEL])
    t.cast(e, target, kicked=kicked)
    assert t.names("exile", 1) == [target] and t.life() == (20, life)


def test_a_mythos() -> None:
    m = "Mythos of Vadrok"
    t = Chooser([], [m], [GIANT])
    t.cast(m, GIANT)
    assert t.names("graveyard", 1) == [GIANT]


def test_a_gaze() -> None:
    g = "Gaze of Pain"
    t = Chooser([GIANT, BEAR], [g], [GIANT])
    [theirs] = [c.id for c in t.cards(player=1) if c.name == GIANT]
    t.cast(g)
    [mine] = [c.id for c in t.cards() if c.name == GIANT]
    done = False
    while t.game.observe(0).step != "PostcombatMain":
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({mine: THEM}))
            done = True
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([theirs], True, False)
    assert done and t.life() == (20, 20) and t.names("graveyard", 1) == [GIANT]


def test_a_duel() -> None:
    r = "Rivals' Duel"
    t = Chooser([ANGEL], [r], [BEAR])
    t.cast(r, ANGEL, BEAR)
    assert t.names(player=1) == [] and t.the(ANGEL).damage == 2


def test_sewers() -> None:
    s = "Sewers of Estark"
    t = Chooser([BEAR], [s])
    t.cast(s, BEAR)
    t.attack(BEAR)
    assert t.life() == (20, 18)


def test_a_uniform() -> None:
    s = "Stolen Uniform"
    t = Chooser([BEAR], [s], ["Bonesplitter"])
    t.cast(s)
    assert t.size(BEAR) == (4, 2) and "Bonesplitter" in t.names()
    t.to("Upkeep")
    assert t.size(BEAR) == (2, 2) and t.names(player=1) == ["Bonesplitter"]


def test_a_mutation() -> None:
    e = "Erratic Mutation"
    t = Chooser([], [e], [ANGEL], library={GIANT: 5, "Forest": 5})
    t.cast(e, ANGEL)
    assert t.names(player=1) == []  # +4/-4.


def test_a_blinding_beam() -> None:
    b = "Blinding Beam"
    t = Chooser(["Icy Manipulator"], [b], [BEAR])
    t.activate("Icy Manipulator", BEAR)
    t.cast(b, Mode(1), THEM)
    t.to("Upkeep")
    assert t.the(BEAR).tapped
    for s in ("End", "Upkeep", "End", "Upkeep"):
        t.to(s)
    assert not t.the(BEAR).tapped


# ---- Damage ----


@pytest.mark.parametrize("mode", [0, 2, 5])
def test_a_liquid_fire(mode: int) -> None:
    k = "Liquid Fire"
    t = Chooser([], [k], ["Colossal Dreadmaw"])
    t.cast(k, Mode(mode))
    assert t.the("Colossal Dreadmaw").damage == mode and t.life() == (20, 15 + mode)


def test_a_feud() -> None:
    b = "Bitter Feud"
    t = Chooser([], [b, SHOCK, SHOCK, SHOCK], [GIANT])
    t.cast(b)
    t.cast(SHOCK, THEM)
    assert t.life() == (20, 16)
    t.cast(SHOCK, GIANT)
    assert t.names("graveyard", 1) == [GIANT]
    t.cast(SHOCK, ME)
    assert t.life() == (18, 16)  # Not from one to the other.


def test_kaboom() -> None:
    k = "Kaboom!"
    t = Chooser([], [k], library={"Forest": 10, GIANT: 10})
    t.cast(k, THEM)
    assert t.life() == (20, 16)


@pytest.mark.parametrize(("yes", "life"), [(True, 20), (False, 17)])
def test_a_gambit(yes: bool, life: int) -> None:
    f = "Flaming Gambit"
    t = Chooser([], [f], [GIANT])
    t.cast(f, 3, THEM, *([GIANT] if yes else []))
    assert t.life() == (20, life) and (GIANT in t.names(player=1)) != yes


@pytest.mark.parametrize(("dead", "back"), [(0, 1), (2, 3)])
def test_a_burst(dead: int, back: int) -> None:
    a = "Aether Burst"
    t = Chooser([], [a], [BEAR, GIANT, ELF], graveyard=[a] * dead)
    t.cast(a, *[BEAR, GIANT, ELF][:back])
    assert len(t.names(player=1)) == 3 - back


def test_slabs() -> None:
    s = "Stomping Slabs"
    t = Chooser([], [s], library={s: 1, "Forest": 6})
    t.cast(s, THEM)
    assert t.life() == (20, 13)
    t = Chooser([], [s])
    t.cast(s, THEM)
    assert t.life() == (20, 20)


def test_a_punishment() -> None:
    h = "Heretic's Punishment"
    t = Chooser([h], library={GIANT: 1, "Forest": 2})
    t.activate(h, THEM)
    assert t.life() == (20, 16) and len(t.cards("graveyard")) == 3


def test_a_void() -> None:
    v = "Void"
    t = Chooser([ELF], [v], [BEAR, GIANT], their_hand=[BEAR, SHOCK, "Forest"])
    t.cast(v, THEM, 2)
    assert t.names(player=1) == [GIANT] and t.names() == [ELF] and hand(t) == 2


# ---- Libraries, hands, and graveyards ----


def test_an_ambush() -> None:
    a = "Auditore Ambush"
    e = "Ezio, Blade of Vengeance"
    t = Chooser([], [a], [BEAR], library={e: 1, "Forest": 5})
    t.cast(a, Mode(0), Mode(1), BEAR, ME, Mode(0), e)
    assert t.names("hand") == [e] and t.names("hand", 1) == [BEAR]


def test_a_feral_encounter() -> None:
    f = "Feral Encounter"
    t = Chooser([GIANT], [f], [ANGEL], library={BEAR: 5})
    t.cast(f, BEAR)
    assert may_play(t, T.Cast, BEAR)
    play_it(t, BEAR)
    t.to("BeginCombat", GIANT, ANGEL)
    assert t.the(ANGEL).damage == 3


@pytest.mark.parametrize(("name", "cast"), [(SHOCK, True), (SHOCK, False), (GIANT, False)])
def test_a_discovery(name: str, cast: bool) -> None:
    d = "Discover the Impossible"
    t = Chooser([], [d], library={name: 5})
    t.game.submit(T.Choose(t.options(T.Cast, d)[0]))
    asked = False
    left: list[object] = [THEM]
    while (q := t.game.decision) and (q.reason != "Priority" or t.game.observe(0).stack):
        if q.reason == "Priority":
            t.game.submit(T.Choose(0))
        elif q.reason == "CastNow" and isinstance(q.kind, T.SelectObjects):
            asked = True
            t.game.submit(T.Select(q.kind.candidates if cast else ()))
        else:
            t.answer(left, True, False)
    assert asked == (name == SHOCK)
    assert t.life() == (20, 18 if cast else 20) and hand(t, 0) == (0 if cast else 1)


def test_a_sift() -> None:
    s, p, r = "Sift Through Sands", "Peer Through Depths", "Reach Through Mists"
    library = {"The Unspeakable": 30}
    t = Chooser([], [s, p, r], library=library)
    t.cast(p)
    t.cast(r)
    t.cast(s, "The Unspeakable", "The Unspeakable")
    assert t.names() == ["The Unspeakable"]
    t = Chooser([], [s, p], library=library)
    t.cast(p)
    t.cast(s)
    assert t.names() == []


def test_lore() -> None:
    s = "Shrouded Lore"
    t = Chooser([], [s], graveyard=[BEAR, GIANT, ELF])
    t.cast(s, BEAR, yes=False)
    assert t.names("hand") == [BEAR]


def test_all_the_lore() -> None:
    s = "Forgotten Lore"
    t = Chooser([], [s], graveyard=[BEAR, GIANT, ELF])
    t.cast(s, BEAR, ELF, GIANT)
    # The engine pays as long as it can; the last one chosen comes back.
    assert t.names("hand") == [GIANT]


def test_a_robot() -> None:
    b = "Brilliance Unleashed"
    t = Chooser([], [b], graveyard=["Icy Manipulator"])
    t.cast(b, Mode(1))
    assert t.size("Icy Manipulator") == (3, 3) and "Robot" in t.the("Icy Manipulator").subtypes
    t = Chooser([], [b], graveyard=["Ornithopter"])
    t.cast(b, Mode(1))
    assert t.size("Ornithopter") == (0, 2)


@pytest.mark.parametrize(("name", "spirit"), [(ELF, True), (GIANT, False)])
def test_a_search(name: str, spirit: bool) -> None:
    s = "Soul Search"
    t = Chooser([], [s], their_hand=[name])
    t.cast(s)
    assert t.names("exile", 1) == [name] and (len(t.names()) == 1) == spirit


def test_an_adaptation() -> None:
    s = "Selective Adaptation"
    t = Chooser([], [s], library={ANGEL: 1, "Raging Goblin": 1, BEAR: 5})
    t.cast(s, ANGEL, "Raging Goblin", ANGEL, ANGEL)
    assert t.names() == [ANGEL] and t.names("hand") == ["Raging Goblin"]
    assert t.names("graveyard") == sorted([BEAR] * 5 + [s])


def test_a_dubious_challenge() -> None:
    d = "Dubious Challenge"
    t = Chooser([], [d], library={ANGEL: 1, GIANT: 1, "Forest": 8})
    t.cast(d, ANGEL, GIANT, ANGEL)
    assert t.names() == [GIANT] and t.names(player=1) == [ANGEL]


# ---- Permanents ----


def test_sol_kanar() -> None:
    s = "Sol'Kanar the Tainted"
    t = Chooser([s], [])
    t.to("End", Mode(3))
    assert t.names() == [] and t.names(player=1) == [s]


def test_an_infiltrator() -> None:
    j = "Jeskai Infiltrator"
    t = Chooser([j], [])
    t.attack(j)
    down = [c for c in t.cards() if c.face_down]
    assert len(down) == 2 and all((c.power, c.toughness) == (2, 2) for c in down)


def test_a_culprit() -> None:
    e = "Expose the Culprit"
    d = "Dog Walker"
    t = Chooser([d, BEAR], [e])
    t.cast(e, Mode(1), d)
    down = [c for c in t.cards() if c.face_down]
    assert len(down) == 1 and BEAR in t.names()


def test_gristle() -> None:
    a = "Amber Gristle O'Maul"
    t = Chooser([a], [SHOCK, BOLT])
    t.attack(a)
    assert hand(t, 0) == 1 and len(t.cards("graveyard")) == 2


def test_parnesse() -> None:
    p = "Parnesse, the Subtle Brush"
    t = Chooser([p], ["Reverberate", SHOCK])
    t.game.submit(T.Choose(t.options(T.Cast, SHOCK)[0]))
    left: list[object] = [THEM]
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer(left, True, False)
    t.cast("Reverberate", THEM, THEM, THEM, yes=True)
    # Mine, my copy, and theirs, which they may have aimed at anybody.
    assert sum(t.life()) == 34


# ---- Stickers ----


def test_a_dinosaur() -> None:
    o = "_____-o-saurus"
    t = Chooser([], [o])
    t.cast(o)
    # No sticker sheets were chosen before the game, so that there is no sticker.
    [c] = [c for c in t.cards() if "Dinosaur" in c.subtypes]
    assert not dict(c.counters)
