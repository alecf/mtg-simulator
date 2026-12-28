"""Single cards with secret numbers, dice, copies, and counters, played. What is expected was written
from the texts, the rulings, and the rules."""

import pytest
from test_rules_choices import Chooser, Mode
from test_rules_single_mass_effects import hand
from test_rules_single_returned_and_counters import counters, my_next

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


def from_exile(t: Chooser, name: str, *picks: object) -> None:
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    ids = {c.id for p in (0, 1) for c in t.cards("exile", p) if c.name == name}
    (i, *_) = [i for i, o in enumerate(d.kind.options) if getattr(o, "card", None) in ids]
    t.game.submit(T.Choose(i))
    t.settle(*picks)


# ---- Mana, and what is copied ----


@pytest.mark.parametrize("pays", [True, False])
def test_rings(pays: bool) -> None:
    t = Chooser(["Rings of Brighthearth", "Prodigal Sorcerer"])
    t.activate("Prodigal Sorcerer", *([THEM, THEM] if pays else [THEM]), yes=pays)
    assert t.life() == (20, 18 if pays else 19)


def test_rings_and_mana() -> None:
    t = Chooser(["Rings of Brighthearth", ELF])
    t.activate(ELF)
    assert not t.game.observe(0).stack


@pytest.mark.parametrize(("color", "cast"), [("Green", True), ("Red", False)])
@pytest.mark.parametrize("card", ["Caged Sun", "Gauntlet of Power"])
def test_more_mana(card: str, color: str, cast: bool) -> None:
    t = Chooser([ELF], [card])
    t.cast(card, color)
    assert t.size(ELF) == ((2, 2) if cast else (1, 1))
    forest = next(c for c in t.cards() if c.name == "Forest" and not c.tapped)
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    (tap,) = [i for i, o in enumerate(d.kind.options) if getattr(o, "source", None) == forest.id]
    t.game.submit(T.Choose(tap))
    assert t.game.observe(0).players[0].mana == ("Green",) * (2 if cast else 1)


# ---- Secrets ----


@pytest.mark.parametrize(
    ("mine", "theirs", "life", "cards"),
    [(3, 5, (20, 15), (0, 7)), (5, 3, (15, 20), (7, 0)), (4, 4, (16, 16), (0, 0))],
)
def test_the_wheel(mine: int, theirs: int, life: tuple[int, int], cards: tuple[int, int]) -> None:
    t = Chooser([], ["Wheel of Misfortune"])
    t.cast("Wheel of Misfortune", mine, theirs)
    assert t.life() == life and (hand(t, 0), hand(t)) == cards


@pytest.mark.parametrize(("chosen", "life"), [(0, 16), (1, 12)])
def test_a_dilemma(chosen: int, life: int) -> None:
    t = Chooser([], ["Prisoner's Dilemma"])
    t.cast("Prisoner's Dilemma", Mode(chosen))
    assert t.life() == (20, life)


@pytest.mark.parametrize(
    ("guess", "yes", "drawn"),
    [(1, True, 1), (0, True, 0), (1, False, 0)],
)
def test_a_liar(guess: int, yes: bool, drawn: int) -> None:
    t = Chooser(["Liar's Pendulum"], [BEAR])
    t.activate("Liar's Pendulum", BEAR, Mode(guess), yes=yes)
    assert t.drawn() == drawn


# ---- Dice ----


def test_a_clown_car() -> None:
    t = Chooser([], ["Clown Car"])
    t.cast("Clown Car", 6)
    robots = t.names().count("Clown Robot Token")
    assert robots + counters(t, "Clown Car").get("+1/+1", 0) == 6
    t = Chooser([], ["Clown Car"])
    t.cast("Clown Car", 0)
    assert t.names() == ["Clown Car"] and not counters(t, "Clown Car")


def test_a_hydra() -> None:
    t = Chooser([], ["Neverwinter Hydra"])
    t.cast("Neverwinter Hydra", 3)
    assert 3 <= t.size("Neverwinter Hydra")[0] <= 18


def test_a_druid() -> None:
    seen = set()
    for seed in range(12):
        t = Chooser([], ["Druid of the Emerald Grove"], seed=seed)
        lands = len(t.cards())
        t.cast("Druid of the Emerald Grove", "Forest", "Forest")
        new = len(t.cards()) - lands - 1
        assert new + hand(t, 0) == 2
        seen.add(new)
    assert seen >= {0, 1}


def test_a_chest() -> None:
    seen = set()
    for seed in range(12):
        t = Chooser(["Treasure Chest"], seed=seed)
        t.activate("Treasure Chest")
        seen.add((t.life()[0], t.drawn(), t.names().count("Treasure Token")))
    assert (20, 0, 5) in seen and (23, 3, 0) in seen


# ---- Spells ----


def test_a_reproach() -> None:
    t = Chooser([], ["Teferi's Reproach", "Lava Axe"], [BEAR])
    t.cast("Teferi's Reproach")
    assert t.names(player=1) == [] and t.names("exile") == ["Teferi's Reproach"]
    t.cast("Lava Axe")  # The only player it can target.
    assert t.life() == (15, 20)
    t.to("End")
    t.to("PrecombatMain")
    assert t.names(player=1) == [BEAR]


def test_a_judgment() -> None:
    t = Chooser([], ["Avacyn's Judgment"], [BEAR, ELF])
    t.cast("Avacyn's Judgment", BEAR)
    assert t.names(player=1) == [ELF]


def test_a_mad_judgment() -> None:
    t = Chooser([], ["Avacyn's Judgment", "Tormenting Voice"], [ANGEL])
    t.cast("Tormenting Voice", "Avacyn's Judgment", 4, ANGEL)
    assert t.names(player=1) == []


def test_a_briefing() -> None:
    t = Chooser([], ["Mission Briefing"], graveyard=["Shock", BEAR])
    t.cast("Mission Briefing")
    assert not t.options(T.Cast, BEAR)
    t.cast("Shock", THEM)
    assert t.life() == (20, 18) and "Shock" in t.names("exile")


def test_a_semester() -> None:
    k = "Jace Beleren"
    t = Chooser([BEAR, k, ELF], ["Semester's End"])
    before = counters(t, k).get("loyalty", 0)
    t.cast("Semester's End", BEAR, k)
    assert t.names() == [ELF]
    my_next(t, "Upkeep")
    assert t.size(BEAR) == (3, 3) and counters(t, k)["loyalty"] == 4 and before in (0, 3)


@pytest.mark.parametrize(("what", "size"), [(BEAR, 1), ("Bonesplitter", 0)])
def test_a_twist(what: str, size: int) -> None:
    t = Chooser([what], ["Teferi's Time Twist"])
    t.cast("Teferi's Time Twist", what)
    assert t.names() == []
    my_next(t, "Upkeep")
    assert t.names() == [what] and counters(t, what).get("+1/+1", 0) == size


@pytest.mark.parametrize(("x", "damage"), [(1, 2), (10, 6)])
def test_a_finale(x: int, damage: int) -> None:
    f = "Finale of Promise"
    t = Chooser([], [f], graveyard=["Shock", "Divination"])
    picks: list[object] = [x, "Shock"]
    t.cast(f, *picks, "Shock", *[THEM] * (damage // 2))
    assert t.life() == (20, 20 - damage) and "Shock" in t.names("exile")


def test_a_display() -> None:
    t = Chooser([], ["Shock", "Display of Power"])
    begun(t, "Shock", THEM)
    t.cast("Display of Power", "Shock", THEM)
    assert t.life() == (20, 16)


@pytest.mark.parametrize(
    ("x", "yes", "where"), [(2, True, "hand"), (5, True, "battlefield"), (5, False, "hand")]
)
def test_a_twilight(x: int, yes: bool, where: str) -> None:
    g = "Green Sun's Twilight"
    t = Chooser([], [g], library={GIANT: 20})
    t.cast(g, x, GIANT, yes=yes)
    assert t.names(where).count(GIANT) == 1


def test_delirium() -> None:
    t = Chooser([], ["Delirium"], [ANGEL])
    assert not t.options(T.Cast, "Delirium")
    t.to("End")
    t.to("PrecombatMain")
    t.game.submit(T.Choose(0))  # They pass.
    t.cast("Delirium", ANGEL)
    assert t.life() == (20, 16) and t.the(ANGEL).tapped


# ---- Counters ----


def test_a_font() -> None:
    f = "Transmutation Font"
    t = Chooser([f, "Bonesplitter"])
    t.activate(f, Mode(1))
    assert "Clue Token" in t.names() and "Food Token" not in t.names()


def test_a_refinery() -> None:
    m = "Moxite Refinery"
    t = Chooser([m, BEAR], ["Battlegrowth", GIANT])
    t.cast("Battlegrowth", BEAR)
    t.cast(GIANT)
    t.activate(m, Mode(1), 1, GIANT)
    assert t.size(BEAR) == (2, 2) and t.size(GIANT) == (4, 4)


def test_a_bogbonder() -> None:
    b = "Slippery Bogbonder"
    t = Chooser([BEAR, ELF], ["Battlegrowth", b])
    t.cast("Battlegrowth", BEAR)
    begun(t, b)
    while t.game.decision and t.game.decision.reason != "PickCounter":
        if t.game.decision.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([ELF], True, False)
    t.game.submit(T.Choose(0))
    t.settle()
    assert counters(t, ELF) == {"hexproof": 1, "+1/+1": 1} and not counters(t, BEAR)


def test_garnet() -> None:
    g = "Garnet, Princess of Alexandria"
    t = Chooser([g], ["History of Benalia"])
    t.cast("History of Benalia")
    t.attack(g, picks=["History of Benalia"])
    assert counters(t, g).get("+1/+1") == 1


def test_sin() -> None:
    s = "Sin, Unending Cataclysm"
    t = Chooser([BEAR, ELF], ["Battlegrowth", s])
    t.cast("Battlegrowth", BEAR)
    t.cast(s, BEAR)
    assert t.size(BEAR) == (2, 2) and counters(t, s) == {"+1/+1": 2}


@pytest.mark.parametrize(("x", "drawn", "size"), [(3, 0, 1), (5, 1, 1), (10, 1, 2)])
def test_an_ooze(x: int, drawn: int, size: int) -> None:
    k = "Kinetic Ooze"
    t = Chooser([BEAR], ["Battlegrowth", k], ["Bonesplitter"])
    t.cast("Battlegrowth", BEAR)
    t.cast(k, x, "Bonesplitter", BEAR)
    assert t.names(player=1) == [] and t.drawn() == drawn
    assert t.size(BEAR) == (2 + size, 2 + size) and counters(t, k) == {"+1/+1": x}


def test_greymond() -> None:
    g = "Greymond, Avacyn's Stalwart"
    t = Chooser(["Elite Vanguard", BEAR], [g])
    t.cast(g, "vigilance", "lifelink")
    assert set(t.keywords("Elite Vanguard")) == {"Vigilance", "Lifelink"} and not t.keywords(BEAR)


# ---- Creatures ----


@pytest.mark.parametrize("pays", [True, False])
def test_a_stormdrake(pays: bool) -> None:
    v = "Volatile Stormdrake"
    t = Chooser([], [v], [BEAR])
    t.cast(v, BEAR, yes=pays)
    assert t.names(player=1) == [v] and t.names() == ([BEAR] if pays else [])


def test_kozilek() -> None:
    k = "Kozilek, the Great Distortion"
    t = Chooser([k], ["Shock", GIANT, "Volcanic Hammer", BEAR])
    begun(t, "Volcanic Hammer", THEM)
    t.activate(k, 2, "Volcanic Hammer")
    assert t.life() == (20, 20) and BEAR in t.names("graveyard") and GIANT in t.names("hand")


def test_karai() -> None:
    k = "Karai, Future of the Foot"
    t = Chooser([k], graveyard=[BEAR])
    t.attack(k, picks=[BEAR])
    assert t.names("hand") == [BEAR] and BEAR not in t.names()


def test_a_scrollwielder() -> None:
    r = "Radiant Scrollwielder"
    t = Chooser([r], graveyard=["Shock", BEAR])
    my_next(t, "PrecombatMain")
    assert t.names("exile") == ["Shock"]
    from_exile(t, "Shock", THEM)
    assert t.life() == (22, 18) and t.names("exile") == ["Shock"]


def test_gale() -> None:
    g = "Gale, Waterdeep Prodigy"
    t = Chooser([g], ["Shock"], graveyard=["Divination", "Lightning Bolt"])
    t.cast("Shock", THEM, "Divination", "Divination")
    assert t.life() == (20, 18) and t.drawn() == 2 and t.names("exile") == ["Divination"]


def test_sanctuary() -> None:
    i = "Island Sanctuary"
    t = Chooser([i], [], [BEAR, ANGEL])
    my_next(t, "PrecombatMain")
    assert t.drawn() == 0
    t.to("End")
    while t.game.decision and t.game.decision.reason != "Attackers":
        t.game.submit(T.Choose(0))
    d = t.game.decision
    assert d and isinstance(d.kind, T.DeclareAttackers)
    assert str(t.the(ANGEL).id) in str(d.kind) and str(t.the(BEAR).id) not in str(d.kind)


def test_alara() -> None:
    i = "Invasion of Alara"
    t = Chooser([], [i], library={BEAR: 20})
    t.cast(i, BEAR)
    assert t.names().count(BEAR) == 1 and t.names("hand") == [BEAR]
    t = Chooser([], [i], library={BEAR: 20})
    t.cast(i, yes=False)
    # The one that is neither cast nor put into the hand is one of "the other cards exiled this way".
    assert BEAR not in t.names() and t.names("hand") == [BEAR] and not t.names("exile")


@pytest.mark.parametrize(("blocker", "energy"), [(ELF, 3), ("Wall of Stone", 0)])
def test_an_electromancer(blocker: str, energy: int) -> None:
    o = "Overclocked Electromancer"
    t = Chooser([o], [], [blocker])
    mine, theirs, power = t.the(o).id, t.the(blocker).id, t.size(o)[0]
    while t.game.observe(0).step != "PostcombatMain":
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({mine: THEM}))
        elif d.reason == "Blockers":
            t.game.submit(T.Block({theirs: (mine,)}))
        else:
            t.game.submit(T.Choose(0))
    got = t.game.observe(0).players[0].counters.get("energy", 0)
    assert got == (2 * power - 1 if energy else 0)


def test_duplimancy() -> None:
    t = Chooser(["Vesuvan Duplimancy", BEAR], ["Giant Growth"], [ELF])
    t.cast("Giant Growth", BEAR)
    assert t.names().count(BEAR) + t.names().count(BEAR + " Token") == 2
    t = Chooser(["Vesuvan Duplimancy", BEAR], ["Giant Growth"], [ELF])
    t.cast("Giant Growth", ELF)
    assert len(t.names()) == 2


def test_a_triad() -> None:
    t = Chooser(["Triple Triad"])
    my_next(t, "PrecombatMain")
    assert len(t.cards("exile")) + len(t.cards("exile", 1)) == 2


def test_a_feast() -> None:
    c = "Case of the Uneaten Feast"
    t = Chooser([c], ["Angel's Mercy", BEAR], graveyard=[GIANT])
    assert not t.options(T.Activate, c)
    t.cast("Angel's Mercy")
    my_next(t, "PrecombatMain")
    t.activate(c)
    t.cast(GIANT)
    assert GIANT in t.names()


def test_a_lord() -> None:
    z = "Zul Ashur, Lich Lord"
    t = Chooser([z], graveyard=["Walking Corpse", BEAR])
    t.activate(z)
    t.cast("Walking Corpse")
    assert "Walking Corpse" in t.names() and not t.options(T.Cast, BEAR)


def test_vohar() -> None:
    v = "Vohar, Vodalian Desecrator"
    t = Chooser([v], graveyard=["Shock", BEAR])
    t.activate(v, nth=1)
    t.cast("Shock", THEM)
    assert t.life() == (20, 18) and t.names("exile") == ["Shock"]


def test_nils() -> None:
    n = "Nils, Discipline Enforcer"
    t = Chooser([n], [], [BEAR])
    t.to("End", n, BEAR)
    assert (counters(t, n).get("+1/+1"), t.size(BEAR)) == (1, (3, 3))


def test_garland() -> None:
    g = "Garland, Royal Kidnapper"
    t = Chooser([], [g], [BEAR])
    t.cast(g)
    assert BEAR in t.names() and t.size(BEAR) == (4, 4)
