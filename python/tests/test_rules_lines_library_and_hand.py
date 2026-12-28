"""The last lines of single cards, in play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from __future__ import annotations

import pytest
from test_keywords_given import PARSER, new
from test_library import OPPONENT
from test_rules_instructions_in_play import ANGEL, BEARS, ELVES, GIANT, INSTANT, SHOCK, SOL, SORCERY
from test_rules_lines import Lines, line, one, tokens
from test_rules_lines_spells_and_combat import (
    DRAW,
    FOREST,
    GROW,
    KILL,
    ME,
    STONE,
    around,
    lands,
    play,
)

import mtg_cards.rules.lines_library_and_hand  # noqa: F401
from mtg_sim import types as T

PARSER.subtypes |= {
    "Assassin",
    "Devil",
    "Dwarf",
    "Elf",
    "Equipment",
    "Food",
    "Hero",
    "Karn",
    "Mutant",
    "Nightmare",
}
PARSER.subtypes |= {"Spider", "Squirrel", "Zombie", "Calix", "Hydra", "Aura"}

KARN = "Legendary Planeswalker — Karn"
new("Test Nut", "Trample", "Creature — Squirrel")
MILL = new("Test Four Milled", "Target player mills four cards.", SORCERY)


@pytest.mark.parametrize(("yard", "drawn"), [(3, 3), (1, 2)])
def test_prophet(yard: int, drawn: int) -> None:
    zombie = new("Test Plain Zombie", "Trample", "Creature — Zombie")
    prophet = one(
        "Prophet", "When ~ enters, draw cards equal to the number of Zombies", "Creature — Zombie"
    )
    t = Lines([zombie], hand=[prophet], graveyard=[zombie] * yard)
    t.cast(prophet)
    assert t.drawn() == drawn


def test_transit_mage() -> None:
    mage = one(
        "Transit",
        "When ~ enters, you may search your library for an artifact card with mana value 4 or 5",
    )
    five = new("Test Five", "{T}: Add {C}.", "Artifact", mana_cost="{5}")
    t = Lines(hand=[mage], library={five: 1, SOL: 3})
    t.cast(mage, five)
    assert t.names("hand") == [five]
    t = Lines(hand=[mage], library={SOL: 3})
    t.cast(mage)
    assert t.names("hand") == []


@pytest.mark.parametrize("gone", [0, 1, 3])
def test_pursuit(gone: int) -> None:
    pursuit = one(
        "Pursuit", "Whenever you attack, put X +1/+1 counters on target attacking", "Enchantment"
    )
    lose = new("Test Losing", "Sacrifice a permanent: You gain 1 life.", "Enchantment")
    t = Lines([pursuit, lose, BEARS], hand=[])
    for _ in range(gone):
        t.activate(lose, SOL) if SOL in t.names() else t.activate(lose, t.cards()[0].id)
    t.attack(BEARS)
    assert t.life() == (20 + gone + (5 if gone == 3 else 0), 18 - gone)


def test_excruciator() -> None:
    demon = one("Demon", "When ~ enters, if it was cast, each player exiles all but the bottom six")
    t = Lines(hand=[demon])
    t.cast(demon)
    view = t.game.observe(0)
    assert [p.library_size for p in view.players] == [6, 6]
    assert all(c.face_down for c in t.cards("exile")) and len(t.cards("exile", 1)) == 34
    back = new(
        "Test Back Up",
        "Return target creature card from your graveyard to the battlefield.",
        SORCERY,
    )
    t = Lines(hand=[back], graveyard=[demon])
    t.cast(back)
    assert t.cards("exile") == []


def test_the_master() -> None:
    master = one("Master", "{T}: Put target creature card in a graveyard that was milled this turn")
    t = Lines([master], hand=[MILL], graveyard=[ANGEL], library={GIANT: 9})
    assert not t.options(T.Activate, master)
    t.cast(MILL, ME)
    t.activate(master, GIANT)
    giant = t.the(GIANT)
    assert (giant.power, giant.toughness, set(giant.colors), giant.subtypes) == (
        3,
        3,
        {"Green"},
        ("Mutant",),
    )


def test_karn() -> None:
    karn = new(
        "Test Karn",
        line("+1: Reveal the top two cards of your library. An opponent chooses one")
        + "\n"
        + line("−1: Put a card you own with a silver counter"),
        KARN,
        loyalty="5",
    )
    for which in (0, 1):
        t = Lines(hand=[karn], library={GIANT: 9})
        t.cast(karn)
        # The card goes with the choice, which the opponent makes.
        t.game.submit(T.Choose(t.options(T.Activate, karn)[0]))
        while t.game.observe(0).stack:
            d = t.game.decision
            assert d
            if d.reason == "Priority":
                t.game.submit(T.Choose(0))
                continue
            assert isinstance(d.kind, T.SelectObjects)
            if d.kind.candidates == (OPPONENT,):
                t.game.submit(T.Select((OPPONENT,)))
                continue
            assert d.player == 1 and len(d.kind.candidates) == 2
            t.game.submit(T.Select((d.kind.candidates[which],)))
        assert t.names("hand") == [GIANT] and dict(t.cards("exile")[0].counters) == {"silver": 1}
        around(t, "PrecombatMain")
        t.activate(karn, nth=1)
        # Another one was drawn.
        assert t.names("hand") == [GIANT] * 3 and t.names("exile") == []


def test_chainer() -> None:
    chainer = one("Dementia", "{B}{B}{B}, Pay 3 life: Put target creature card from a graveyard")
    t = Lines([chainer], theirs=[GIANT], hand=[KILL])
    t.cast(KILL, GIANT)
    t.activate(chainer)
    giant = t.the(GIANT)
    assert (
        t.life()[0] == 17
        and set(giant.colors) == {"Black"}
        and set(giant.subtypes) == {"Giant", "Nightmare"}
    )


def test_radioactive() -> None:
    spider = one("Bite", "{2}, Sacrifice ~: Search your library for a Spider Hero card")
    hero = new("Test Spider Hero", "Trample", "Creature — Spider Hero")
    other = new("Test Only Spider", "Trample", "Creature — Spider")
    t = Lines([spider], library={hero: 1, other: 3})
    t.activate(spider, hero)
    assert t.names("hand") == [hero] and t.names("graveyard") == [spider]


def test_lotus() -> None:
    lotus = one("Lotus", "{T}, Sacrifice one or more artifacts: Choose a color", "Artifact")
    t = Lines([lotus, SOL, STONE])
    t.activate(lotus, ME, SOL, STONE, "Red")
    assert t.names() == [lotus] and t.mana() == 6


def test_adnate() -> None:
    adnate = one(
        "Adnate", "{T}, Sacrifice a black or artifact creature: Add an amount", mana_cost="{G}"
    )
    t = Lines([adnate, "Darksteel Myr", BEARS])
    t.activate(adnate)
    assert t.names() == sorted([adnate, BEARS]) and t.mana() == 3


def test_vastwood() -> None:
    hydra = one("Hydra", "When ~ dies, you may distribute a number of +1/+1 counters")
    t = Lines([hydra, BEARS, ELVES], hand=[GROW, KILL])
    t.cast(GROW, hydra)
    t.cast(KILL, hydra, BEARS, 1, ELVES)
    assert (t.size(BEARS), t.size(ELVES)) == ((3, 3), (2, 2))


def test_desmond() -> None:
    desmond = one("Desmond", "Whenever ~ deals combat damage to a player, surveil X", power="3")
    t = Lines([desmond], library={GIANT: 9})
    t.attack(desmond, picks=[])
    assert t.life()[1] == 17


def test_nahiri() -> None:
    nahiri = one("Nahiri", "Whenever an equipped creature you control attacks, exile the top card")
    blade = new(
        "Test Dear Blade",
        "Equipped creature gets +1/+1.\nEquip {1}",
        "Artifact — Equipment",
        mana_cost="{9}{9}{9}",
    )
    t = Lines([nahiri, blade, BEARS], library={blade: 9})
    t.activate(blade, BEARS)
    t.attack(BEARS, nahiri)
    [exiled] = t.cards("exile")
    # 27 mana is more than there is.
    play(t, exiled.id)
    assert t.names().count(blade) == 2
    t = Lines([nahiri, blade, BEARS], library={GIANT: 9})
    t.attack(BEARS)
    assert t.cards("exile") == []


def test_feather() -> None:
    feather = one(
        "Feather",
        "Whenever you cast an instant or sorcery spell that targets a creature you control",
    )
    t = Lines([feather, BEARS], hand=[GROW, SHOCK])
    t.cast(GROW, BEARS)
    t.cast(SHOCK, OPPONENT)
    assert t.names("exile") == [GROW] and t.names("graveyard") == [SHOCK]
    t.to("End")
    assert t.names("hand") == [GROW]


def test_calix() -> None:
    calix = one(
        "Calix",
        "−3: Exile target creature or enchantment you don't control until",
        "Legendary Planeswalker — Calix",
        loyalty="4",
    )
    quiet = new("Test Quiet", "You have hexproof.", "Enchantment")
    end = new("Test Ending", "Destroy target enchantment.", INSTANT)
    t = Lines([quiet], hand=[calix, end], theirs=[GIANT])
    t.cast(calix)
    t.activate(calix)
    assert t.names(player=1) == []
    t.cast(end, quiet)
    assert t.names(player=1) == [GIANT]


@pytest.mark.parametrize(("top", "mine"), [(GIANT, []), (GIANT, [ELVES]), (SHOCK, [])])
def test_doors(top: str, mine: list[str]) -> None:
    doors = one(
        "Doors", "Whenever you attack, scry 2, then you may reveal the top card", "Artifact"
    )
    t = Lines([doors, BEARS, *mine], library={top: 9})
    t.attack(BEARS)
    assert t.life()[1] == (15 if top == GIANT else 18)
    if top == GIANT:
        assert ("Hexproof" in t.keywords(GIANT)) == bool(mine)


def test_shelob() -> None:
    shelob = one(
        "Shelob",
        "Whenever another creature dealt damage this turn by a Spider",
        "Creature — Spider",
    )
    bite = new("Test Biting", "{T}: ~ deals 1 damage to target creature.", "Creature — Spider")
    t = Lines([shelob, bite], hand=[KILL, KILL], theirs=[GIANT, ANGEL])
    t.activate(bite, GIANT)
    t.cast(KILL, ANGEL)
    assert tokens(t) == []
    t.cast(KILL, GIANT)
    [food] = tokens(t)
    assert food.name == GIANT and set(food.types) == {"Artifact"} and food.subtypes == ("Food",)
    t.activate(GIANT)
    assert t.life()[0] == 23 and tokens(t) == []


def test_orvar() -> None:
    orvar = new(
        "Test Orvar",
        "Whenever you cast an instant or sorcery spell, if it targets one or more other permanents you control, "
        "create a token that's a copy of one of those permanents.",
    )
    t = Lines([orvar, BEARS], hand=[GROW, GROW, SHOCK], theirs=[GIANT])
    t.cast(SHOCK, GIANT)
    t.cast(GROW, orvar)
    assert tokens(t) == []
    t.cast(GROW, BEARS)
    [copy] = tokens(t)
    assert copy.name == BEARS and (copy.power, copy.toughness) == (2, 2)


def test_rope() -> None:
    rope = new(
        "Test Rope",
        line(
            "{1}, {T}: Search your library for a basic land card, put it onto the battlefield tapped, then shuffle. The player"
        )
        + "\n"
        + line("{2}, {T}: Draw a card. The player to your right"),
        "Artifact",
    )
    for nth in (0, 1):
        t = Lines([rope], library={FOREST: 9})
        before = lands(t)
        t.activate(rope, *([FOREST] if nth == 0 else []), nth=nth)
        assert t.names(player=1) == [rope] and (lands(t) - before, len(t.cards("hand"))) == (
            1 - nth,
            nth,
        )


def test_sanctuary() -> None:
    sanctuary = one(
        "Sanctuary", "{4}: ~ becomes a 3/3 creature with vigilance", "Land", "{T}: Add {C}.\n"
    )
    t = Lines([sanctuary])
    t.activate(sanctuary)
    t.attack(sanctuary)
    land = t.the(sanctuary)
    assert t.life()[1] == 17 and not land.tapped
    assert t.keywords(sanctuary) == {"Vigilance"} and {"Bear", "Zombie"} <= set(land.subtypes)
    assert {"Land", "Creature"} <= set(land.types)
    t.to("Upkeep")
    assert t.size(sanctuary) == (3, 3)


@pytest.mark.parametrize(
    ("mine", "top", "food"), [([], BEARS, 0), (["Test Nut"], BEARS, 1), ([], "Test Nut", 1)]
)
def test_cache_grab(mine: list[str], top: str, food: int) -> None:
    grab = one("Grab", "mill four cards. You may put a permanent card from among", INSTANT)
    t = Lines(mine, hand=[grab], library={top: 9})
    t.cast(grab, top)
    assert t.names("hand") == [top] and len(tokens(t)) == food


def test_dream_harvest() -> None:
    harvest = one(
        "Harvest",
        "each opponent exiles cards from the top of their library until they have exiled",
        SORCERY,
    )
    t = Lines(hand=[harvest])
    t.cast(harvest)
    # There are only lands, which have no mana value.
    assert t.game.observe(0).players[1].library_size == 0


def test_earth_rumble() -> None:
    rumble = one(
        "Rumble", "earthbend 2. When you do, up to one target creature you control fights", SORCERY
    )
    t = Lines([GIANT], hand=[rumble], theirs=[BEARS])
    t.cast(rumble, FOREST, GIANT, BEARS)
    assert t.names(player=1) == []
    [land] = [c for c in t.cards() if {"Land", "Creature"} <= set(c.types)]
    assert (land.power, land.toughness) == (2, 2)
    assert DRAW
