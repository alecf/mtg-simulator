"""Static abilities in words that hardly any other card has.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import PARSER, meaning, new
from test_library import Table
from test_rules_statics import AURA

from mtg_cards import Refused
from mtg_sim import types as T

BEARS, ELVES, GIANT = "Grizzly Bears", "Llanowar Elves", "Hill Giant"
PARSER.subtypes |= {"Insect", "Vehicle"}


# [CR 205.1a]
def test_all_that_it_was_is_lost() -> None:
    mutation = new(
        "Test Mutation",
        "Enchant creature\nEnchanted creature is an Insect artifact creature with base power and "
        "toughness 0/1 and has indestructible, and it loses all other abilities, card types, and "
        "creature types.",
        AURA,
    )
    muse = new("Test Muse 2", "Flying", "Enchantment Creature — Bear")
    t = Table([muse, ELVES], hand=[mutation])
    t.cast(mutation, muse)
    it = t.the(muse)
    assert (set(it.types), it.subtypes) == ({"Artifact", "Creature"}, ("Insect",))
    assert (t.size(muse), t.keywords(muse)) == ((0, 1), {"Indestructible"})
    assert t.the(ELVES).subtypes == ("Elf", "Druid")


# [CR 301.7]
def test_a_creature_that_needs_a_crew() -> None:
    wheels = new(
        "Test Wheels",
        "Enchant artifact or creature\nEnchanted permanent is a Vehicle artifact with crew 5 and "
        "it loses all other card types.",
        AURA,
    )
    t = Table(["Serra Angel", GIANT, GIANT], hand=[wheels])
    t.cast(wheels, "Serra Angel")
    angel = t.the("Serra Angel")
    assert (set(angel.types), angel.subtypes) == ({"Artifact"}, ("Vehicle",))
    t.activate("Serra Angel")
    assert set(t.the("Serra Angel").types) == {"Artifact", "Creature"}


@pytest.mark.parametrize("artifact", ["Sol Ring", "Ornithopter"])
def test_an_artifact_that_comes_to_life(artifact: str) -> None:
    """It goes on being so, though it is a creature because of this."""
    animate = new(
        "Test Animate",
        "Enchant artifact\nAs long as enchanted artifact isn't a creature, it's an artifact "
        "creature with power and toughness each equal to its mana value.",
        AURA,
    )
    t = Table([artifact], hand=[animate])
    t.cast(animate, artifact)
    assert t.size(artifact) == ((1, 1) if artifact == "Sol Ring" else (0, 2))
    assert set(t.the(artifact).types) == {"Artifact", "Creature"}


# [CR 614.12a]
@pytest.mark.parametrize(("eaten", "size"), [([], 2), ([ELVES], 4), ([ELVES, BEARS], 6)])
def test_as_many_as_are_sacrificed(eaten: list[str], size: int) -> None:
    hellion = new(
        "Test Hellion",
        "As this creature enters, you may sacrifice any number of creatures and/or planeswalkers. "
        "If you do, it enters with twice that many +1/+1 counters on it.",
    )
    t = Table([ELVES, BEARS], hand=[hellion], theirs=[GIANT])
    t.cast(hellion, *eaten)
    assert t.size(hellion) == (size, size)
    assert t.names("graveyard") == sorted(eaten)
    assert t.names(player=1) == [GIANT]


@pytest.mark.parametrize(("pays", "size"), [(True, 3), (False, 2)])
def test_something_to_return_first(pays: bool, size: int) -> None:
    sphinx = new(
        "Test Rescuer",
        "As this creature enters, you may return a nonland permanent you control to its owner's "
        "hand. If you do, this creature enters with a +1/+1 counter on it.",
    )
    t = Table([ELVES], hand=[sphinx])
    t.cast(sphinx, yes=pays)
    assert t.size(sphinx) == (size, size)
    assert (ELVES in t.names("hand")) == pays


# [CR 122.6]
def test_counters_of_every_kind() -> None:
    thief = new(
        "Test Thief 2",
        "As this creature enters, remove all counters from all permanents. This creature enters "
        "with a +1/+1 counter on it for each counter removed this way.",
    )
    growth = new("Test Growth 6", "Put two +1/+1 counters on target creature.", "Sorcery")
    t = Table([ELVES], theirs=[BEARS], hand=[growth, growth, thief])
    t.cast(growth, ELVES)
    t.cast(growth, t.the(BEARS).id)
    t.cast(thief)
    assert (t.size(ELVES), t.size(BEARS), t.size(thief)) == ((1, 1), (2, 2), (6, 6))


def test_others_of_the_same_name() -> None:
    box = new(
        "Test Box 2",
        "Each nontoken creature you control gets +1/+1 for each other creature you control with the "
        "same name as that creature.",
        "Artifact",
    )
    t = Table([box, BEARS, BEARS, BEARS, ELVES], theirs=[BEARS])
    sizes = [(c.power, c.toughness) for c in t.cards() if c.name == BEARS]
    assert sizes == [(4, 4)] * 3
    assert t.size(ELVES) == (1, 1)
    [theirs] = [c for c in t.cards(player=1) if c.name == BEARS]
    assert (theirs.power, theirs.toughness) == (2, 2)


# [CR 702.11b, 609.4]
@pytest.mark.parametrize("mine", [True, False])
def test_hexproof_that_does_not_help(mine: bool) -> None:
    light = new(
        "Test Light",
        "Creatures your opponents control with hexproof can be the targets of spells and abilities "
        "you control as though they didn't have hexproof.",
        "Artifact",
    )
    shy = new("Test Shy 2", "Hexproof")
    t = Table([light] if mine else [], theirs=[shy], hand=["Shock"])
    t.game.submit(T.Choose(t.options(T.Cast, "Shock")[0]))
    k = t.game.decision and t.game.decision.kind
    assert isinstance(k, T.SelectObjects)
    assert (t.the(shy).id in k.candidates) == mine


def test_a_whole_tribe_rushes() -> None:
    swarm = new(
        "Test Swarm 3",
        "Each Bear you control has trample, attacks each combat if able, and gets +X/+0, where X is "
        "the number of other Bears you control.",
        "Enchantment",
    )
    t = Table([swarm, BEARS, BEARS, BEARS, ELVES], theirs=[BEARS])
    sizes = [(c.power, c.toughness) for c in t.cards() if c.name == BEARS]
    assert sizes == [(4, 2)] * 3
    assert t.size(ELVES) == (1, 1)


@pytest.mark.parametrize(
    "text",
    [
        "As this creature enters, sacrifice any number of friends. This creature enters with that "
        "many +1/+1 counters on it.",
        "As this creature enters, you may sacrifice any number of creatures. This creature enters "
        "with that many +1/+1 counters on it.",
        "As this creature enters, you may sing a song. If you do, this creature enters with a +1/+1 "
        "counter on it.",
        "Creatures your opponents control with hexproof can be the targets of spells and abilities "
        "you control as though they didn't have shroud.",
        "Enchanted permanent is a Vehicle artifact with crew 5 and it loses all other friends.",
        "Each Bear you control has trample, attacks each combat if able, and gets +X/+0, where X is "
        "the number of its friends.",
    ],
)
def test_words_that_are_not_known(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
