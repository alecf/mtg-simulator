"""Static abilities that few cards have.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import PARSER, meaning, new
from test_library import OPPONENT, Table
from test_rules_statics import AURA, ENCHANT, blockers, paid

from mtg_cards import Refused
from mtg_sim import types as T

BEARS, ELVES, GIANT = "Grizzly Bears", "Llanowar Elves", "Hill Giant"
EQUIPMENT = "Artifact — Equipment"
PARSER.subtypes |= {"Flagbearer"}


def lands(t: Table) -> int:
    return sum("Land" in c.types for c in t.cards())


# ---- What is played from somewhere else ----


# [CR 611.3d]
def test_a_creature_from_the_graveyard_enters_tapped() -> None:
    edgar = new(
        "Test Edgar",
        "Once during each of your turns, you may cast a creature spell from your graveyard. If you "
        "cast a spell this way, that creature enters tapped.",
        "Artifact",
    )
    t = Table([edgar], hand=[BEARS], graveyard=[ELVES, GIANT])
    t.cast(BEARS)
    assert not t.the(BEARS).tapped
    t.cast(ELVES)
    assert t.the(ELVES).tapped
    assert not t.options(T.Cast, GIANT)


# [CR 614.6]
def test_an_instant_from_the_graveyard_is_exiled() -> None:
    kess = new(
        "Test Kess",
        "Once during each of your turns, you may cast an instant or sorcery spell from your "
        "graveyard. If a spell cast this way would be put into your graveyard, exile it instead.",
    )
    t = Table([kess], hand=["Shock"], graveyard=["Lightning Bolt", BEARS])
    assert not t.options(T.Cast, BEARS)
    t.cast("Shock", OPPONENT)
    t.cast("Lightning Bolt", OPPONENT)
    assert t.life() == (20, 15)
    assert (t.names("graveyard"), t.names("exile")) == ([BEARS, "Shock"], ["Lightning Bolt"])


# [CR 118.9]
def test_spells_that_cost_nothing() -> None:
    all_ = new(
        "Test All",
        "You may cast spells from your hand without paying their mana costs.",
        "Enchantment",
    )
    t = Table([all_], hand=[GIANT])
    t.cast(GIANT)
    assert (t.names(), paid(t)) == ([GIANT, all_], 0)


# [CR 601.3b]
def test_the_first_creature_spell_at_any_time() -> None:
    blue = new(
        "Test Blue",
        "You may cast the first creature spell you cast each turn as though it had flash.",
    )
    t = Table([blue], hand=[BEARS, ELVES], step="Upkeep")
    assert t.options(T.Cast, ELVES)
    t.cast(BEARS)
    assert not t.options(T.Cast, ELVES)
    assert not Table(hand=[BEARS], step="Upkeep").options(T.Cast, BEARS)


# [CR 702.85a]
def test_the_first_spell_has_cascade() -> None:
    nexus = new("Test Nexus 3", "The first spell you cast each turn has cascade.", "Enchantment")
    t = Table([nexus], hand=[GIANT, GIANT], library={"Shock": 3, "Forest": 20})
    t.cast(GIANT, "Shock", OPPONENT)
    assert t.names("graveyard") == ["Shock"]
    t.cast(GIANT)
    assert t.names("graveyard") == ["Shock"]


# ---- As something enters ----


# [CR 614.12a]
@pytest.mark.parametrize("card", ["Forest", "Shock"])
def test_a_land_to_discard(card: str) -> None:
    mox = new(
        "Test Mox",
        "If this artifact would enter, you may discard a land card instead. If you do, put this "
        "artifact onto the battlefield. If you don't, put it into its owner's graveyard.",
        "Artifact",
    )
    t = Table(hand=[mox, card])
    t.cast(mox)
    if card == "Forest":
        assert (t.names(), t.names("hand")) == ([mox], [])
    else:
        assert (t.names(), t.names("graveyard"), t.names("hand")) == ([], [mox], [card])


def test_two_lands_to_sacrifice() -> None:
    vale = new(
        "Test Vale",
        "If this land would enter, sacrifice two untapped lands instead. If you do, put this land "
        "onto the battlefield. If you don't, put it into its owner's graveyard.",
        "Land",
    )
    t = Table(hand=[vale])
    before = lands(t)
    t.land(vale)
    assert (lands(t), t.names()) == (before - 1, [vale])


def test_a_hand_that_is_discarded() -> None:
    aware = new("Test Aware", "As this enchantment enters, discard your hand.", "Enchantment")
    t = Table(hand=[aware, BEARS], their_hand=[ELVES])
    t.cast(aware)
    assert (t.names("hand"), t.names("graveyard")) == ([], [BEARS])
    assert t.names("hand", 1) == [ELVES]


# ---- What is attached ----


# [CR 205.1a, 613.1f]
def test_a_creature_that_becomes_a_land() -> None:
    moon = new(
        "Test Prison 2",
        'Enchant creature or land\nEnchanted permanent is a colorless land with "{T}: Add {C}" and loses '
        "all other card types and abilities.",
        AURA,
    )
    t = Table(["Prodigal Pyromancer", "Serra Angel"], hand=[moon])
    t.cast(moon, "Serra Angel")
    angel = t.the("Serra Angel")
    assert (set(angel.types), angel.subtypes) == ({"Land"}, ())
    assert "Flying" not in t.keywords("Serra Angel")
    assert set(t.the("Prodigal Pyromancer").types) == {"Creature"}


# [CR 614.6]
def test_what_does_not_untap() -> None:
    ice = new(
        "Test Ice",
        "Enchant creature\nWhen this Aura enters, tap enchanted creature.\nEnchanted creature "
        "can't become untapped.",
        AURA,
    )
    ready = new("Test Ready", "Untap all creatures.", "Sorcery")
    t = Table(theirs=[BEARS, ELVES], hand=[ice, ready])
    t.cast(ice, BEARS)
    assert t.the(BEARS).tapped
    t.cast(ready)
    assert t.the(BEARS).tapped


# [CR 301.5]
def test_an_aura_on_an_equipment() -> None:
    rune = new(
        "Test Rune",
        "Enchant permanent\nAs long as enchanted permanent is a creature, it has flying.\nAs long "
        'as enchanted permanent is an Equipment, it has "Equipped creature has flying."',
        AURA,
    )
    sword = new("Test Sword 2", "Equipped creature gets +1/+1.\nEquip {1}", EQUIPMENT)
    t = Table([BEARS, ELVES, sword], hand=[rune])
    t.cast(rune, sword)
    assert "Flying" not in t.keywords(BEARS)
    t.activate(sword, BEARS)
    assert ("Flying" in t.keywords(BEARS), "Flying" in t.keywords(ELVES)) == (True, False)
    t = Table([BEARS, sword], hand=[rune])
    t.cast(rune, BEARS)
    assert "Flying" in t.keywords(BEARS)


# [CR 301.5b]
def test_an_equipment_for_the_strong() -> None:
    naginata = new(
        "Test Naginata",
        "This Equipment can be attached only to a creature with power 3 or greater.\nEquipped "
        "creature gets +3/+0.\nEquip {1}",
        EQUIPMENT,
    )
    t = Table([BEARS, GIANT, naginata])
    t.activate(naginata, GIANT)
    assert t.size(GIANT) == (6, 3)
    t = Table([BEARS, naginata])
    if t.options(T.Activate, naginata):
        t.activate(naginata, BEARS)
    assert t.size(BEARS) == (2, 2)


def test_artifacts_that_become_equipment() -> None:
    lewis = new(
        "Test Lewis",
        "Noncreature, non-Equipment artifacts you control are Equipment in addition to their other "
        'types and have "Equipped creature gets +1/+0" and equip {1}.',
    )
    t = Table([lewis, BEARS, "Sol Ring"], theirs=["Mind Stone"])
    assert (t.the("Sol Ring").subtypes, t.the("Mind Stone").subtypes) == (("Equipment",), ())
    t.activate("Sol Ring", BEARS)
    assert t.size(BEARS) == (3, 2)


def test_what_it_does_for_whom() -> None:
    umbra = new(
        "Test Domination",
        ENCHANT + "As long as you control enchanted creature, it gets +2/+2. Otherwise, it can't "
        "block.",
        AURA,
    )
    t = Table([BEARS], theirs=[ELVES], hand=[umbra, umbra])
    t.cast(umbra, BEARS)
    assert t.size(BEARS) == (4, 4)
    t.cast(umbra, ELVES)
    assert t.size(ELVES) == (1, 1)
    assert t.the(ELVES).id not in blockers(t, BEARS)


# ---- Numbers from two descriptions ----


def test_two_things_to_count() -> None:
    adherents = new(
        "Test Adherents",
        "This creature gets +1/+1 for each creature you control and each creature card in your "
        "graveyard.",
    )
    t = Table([adherents, BEARS], graveyard=[ELVES, GIANT, "Shock"])
    assert t.size(adherents) == (2 + 4, 2 + 4)


# ---- Damage ----


# [CR 702.80a]
def test_damage_that_withers() -> None:
    torment = new(
        "Test Torment 2", "All damage is dealt as though its source had wither.", "Enchantment"
    )
    t = Table([torment], hand=["Shock"], theirs=[GIANT])
    t.cast("Shock", t.the(GIANT).id)
    assert t.size(GIANT) == (1, 1)


@pytest.mark.parametrize(("victim", "dies"), [("Goblin Piker", False), (BEARS, True)])
def test_damage_between_creatures_of_one_color(victim: str, dies: bool) -> None:
    plans = new(
        "Test Plans",
        "Prevent all damage that would be dealt to a creature by another creature if they share a "
        "color.",
        "Enchantment",
    )
    red = new(
        "Test Red Shooter", "{T}: This creature deals 2 damage to any target.", mana_cost="{R}"
    )
    t = Table([plans, red], theirs=[victim])
    t.activate(red, t.the(victim).id)
    assert (victim in t.names("graveyard", 1)) == dies


# ---- Choosing targets and fighting ----


# [CR 601.2c]
def test_a_flagbearer_has_to_be_a_target() -> None:
    flag = new(
        "Test Flag",
        "While an opponent is choosing targets as part of casting a spell they control or "
        "activating an ability they control, that player must choose at least one Flagbearer on the "
        "battlefield if able.",
        "Creature — Human Flagbearer",
    )
    for mine, theirs, only in (([], [flag, BEARS], True), ([flag], [BEARS], False)):
        t = Table(mine, theirs=theirs, hand=["Shock"])
        t.game.submit(T.Choose(t.options(T.Cast, "Shock")[0]))
        k = t.game.decision and t.game.decision.kind
        assert isinstance(k, T.SelectObjects)
        assert (k.candidates == (t.the(flag).id,)) == only


# [CR 508.1h]
def test_a_land_for_an_attack() -> None:
    dragon = new("Test Dragon 2", "This creature can't attack unless you sacrifice a land.")
    t = Table([dragon])
    before = lands(t)
    t.attack(dragon)
    assert (lands(t), t.life()) == (before - 1, (20, 18))


# ---- What has to be refused ----


@pytest.mark.parametrize(
    "text",
    [
        "As long as this creature is tapped, it's happy.",
        "As long as you control an artifact or are happy, this creature has flying.",
        "This creature gets +1/+1 for each creature you control and each friend.",
        "Once during each of your turns, you may cast a creature spell from your graveyard. If you "
        "cast a spell this way, that creature enters laughing.",
        "Once during each of your turns, you may cast a creature spell from your graveyard. If a "
        "spell cast this way would be put into your graveyard, exile it instead.",
        "As this creature enters, sing a song.",
        "As this creature enters, exile target creature.",
        "Damage is dealt as though its source had wither and humor.",
        "Enchanted creature's controller may have it assign its combat damage as though it slept.",
        "Creatures with no manners get +2/+2.",
        "Each creature you control has flying if it's white and haste if it's tired.",
        "You may reveal this card from your opening hand. If you do, at the beginning of the first "
        "upkeep, everybody smiles.",
        "This creature can't attack unless you apologize.",
    ],
)
def test_statics_that_are_not_clear(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
