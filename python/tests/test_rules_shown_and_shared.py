"""Some cards of a hand, this and something else together, the size of this, and face down.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_attacking_and_blocking import block, until
from test_rules_library import REST, Known
from test_rules_named_again import PARSER, new

import mtg_sim.types as T
from mtg_cards import Refused

TOLL = (
    "Target player reveals a number of cards from their hand equal to the number of artifacts you "
    "control. You choose one of them. That player discards that card."
)


def test_they_choose_what_is_shown_and_you_what_goes() -> None:
    """Mire's Toll."""
    name = new("Test Toll", TOLL)
    hand = ["Runeclaw Bear", "Hill Giant", "Gray Ogre"]
    t = Table(["Sol Ring", "Sol Ring"], [name], their_hand=hand)
    # Two are shown, and one of the two is discarded, not the third.
    t.cast(name, OPPONENT, "Hill Giant", "Gray Ogre", "Gray Ogre")
    assert t.names("hand", 1) == ["Hill Giant", "Runeclaw Bear"]
    assert t.names("graveyard", 1) == ["Gray Ogre"]


def test_nothing_is_shown_without_any() -> None:
    name = new("Test Toll", TOLL)
    t = Table([], [name], their_hand=["Runeclaw Bear"])
    t.cast(name, OPPONENT)
    assert t.names("hand", 1) == ["Runeclaw Bear"]


def test_fewer_cards_than_asked_for() -> None:
    name = new("Test Toll", TOLL)
    t = Table(["Sol Ring", "Sol Ring", "Sol Ring"], [name], their_hand=["Runeclaw Bear"])
    t.cast(name, OPPONENT)
    assert t.names("hand", 1) == [] and t.names("graveyard", 1) == ["Runeclaw Bear"]


def test_both_go_back() -> None:
    """Coastal Wizard: "another" isn't this one."""
    name = new(
        "Test Coast",
        "{0}: Return this creature and another target creature to their owners' hands.",
        "Creature — Goblin",
    )
    t = Table([name], theirs=["Hill Giant", "Runeclaw Bear"])
    t.activate(name, "Hill Giant")
    assert t.names("hand") == [name] and t.names("hand", 1) == ["Hill Giant"]
    assert t.names() == [] and t.names(player=1) == ["Runeclaw Bear"]
    assert Table([name]).options(T.Activate, name) == []


def test_both_are_shuffled_away() -> None:
    """Void Stalker: each owner shuffles, and nobody has them on top for certain."""
    name = new(
        "Test Void",
        "{0}: Put this creature and target creature on top of their owners' libraries, then those "
        "players shuffle their libraries.",
        "Creature — Goblin",
    )
    t = Known(mine=[name], theirs=["Hill Giant"])
    t.activate(name, "Hill Giant")
    assert t.names() == [] and t.names(player=1) == []
    assert t.size_of() == t.size_of(1) == len(REST) + 1


def test_what_it_blocks_goes_along() -> None:
    """Gomazoa: only the creature that it blocks."""
    name = new(
        "Test Jelly",
        "{0}: Put this creature and each creature it's blocking on top of their owners' libraries, "
        "then those players shuffle.",
        "Creature — Goblin",
    )
    t = Table(["Hill Giant", "Gray Ogre"], theirs=[name])
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the(n).id: OPPONENT for n in ("Hill Giant", "Gray Ogre")}))
    until(t, "Blockers")
    t.game.submit(block(t, {name: "Hill Giant"}))
    while t.game.decision and t.game.decision.player != 1:
        t.game.submit(T.Choose(0))
    t.activate(name)
    assert t.names() == ["Gray Ogre"] and t.names(player=1) == []


@pytest.mark.parametrize(("yes", "size"), [(True, (5, 4)), (False, (2, 2))])
def test_as_big_as_this(yes: bool, size: tuple[int, int]) -> None:
    """Exuberant Wolfbear: what it has at that time, and until end of turn."""
    name = new(
        "Test Wolfbear",
        "{0}: You may have the base power and toughness of target Bear you control become equal to "
        "this creature's power and toughness until end of turn.",
        "Creature — Goblin",
        power="5",
        toughness="4",
    )
    t = Table([name, "Runeclaw Bear"], ["Giant Growth"])
    t.activate(name, "Runeclaw Bear", yes=yes)
    assert t.size("Runeclaw Bear") == size
    # It doesn't grow along later. [CR 608.2h]
    t.cast("Giant Growth", name)
    assert t.size(name) == (8, 7) and t.size("Runeclaw Bear") == size
    t.to("Upkeep")
    assert t.size("Runeclaw Bear") == (2, 2)


def test_turned_face_down() -> None:
    """Backslide: a 2/2 without a name. [CR 708.2a]"""
    name = new("Test Slide", "Turn target creature with a morph ability face down.")
    morph = new("Test Morph", "Flying\nMorph {2}", "Creature — Goblin", power="4", toughness="5")
    t = Table([morph, "Hill Giant"], [name])
    t.cast(name, morph)
    assert t.names() == sorted(["", "Hill Giant"]) and t.size("") == (2, 2)
    # Nothing else can be chosen.
    assert Table(["Hill Giant"], [name]).options(T.Cast, name) == []


# ---- As many as are said ----


def test_all_that_was_revealed_goes() -> None:
    """Mind Funeral, and Mirko Vosk, whose "those cards" are all of them too."""
    top = ["Runeclaw Bear", "Forest", "Swamp", "Hill Giant", "Mountain", "Plains", "Gray Ogre"]
    for i, text in enumerate(
        (
            "Target opponent reveals cards from the top of their library until four land cards are "
            "revealed. That player puts all cards revealed this way into their graveyard.",
            "Target opponent reveals cards from the top of their library until they reveal four "
            "land cards, then puts those cards into their graveyard.",
        )
    ):
        name = new(f"Test Funeral {i}", text)
        t = Known([], [name], their_top=top)
        t.cast(name, OPPONENT)
        gone = sorted(c.name for c in t.cards("graveyard", 1))
        assert gone == sorted(top[:-1]) and t.size_of(1) == len(REST) + 1


def test_as_many_as_x() -> None:
    """Mind Grind: until there are X land cards."""
    name = new(
        "Test Grind",
        "Each opponent reveals cards from the top of their library until they reveal X land cards, "
        "then puts all cards revealed this way into their graveyard. X can't be 0.",
        mana_cost="{X}",
    )
    t = Known([], [name], their_top=["Forest", "Hill Giant", "Swamp", "Gray Ogre"])
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    while (d := t.game.decision) and d.reason != "Priority":
        if isinstance(d.kind, T.AskNumber):
            assert d.kind.min == 1
            t.game.submit(T.Number(2))
        else:
            t.answer([], True, False)
    t.settle()
    gone = sorted(c.name for c in t.cards("graveyard", 1))
    assert gone == ["Forest", "Hill Giant", "Swamp"] and t.size_of(1) == len(REST) + 1


def test_the_nonland_cards_and_the_rest() -> None:
    """Fathom Trawl."""
    name = new(
        "Test Trawl",
        "Reveal cards from the top of your library until you reveal three nonland cards. Put the "
        "nonland cards revealed this way into your hand, then put the rest of the revealed cards on "
        "the bottom of your library in any order.",
    )
    found = ["Hill Giant", "Gray Ogre", "Runeclaw Bear"]
    t = Known(["Hill Giant", "Forest", "Gray Ogre", "Runeclaw Bear", "Air Elemental"], [name])
    t.cast(name)
    assert t.names("hand") == sorted(found) and t.size_of() == len(REST) + 2


# ---- With an ability by its word ----


def test_a_card_with_cycling() -> None:
    """Sacred Excavation: typecycling is cycling too. [CR 702.29e]"""
    name = new(
        "Test Excavation",
        "Return up to two target cards with cycling from your graveyard to your hand.",
    )
    one = new("Test Cycler", "Cycling {2}", "Creature — Goblin")
    two = new("Test Typecycler", "Basic landcycling {2}", "Creature — Goblin")
    t = Table([], [name], graveyard=[one, "Hill Giant", two])
    t.cast(name, one, two)
    assert t.names("hand") == sorted([one, two]) and "Hill Giant" in t.names("graveyard")


# ---- Enchanted creature ----


@pytest.mark.parametrize("tapped", [False, True])
def test_the_enchanted_creature_is_tapped(tapped: bool) -> None:
    """Narcolepsy: "it" is the creature, not the Aura."""
    name = new(
        "Test Narcolepsy",
        "Enchant creature\nAt the beginning of each upkeep, if enchanted creature is untapped, tap "
        "it.",
        "Enchantment — Aura",
    )
    t = Table([], [name], ["Hill Giant"])
    t.cast(name, "Hill Giant")
    assert not t.the("Hill Giant").tapped
    if tapped:
        t.to("PostcombatMain")
        assert not t.the("Hill Giant").tapped
    t.to("Upkeep")
    assert t.the("Hill Giant").tapped and not t.the(name).tapped


def test_the_enchanted_creature_and_the_aura() -> None:
    """Disappear."""
    name = new(
        "Test Disappear",
        "Enchant creature\n{0}: Return enchanted creature and this Aura to their owners' hands.",
        "Enchantment — Aura",
    )
    t = Table([], [name], ["Hill Giant"])
    t.cast(name, "Hill Giant")
    t.activate(name)
    assert t.names("hand") == [name] and t.names("hand", 1) == ["Hill Giant"]


def test_destroys_both() -> None:
    """Loyal Sentry."""
    name = new(
        "Test Sentry",
        "When this creature blocks a creature, destroy that creature and this creature.",
        "Creature — Knight",
    )
    t = Table(["Air Elemental", "Gray Ogre"], theirs=[name])
    until(t, "Attackers")
    t.game.submit(T.Attack({t.the(n).id: OPPONENT for n in ("Air Elemental", "Gray Ogre")}))
    until(t, "Blockers")
    t.game.submit(block(t, {name: "Gray Ogre"}))
    t.settle()
    assert t.names() == ["Air Elemental"] and t.names(player=1) == []


@pytest.mark.parametrize(
    "text",
    [
        "Target player reveals a number of cards from their hand. You choose one of them. That "
        "player discards that card.",
        "Return ~ and another target creature on top of their owners' libraries, then those "
        "players shuffle.",
        "Put ~ and target creature on top of their owners' libraries.",
    ],
)
def test_not_understood(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card({"name": "Test", "layout": "normal", "mana_cost": "{1}", "power": "1",
                     "toughness": "1", "type_line": "Creature — Goblin",
                     "oracle_text": "{T}: " + text})  # fmt: skip
