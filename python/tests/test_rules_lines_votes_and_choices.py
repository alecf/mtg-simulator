"""Single cards that are seldom played, in play: numbers, words, colors, and coins that are chosen or
come up as something enters or is activated. What is expected was written from the texts and the rules."""

import pytest
from test_library import BASICS
from test_rules_choices import Chooser, Mode, refused
from test_rules_single_mass_effects import hand
from test_rules_single_returned_and_counters import counters, my_next

from mtg_sim import types as T

BEAR, GIANT, ELF, ANGEL = "Runeclaw Bear", "Hill Giant", "Llanowar Elves", "Serra Angel"
KNIGHT, SHOCK = "Silver Knight", "Shock"
ME, THEM = T.Player(0), T.Player(1)


def lands(t: Chooser, player: int = 0) -> int:
    return sum(c.name in BASICS for c in t.cards(player=player))


# ---- Votes, piles, and what each player chooses ----


def test_messenger_jays() -> None:
    j = "Messenger Jays"
    t = Chooser([], [j, SHOCK])
    before = t.drawn()
    t.cast(j, Mode(0), Mode(1))
    # One vote for each: a counter, and a card drawn and one discarded.
    assert t.size(j) == (3, 2) and t.drawn() == before + 1
    assert hand(t, 0) == 1 and len(t.cards("graveyard")) == 1


def test_an_archangel_of_strife() -> None:
    a = "Archangel of Strife"
    t = Chooser([BEAR], [a], [GIANT])
    t.cast(a, Mode(0), Mode(1))
    assert t.size(BEAR) == (5, 2) and t.size(GIANT) == (3, 6) and t.size(a) == (9, 6)


def test_an_archangel_and_peace_for_all() -> None:
    a = "Archangel of Strife"
    t = Chooser([BEAR], [a], [GIANT])
    t.cast(a, Mode(1), Mode(1))
    assert t.size(BEAR) == (2, 5) and t.size(GIANT) == (3, 6)


def test_a_disciple() -> None:
    d = "Disciple of Caelus Nin"
    t = Chooser([BEAR, GIANT], [d], [ELF, ANGEL])
    t.cast(d, BEAR, GIANT, ANGEL)
    assert t.names() == sorted([BEAR, GIANT, d]) and t.names(player=1) == [ANGEL]
    t.to("Upkeep")
    t.to("PrecombatMain")
    assert t.names(player=1) == [ANGEL]  # Nothing phases in.


@pytest.mark.parametrize(("pile", "can"), [(0, True), (1, False)])
def test_stand_or_fall(pile: int, can: bool) -> None:
    t = Chooser(["Stand or Fall", GIANT], [], [BEAR])
    blocked = False
    for _ in range(200):
        d = t.game.decision
        assert d
        if t.game.observe(0).step == "PostcombatMain":
            break
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(GIANT).id: THEM}))
        elif d.reason == "Blockers":
            blocked = str(t.the(BEAR).id) in str(d.kind)
            t.game.submit(T.Block({}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        elif isinstance(d.kind, T.SelectObjects):
            # The first pile holds the bear.
            t.game.submit(T.Select(tuple(d.kind.candidates[: d.kind.max])))
        elif isinstance(d.kind, T.ChooseOne) and len(d.kind.options) == 2:
            t.game.submit(T.Choose(pile))
        else:
            t.game.submit(t.game.suggest())
    assert blocked == can


def test_raiding_party() -> None:
    r = "Raiding Party"
    t = Chooser([r, "Ironclaw Orcs", KNIGHT], [], [ANGEL])
    plains = [c.id for c in t.cards() if c.name == "Plains"][:2]
    t.activate(r, KNIGHT, *plains)
    # They tapped nothing, so that three of mine and all five of theirs are gone.
    mine, theirs = ([c.name for c in t.cards(player=p)].count("Plains") for p in (0, 1))
    assert (mine, theirs) == (2, 0)


def test_limited_resources() -> None:
    r = "Limited Resources"
    t = Chooser([], [r, "Forest"])
    t.cast(r)
    assert (lands(t), lands(t, 1)) == (5, 5)
    assert not t.options(T.PlayLand, "Forest")


def test_world_queller() -> None:
    t = Chooser(["World Queller", ELF], [], [BEAR, "Glorious Anthem"])
    my_next_picks(t, "Creature", ELF)
    assert t.names() == ["World Queller"] and t.names(player=1) == ["Glorious Anthem"]


def my_next_picks(t: Chooser, *picks: object) -> None:
    """My next upkeep, in which this is chosen."""
    for s in ("End", "Upkeep", "End"):
        t.to(s)
    t.to("Upkeep", *picks)


def test_world_queller_who_may() -> None:
    t = Chooser(["World Queller", ELF], [], [BEAR])
    for s in ("End", "Upkeep", "End"):
        t.to(s)
    t.to("Upkeep", yes=False)
    assert t.names(player=1) == [BEAR] and len(t.names()) == 2


# ---- As it enters ----


@pytest.mark.parametrize("seed", range(1, 7))
def test_a_molten_sentry(seed: int) -> None:
    m = "Molten Sentry"
    t = Chooser([], [m], seed=seed)
    t.cast(m)
    assert (t.size(m), t.keywords(m)) in [((5, 2), {"Haste"}), ((2, 5), {"Defender"})]


def test_a_nameless_race() -> None:
    n = "Nameless Race"
    t = Chooser([], [n], [ANGEL, "Glorious Anthem"])
    t.cast(n, 2)
    assert t.size(n) == (2, 2) and t.life() == (18, 20)


def test_a_nameless_race_and_nothing_white() -> None:
    n = "Nameless Race"
    t = Chooser([], [n], [BEAR])
    t.cast(n)
    assert t.names() == [] and t.life() == (20, 20)


def test_a_shapeshifter() -> None:
    s = "Shapeshifter"
    t = Chooser([], [s])
    t.cast(s, 5)
    assert t.size(s) == (5, 2)
    my_next_picks(t, 1)
    assert t.size(s) == (1, 6)


def test_alhammarret() -> None:
    a = "Alhammarret, High Arbiter"
    t = Chooser([], [a], their_hand=[SHOCK, SHOCK, "Lightning Bolt"])
    t.cast(a, SHOCK)
    t.to("Upkeep")
    assert can_cast(t, "Lightning Bolt") and not can_cast(t, SHOCK)


def can_cast(t: Chooser, name: str) -> bool:
    d = t.game.decision
    assert d and d.player == 1 and isinstance(d.kind, T.ChooseOne)
    ids = {c.id for c in t.cards("hand", 1) if c.name == name}
    assert ids
    return any(isinstance(o, T.Cast) and o.card in ids for o in d.kind.options)


def test_alhammarret_when_the_card_is_gone() -> None:
    a = "Alhammarret, High Arbiter"
    t = Chooser([], [a, "Duress", SHOCK], their_hand=[SHOCK, SHOCK, "Lightning Bolt"])
    t.cast(a, SHOCK)
    t.cast("Duress", SHOCK)
    t.to("Upkeep")
    assert t.names("graveyard", 1) == [SHOCK]
    assert can_cast(t, "Lightning Bolt") and not can_cast(t, SHOCK)


def test_a_null_chamber() -> None:
    n = "Null Chamber"
    t = Chooser([], [n, SHOCK, "Lightning Bolt", BEAR])
    t.cast(n, SHOCK, "Lightning Bolt")
    assert not t.options(T.Cast, SHOCK) and not t.options(T.Cast, "Lightning Bolt")
    assert t.options(T.Cast, BEAR)


def test_an_illusionary_terrain() -> None:
    i = "Illusionary Terrain"
    t = Chooser([], [i, "Volcanic Island"])
    t.land("Volcanic Island")
    t.cast(i, "Island", "Forest")
    kinds = [set(c.subtypes) for c in t.cards() if c.name == "Island"]
    assert kinds == [{"Forest"}] * 5
    assert set(t.the("Volcanic Island").subtypes) == {"Island", "Mountain"}  # It isn't basic.


@pytest.mark.parametrize(("word", "color", "kind"), [(0, "White", "Citizen"), (3, "Red", "Goblin")])
def test_sarpadian_empires(word: int, color: str, kind: str) -> None:
    s = "Sarpadian Empires, Vol. VII"
    t = Chooser([], [s])
    t.cast(s, Mode(word))
    t.activate(s)
    [token] = [c for c in t.cards() if kind in c.subtypes]
    assert (token.power, token.toughness, tuple(token.colors)) == (1, 1, (color,))


def test_a_riptide_replicator() -> None:
    r = "Riptide Replicator"
    t = Chooser([], [r])
    t.cast(r, 3, "Blue", "Whale")
    t.activate(r)
    [token] = [c for c in t.cards() if "Whale" in c.subtypes]
    assert (token.power, token.toughness, tuple(token.colors)) == (3, 3, ("Blue",))


def test_a_chromatic_armor() -> None:
    a = "Chromatic Armor"
    t = Chooser([BEAR], [a, SHOCK, SHOCK])
    t.cast(a, BEAR, "Red")
    t.cast(SHOCK, BEAR)
    assert BEAR in t.names()
    t.activate(a, "Green")  # {1}, and it is the last color that counts.
    t.cast(SHOCK, BEAR)
    assert BEAR not in t.names()


def test_a_pitlord() -> None:
    p = "Tyrannical Pitlord"
    t = Chooser([BEAR, GIANT], [p, "Doom Blade", "Murder"])
    t.cast(p, BEAR)
    assert t.size(BEAR) == (5, 5) and t.keywords(BEAR) == {"Flying"} and t.size(GIANT) == (3, 3)
    t.cast("Murder", p)
    assert t.names() == [GIANT]


def pay_with(t: Chooser, *lands: str) -> None:
    """Cast what is being cast with the mana of these lands."""
    names = {c.id: c.name for c in t.cards()}
    left = list(lands)
    while (d := t.game.decision) and d.reason in ("ManaAbilities", "SpendMana"):
        assert isinstance(d.kind, T.ChooseOne)
        if d.reason == "SpendMana":
            t.game.submit(T.Choose(0))
            continue
        want = left.pop(0) if left else None
        t.game.submit(
            T.Choose(
                next(
                    i
                    for i, o in enumerate(d.kind.options)
                    if (names.get(o.source) == want if isinstance(o, T.Activate) else want is None)
                )
            )
        )


@pytest.mark.parametrize(
    ("green", "white", "own", "others"), [(4, 0, 6, 0), (3, 1, 3, 0), (0, 4, 0, 2), (2, 2, 3, 1)]
)
def test_a_clay_champion(green: int, white: int, own: int, others: int) -> None:
    c = "Clay Champion"
    t = Chooser([BEAR], [c])
    t.game.submit(T.Choose(t.options(T.Cast, c)[0]))
    t.game.submit(T.Number(0))
    pay_with(t, *["Forest"] * green, *["Plains"] * white)
    t.settle(BEAR)
    assert counters(t, c).get("+1/+1", 0) == own and counters(t, BEAR).get("+1/+1", 0) == others


# ---- Taking control ----


def test_a_seasinger() -> None:
    s = "Seasinger"
    t = Chooser([s], [], [ANGEL])
    t.activate(s, ANGEL)
    assert ANGEL in t.names()
    my_next_picks(t, s)  # It stays tapped.
    assert ANGEL in t.names()
    my_next_picks(t)
    assert ANGEL in t.names(player=1)


def my_next_stay(t: Chooser, stay: bool) -> None:
    for s in ("End", "Upkeep", "End"):
        t.to(s)
    t.to("Upkeep", yes=stay)


def test_an_old_man() -> None:
    o = "Old Man of the Sea"
    t = Chooser([o], ["Giant Growth"], [BEAR, GIANT])
    t.activate(o, BEAR)
    assert BEAR in t.names()
    t.cast("Giant Growth", BEAR)
    assert BEAR in t.names(player=1)  # Its power is greater now.


def test_a_callous_oppressor() -> None:
    c = "Callous Oppressor"
    t = Chooser([], [c], [BEAR, GIANT])
    t.cast(c, "Bear")
    my_next(t, "PrecombatMain")
    t.activate(c)  # Only the giant can be a target.
    assert GIANT in t.names() and BEAR not in t.names()


# ---- Numbers and secrets ----


@pytest.mark.parametrize(("theirs", "held"), [(2, 3), (3, 0)])
def test_an_expert_level_safe(theirs: int, held: int) -> None:
    s = "Expert-Level Safe"
    t = Chooser([], [s])
    t.cast(s)
    assert len(t.cards("exile")) == 2
    t.activate(s, 2, theirs)
    if theirs == 2:
        assert hand(t, 0) == 2 and s in t.names("graveyard") and not t.cards("exile")
    else:
        assert hand(t, 0) == 0 and len(t.cards("exile")) == 3


@pytest.mark.parametrize(
    ("numbers", "life", "size"), [((4, 2), (16, 20), (5, 5)), ((2, 4), (20, 16), (3, 3)), ((3, 3), (17, 17), (5, 5))]
)  # fmt: skip
def test_a_menacing_ogre(
    numbers: tuple[int, int], life: tuple[int, int], size: tuple[int, int]
) -> None:
    m = "Menacing Ogre"
    t = Chooser([], [m])
    t.cast(m, *numbers)
    assert t.life() == life and t.size(m) == size


@pytest.mark.parametrize(("many", "draws"), [(2, 1), (1, 0)])
def test_a_scrying_glass(many: int, draws: int) -> None:
    s = "Scrying Glass"
    t = Chooser([s], [], their_hand=[SHOCK, "Lightning Bolt", BEAR])
    t.activate(s, many, "Red")
    assert t.drawn() == draws


def test_nahiris_sacrifice() -> None:
    n = "Nahiri's Sacrifice"
    t = Chooser([GIANT, ELF], [n], [ANGEL])
    t.cast(n, 4, ANGEL)
    assert ANGEL in t.names("graveyard", 1) and t.names() == [ELF]


def test_nahiris_sacrifice_of_an_elf() -> None:
    n = "Nahiri's Sacrifice"
    t = Chooser([GIANT, ELF], [n], [BEAR])
    t.cast(n, 1, BEAR)
    assert BEAR in t.names(player=1) and t.names() == [GIANT]


def test_soul_echo() -> None:
    s = "Soul Echo"
    t = Chooser([], [s, SHOCK])
    t.cast(s, 3)
    my_next_stay(t, True)
    t.cast(SHOCK, ME)
    assert t.life()[0] == 20 and counters(t, s) == {"echo": 1}


def test_soul_echo_when_they_do_not() -> None:
    s = "Soul Echo"
    t = Chooser([], [s, SHOCK])
    t.cast(s, 3)
    my_next_stay(t, False)
    t.cast(SHOCK, ME)
    assert t.life()[0] == 18 and counters(t, s) == {"echo": 3}


def test_soul_echo_without_counters() -> None:
    s = "Soul Echo"
    t = Chooser([], [s])
    t.cast(s, 0)
    my_next(t, "Upkeep")
    assert s in t.names("graveyard")


# ---- Colors, types, and abilities ----


def test_a_sungold_sentinel() -> None:
    s = "Sungold Sentinel"
    t = Chooser([s, BEAR, ANGEL], [SHOCK, "Doom Blade"])
    t.activate(s, "Red")
    before = t.options(T.Cast, SHOCK)
    assert before
    t.game.submit(T.Choose(before[0]))
    d = t.game.decision
    # Hexproof from red doesn't keep me from it.
    assert d and isinstance(d.kind, T.SelectObjects) and t.the(s).id in d.kind.candidates


def test_no_coven() -> None:
    s = "Sungold Sentinel"
    assert not Chooser([s, BEAR]).options(T.Activate, s)


@pytest.mark.parametrize(("other", "lives"), [(GIANT, False), (ELF, True)])
def test_a_zombie_boa(other: str, lives: bool) -> None:
    z = "Zombie Boa"
    t = Chooser([z], [], [other])
    t.activate(z, "Red")
    block(t, z, other)
    assert (other in t.names("graveyard", 1)) and (z in t.names()) and lives == (other == ELF)


def block(t: Chooser, attacker: str, *blockers: str) -> None:
    done = False
    while not (done and t.game.observe(0).step == "PostcombatMain"):
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(attacker).id: THEM}))
            done = True
        elif d.reason == "Blockers":
            t.game.submit(T.Block({t.the(b).id: (t.the(attacker).id,) for b in blockers}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)


def test_a_slug() -> None:
    g = "Giant Slug"
    t = Chooser([g])
    t.activate(g)
    my_next_picks(t, "Island")
    seen = str(t.game._game.observe(0))
    assert "Landwalk" in seen


def test_barbarian_guides() -> None:
    b = "Barbarian Guides"
    t = Chooser([b, BEAR])
    t.activate(b, BEAR, "Island")
    assert "Snow" in str(t.game._game.observe(0))
    t.to("End")
    assert t.names() == [b] and t.names("hand") == [BEAR]


def test_a_dwarven_sea_clan() -> None:
    c = "Dwarven Sea Clan"
    t = Chooser([c, ANGEL], [], [])
    assert not t.options(T.Activate, c)  # Nothing attacks yet.


def test_an_infected_plague() -> None:
    n = "Necrotic Plague"
    t = Chooser([GIANT], [n], [BEAR])
    t.cast(n, BEAR)
    t.to("Upkeep")
    assert t.names(player=1) == [] and t.the(n).attached
    assert t.the(n).attached == t.the(GIANT).id


def test_festering() -> None:
    f = "Festering Newt"
    t = Chooser([f], [SHOCK], [BEAR, GIANT])
    t.cast(SHOCK, f, GIANT)
    assert t.size(GIANT) == (2, 2)
    t = Chooser([f, "Bogbrew Witch"], [SHOCK], [BEAR, GIANT])
    t.cast(SHOCK, f, GIANT)
    assert GIANT in t.names("graveyard", 1)


def test_refused() -> None:
    refused("{T}: Target creature gains hexproof from the last chosen color until end of turn.")
    refused(
        "As ~ enters, choose a number between one and the number of creatures.".replace(
            "~", "Test Card"
        )
    )
