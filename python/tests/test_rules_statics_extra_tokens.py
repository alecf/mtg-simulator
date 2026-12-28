"""Static abilities that few cards have, in play.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import PARSER, meaning, new
from test_library import OPPONENT, Table
from test_rules_instructions_in_play import (
    BEARS,
    ELVES,
    GIANT,
    INSTANT,
    SHOCK,
    SORCERY,
    Tail,
)
from test_rules_statics import AURA

from mtg_cards import Refused
from mtg_sim import types as T
from mtg_sim.positions import Permanent

PARSER.subtypes |= {"Drake", "Food", "Hamster", "Locus", "Mine", "Mouse", "Treasure"}


def tapped(t: Table) -> int:
    return sum(c.tapped for c in t.cards())


# ---- Costs ----


# [CR 601.2f]
def test_less_for_each_target() -> None:
    hinata = new(
        "Test Hinata",
        "Spells you cast cost {1} less to cast for each target.\n"
        "Spells your opponents cast cost {1} more to cast for each target.",
    )
    pair = new(
        "Test Pair Bolt",
        "~ deals 1 damage to each of up to two targets.",
        SORCERY,
        mana_cost="{3}{R}",
    )
    for targets, paid in (((), 4), ((OPPONENT,), 3), ((OPPONENT, ELVES), 2)):
        t = Tail([hinata], hand=[pair], theirs=[ELVES])
        t.cast(pair, *targets)
        assert tapped(t) == paid


# ---- Triggering again ----


def test_entering_triggers_twice() -> None:
    twice = new(
        "Test Naban",
        "If a Bear entering the battlefield causes a triggered ability of a "
        "permanent you control to trigger, that ability triggers an additional time.",
        "Creature — Elf",
    )
    seer = new(
        "Test Seer 2", "Whenever another creature enters, you gain 1 life.", "Creature — Elf"
    )
    t = Tail([twice, seer], hand=[BEARS, GIANT])
    t.cast(GIANT)
    assert t.life()[0] == 21
    t.cast(BEARS)
    assert t.life()[0] == 23


# ---- Instead ----


def test_a_card_before_conniving() -> None:
    leader = new(
        "Test Leader",
        "If a creature you control would connive, instead you draw a card, then that creature connives.",
    )
    conniver = new("Test Conniver", "When this creature enters, it connives.")
    t = Tail([leader], hand=[conniver, SHOCK])
    t.cast(conniver, SHOCK)
    # Drawn once for this and once as it connives, and it doesn't go on.
    assert t.drawn() == 2 and t.size(conniver) == (3, 3)


def test_exploring_twice() -> None:
    tracker = new(
        "Test Tracker 2",
        "If a creature you control would explore, instead it explores, then it explores again.",
    )
    scout = new("Test Scout 2", "When this creature enters, it explores.")
    t = Tail([tracker], hand=[scout], library={"Forest": 40})
    t.cast(scout)
    assert len(t.cards("hand")) == 2
    assert t.size(scout) == (2, 2)


# [CR 614.6]
def test_no_dying_for_opponents() -> None:
    anafenza = new(
        "Test Anafenza",
        "If a nontoken creature an opponent owns would die or a creature card not on the battlefield "
        "would be put into an opponent's graveyard, exile that card instead.",
    )
    coil = new("Test Mill 2", "Target player mills four cards.", SORCERY)
    t = Tail([anafenza, BEARS], hand=[SHOCK, SHOCK, coil], theirs=[ELVES])
    t.cast(SHOCK, ELVES)
    assert t.names("exile", 1) == [ELVES] and t.names("graveyard", 1) == []
    # Yours die, and lands are put there.
    t.cast(SHOCK, BEARS)
    assert BEARS in t.names("graveyard")
    t.cast(coil, OPPONENT)
    assert len(t.cards("graveyard", 1)) == 4


# [CR 614.6]
def test_onto_the_bottom_instead_of_the_graveyard() -> None:
    wheel = new(
        "Test Wheel 2",
        "Enchant player\nIf a card would be put into enchanted player's graveyard from anywhere, "
        "instead that card is revealed and put on the bottom of that player's library.",
        AURA,
    )
    t = Tail(hand=[wheel, SHOCK], theirs=[ELVES])
    t.cast(wheel, OPPONENT)
    size = t.game.observe(0).players[1].library_size
    t.cast(SHOCK, ELVES)
    assert t.names("graveyard", 1) == [] and t.names(player=1) == []
    assert t.game.observe(0).players[1].library_size == size + 1
    assert t.names("graveyard") == [SHOCK]


def test_looking_instead_of_drawing() -> None:
    spirit = new(
        "Test Spirit 2",
        "If you would draw a card, look at the top three cards of your library instead. Put one of "
        "those cards into your hand and the rest on the bottom of your library in any order.",
    )
    two = new("Test Divination", "Draw two cards.", SORCERY)
    t = Tail([spirit], hand=[two])
    before = t.game.observe(0).players[0].library_size
    t.cast(two)
    assert len(t.cards("hand")) == 2
    assert t.game.observe(0).players[0].library_size == before - 2


# ---- Combat ----


# [CR 508.1c]
def test_only_behind_a_greater_one() -> None:
    okk = new(
        "Test Okk",
        "This creature can't attack unless a creature with greater power also attacks.",
        power="4",
        toughness="4",
    )
    small = Tail([okk, GIANT])
    with pytest.raises(ValueError):
        small.attack(okk, GIANT)
    large = Tail([okk, "Colossal Dreadmaw"])
    large.attack(okk, "Colossal Dreadmaw")
    assert large.life()[1] == 10


# ---- Types ----


# [CR 205.3i, 305.6]
def test_every_nonbasic_land_type() -> None:
    nexus = new("Test Nexus 4", "This land is every nonbasic land type.\n{T}: Add {C}.", "Land")
    t = Tail([nexus])
    assert {"Locus", "Urza's", "Mine", "Tower"} <= set(t.the(nexus).subtypes)
    assert not {"Plains", "Forest"} & set(t.the(nexus).subtypes)


# [CR 305.7]
def test_lands_with_all_basic_types() -> None:
    bend = new(
        "Test Bending", "Lands you control gain all basic land types until end of turn.", INSTANT
    )
    nexus = new("Test Nexus 4", "This land is every nonbasic land type.\n{T}: Add {C}.", "Land")
    t = Tail([nexus], hand=[bend])
    t.cast(bend)
    assert {"Plains", "Island", "Swamp", "Mountain", "Forest", "Gate"} <= set(t.the(nexus).subtypes)
    assert len(t.options(T.Activate, nexus)) >= 1


# [CR 305.6, 305.7]
def test_every_land_type_with_its_mana() -> None:
    omo = new(
        "Test Omo",
        "Each land with an everything counter on it is every land type in addition to its other types.",
        "Enchantment",
    )
    nexus = new("Test Nexus 5", "{T}: Add {C}.", "Land")
    t = Tail([omo, Permanent(nexus, counters={"everything": 1})])
    assert {"Plains", "Forest", "Gate", "Urza's"} <= set(t.the(nexus).subtypes)
    assert len(t.options(T.Activate, nexus)) == 6


# ---- Sizes and colors ----


# [CR 611.2d]
def test_for_each_card_drawn_this_turn() -> None:
    fists = new(
        "Test Fists 2",
        "Draw a card. Until end of turn, target creature gains trample and gets +1/+0 for each card "
        "you've drawn this turn.",
        INSTANT,
    )
    more = new("Test Divination", "Draw two cards.", SORCERY)
    t = Tail([BEARS], hand=[fists, more])
    t.cast(fists, BEARS)
    assert t.size(BEARS) == (3, 2) and "Trample" in t.keywords(BEARS)
    # It was counted once, as this resolved.
    t.cast(more)
    assert t.size(BEARS) == (3, 2)


# [CR 105.3]
def test_the_color_of_your_choice() -> None:
    dog = new(
        "Test Mongrel",
        "Discard a card: This creature gets +1/+1 and becomes the color of your choice until end of turn.",
    )
    t = Tail([dog], hand=[SHOCK])
    t.activate(dog, "Black")
    assert t.size(dog) == (3, 3) and t.the(dog).colors == {"Black"}


# ---- As it was cast ----


# [CR 601.2b]
@pytest.mark.parametrize(
    ("mine", "hand", "shows", "life"),
    [
        ([], [], False, 20),
        (["Shivan Dragon"], [], False, 24),
        ([], ["Shivan Dragon"], True, 24),
        ([], ["Shivan Dragon"], False, 20),
    ],
)
def test_a_dragon_shown_or_there(mine: list[str], hand: list[str], shows: bool, life: int) -> None:
    tongue = new(
        "Test Tongue",
        "As an additional cost to cast this spell, you may reveal a Dragon card from your hand.\n"
        "Target player sacrifices a creature of their choice. If you revealed a Dragon card or "
        "controlled a Dragon as you cast this spell, you gain 4 life.",
        INSTANT,
    )
    t = Tail(mine, hand=[tongue, *hand], theirs=[BEARS])
    t.cast(tongue, OPPONENT, kicked=shows)
    assert t.names(player=1) == [] and t.life()[0] == life


# ---- From the graveyard ----


def test_back_from_the_graveyard() -> None:
    barrage = new(
        "Test Barrage",
        "~ deals 3 damage to any target.\n{3}{R}{R}: Return this card from your graveyard to your "
        "hand. Activate only if you attacked this turn.",
        SORCERY,
    )
    t = Tail([BEARS], graveyard=[barrage])
    assert not t.options(T.Activate, barrage)
    t.attack(BEARS)
    t.activate(barrage)
    assert t.names("hand") == [barrage]


# ---- Refused ----


@pytest.mark.parametrize(
    "text",
    [
        "If you would draw a card, whistle instead. Put one of those cards into your hand.",
        "Spells you cast cost {1} less to cast for each song they sing.",
        "This creature can't attack unless a creature with greater charm also attacks.",
        "If a Bear entering the battlefield causes a song to be sung, it is sung an additional time.",
        "This creature is every nonsense type.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
