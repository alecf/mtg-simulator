"""Sentences of well-known cards: several targets and kinds at once, what may not be cast for a time,
numbers that are settled once, counters of what has left, and what each player keeps.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import Table
from test_rules_choices import Chooser
from test_rules_permanents_and_tokens import PARSER, card, meaning, new

from mtg_cards import Refused
from mtg_sim import types as T

PURGE = "Destroy up to one target artifact, up to one target creature, and up to one target land."
KILL = "Destroy target creature."


# ---- One of each kind ----


def test_one_of_each_kind() -> None:
    name = new("Known Purge", PURGE)
    t = Table(
        hand=[name], theirs=["Darksteel Ingot", "Ornithopter", "Hill Giant", "Drifting Meadow"]
    )
    t.cast(name, "Ornithopter", "Hill Giant", "Drifting Meadow")
    assert t.names(player=1) == ["Darksteel Ingot"]


def test_none_of_some_kinds() -> None:
    name = new("Known Purge", PURGE)
    t = Table(hand=[name], theirs=["Hill Giant"])
    t.cast(name, "Hill Giant")
    assert t.names(player=1) == []


def test_each_of_two_deals_its_own_damage() -> None:
    """[CR 120.1] 3 and 2 are enough for 5 toughness, and what isn't a creature of yours can't help."""
    name = new("Known Ambush", "Two target creatures you control each deal damage equal to their power to target "
               "creature.")  # fmt: skip
    t = Table(["Hill Giant", "Runeclaw Bear"], [name], ["Fire Elemental"])  # A 5/4.
    t.cast(name, "Hill Giant", "Runeclaw Bear", "Fire Elemental")
    assert (t.names(), t.names(player=1)) == (["Hill Giant", "Runeclaw Bear"], [])


# ---- For a time ----


def test_not_the_same_again() -> None:
    """Its owner, on their next turn as well; another creature can be cast."""
    name = new("Known Mage", "Return target creature to its owner's hand. That creature's owner can't cast "
               "spells with the same name as that creature until your next turn.")  # fmt: skip
    t = Table(hand=[name], theirs=["Runeclaw Bear"], their_hand=["Hill Giant"])
    t.cast(name, "Runeclaw Bear")
    t.to("Upkeep")
    t.to("PrecombatMain")
    assert (t.options(T.Cast, "Runeclaw Bear"), len(t.options(T.Cast, "Hill Giant"))) == ([], 1)


def test_lord_until_the_counter_is_gone() -> None:
    name = new("Known Grip", "Put a slime counter on target creature. Gain control of that creature for as "
               "long as it has a slime counter on it.")  # fmt: skip
    off = new("Known Wash", "Remove all counters from target creature.")
    t = Table(hand=[name, off], theirs=["Hill Giant"])
    t.cast(name, "Hill Giant")
    assert (t.names(), t.names(player=1)) == (["Hill Giant"], [])
    t.cast(off, "Hill Giant")
    assert (t.names(), t.names(player=1)) == ([], ["Hill Giant"])


# ---- Numbers that are settled once ----


def test_x_is_what_it_was() -> None:
    """The cards that are drawn don't make it more. [CR 608.2h]"""
    name = new(
        "Known Tide", "Draw X cards, where X is the number of cards in your hand. You gain X life."
    )
    t = Table(hand=[name, "Hill Giant", "Runeclaw Bear"])
    t.cast(name)
    assert (t.drawn(), t.life()[0]) == (2, 22)


def test_if_x_is_enough() -> None:
    """The creatures that have died by then count too, since X was settled before."""
    text = ("All creatures get -X/-X until end of turn, where X is the number of creatures on the battlefield. "
            "If X is three or more, draw a card.")  # fmt: skip
    name = new("Known Praxis", text)
    t = Table(["Runeclaw Bear"], [name], ["Hill Giant", "Runeclaw Bear"])
    t.cast(name)
    assert (t.names(), t.names(player=1), t.drawn()) == ([], [], 1)
    t = Table(["Runeclaw Bear"], [name], ["Hill Giant"])
    t.cast(name)
    assert (t.names(), t.size("Hill Giant"), t.drawn()) == ([], (1, 1), 0)


def test_the_difference_is_never_less_than_nothing() -> None:
    said = PARSER.card(card("Draw X cards, where X is the difference between your life total and your starting "
                            "life total.", "Sorcery"))  # fmt: skip
    assert "If(cond: Compare(Life(You), Ge" in said


# ---- Damage ----


def test_opponents_and_what_they_control() -> None:
    name = new("Known Whirl", "When this creature enters, it deals 1 damage to each opponent and each creature "
               "and planeswalker they control.", "Creature — Goblin")  # fmt: skip
    t = Table(["Ornithopter"], [name], ["Grizzly Bears", "Llanowar Elves"])
    t.cast(name)
    assert (t.life(), t.names(player=1)) == ((20, 19), ["Grizzly Bears"])
    assert t.names() == sorted(["Ornithopter", name])


def test_each_hits_its_controller() -> None:
    name = new("Known Charm", "Each creature deals 1 damage to its controller.")
    t = Table(["Hill Giant"], [name], ["Grizzly Bears", "Llanowar Elves"])
    t.cast(name)
    assert t.life() == (19, 18)


def test_as_many_as_that_opponent_controls() -> None:
    name = new(
        "Known Toll", "Each opponent loses life equal to the number of creatures they control."
    )
    t = Table(["Hill Giant"], [name], ["Grizzly Bears", "Llanowar Elves"])
    t.cast(name)
    assert t.life() == (20, 18)
    t = Table(["Hill Giant"], [name])
    t.cast(name)
    assert t.life() == (20, 20)


# ---- Counters ----


def test_its_counters_go_on() -> None:
    """As many of each kind; and there is no target if it had none. [CR 122.8]"""
    keep = new("Known Heir", "Whenever a creature you control dies, if it had counters on it, put those counters "
               "on target creature you control.", "Enchantment")  # fmt: skip
    grow = new("Known Two Counters", "Put two +1/+1 counters on target creature.")
    kill = new("Known Murder", KILL)
    t = Table([keep, "Hill Giant", "Ornithopter"], [grow, kill])
    t.cast(grow, "Hill Giant")
    t.cast(kill, "Hill Giant", "Ornithopter")
    assert t.size("Ornithopter") == (2, 4)
    t = Table([keep, "Hill Giant", "Ornithopter"], [kill])
    t.cast(kill, "Hill Giant")
    assert t.size("Ornithopter") == (0, 2)


def test_an_opponent_loses_all_counters() -> None:
    give = new("Known Rads", "Each player gets three rad counters.")
    name = new("Known Clean", "Each opponent loses all counters.")
    t = Table(hand=[give, name])
    t.cast(give)
    t.cast(name)
    mine, theirs = t.game.observe(0).players
    assert (dict(mine.counters), dict(theirs.counters)) == ({"rad": 3}, {})


# ---- What each player keeps ----


def test_total_power_four_or_less() -> None:
    name = new("Known Strong", "Each player chooses any number of creatures they control with total power 4 or "
               "less, then sacrifices all other creatures they control.")  # fmt: skip
    t = Table(["Hill Giant", "Runeclaw Bear", "Llanowar Elves"], [name], ["Fire Elemental"])
    t.cast(name, "Hill Giant", "Llanowar Elves")
    assert (t.names(), t.names(player=1)) == (["Hill Giant", "Llanowar Elves"], [])


def test_half_of_them() -> None:
    """[CR 107.1a]"""
    name = new(
        "Known Pox",
        "Each player sacrifices half the creatures they control of their choice, rounded up.",
    )
    t = Table(["Hill Giant", "Runeclaw Bear", "Llanowar Elves"], [name], ["Fire Elemental"])
    t.cast(name, "Hill Giant", "Runeclaw Bear")
    assert (t.names(), t.names(player=1)) == (["Llanowar Elves"], [])


def test_the_dead_and_the_living() -> None:
    name = new("Known Swap", "Each player exiles all creature cards from their graveyard, then sacrifices all "
               "creatures they control, then puts all cards they exiled this way onto the battlefield.")  # fmt: skip
    t = Table(
        ["Hill Giant"], [name], ["Fire Elemental"], graveyard=["Runeclaw Bear", "Darksteel Ingot"]
    )
    t.cast(name)
    assert (t.names(), t.names(player=1)) == (["Runeclaw Bear"], [])
    assert t.names("graveyard") == sorted(["Darksteel Ingot", "Hill Giant", name])


def test_one_for_the_other() -> None:
    text = ("{T}: Choose target artifact a player controls and target artifact card in that player's graveyard. "
            "If both targets are still legal as this ability resolves, that player simultaneously sacrifices the "
            "artifact and returns the artifact card to the battlefield.")  # fmt: skip
    name = new("Known Welder", text, "Artifact")
    t = Chooser([name, "Ornithopter"], graveyard=["Darksteel Ingot"])
    t.activate(name, "Ornithopter", "Darksteel Ingot")
    assert (t.names(), t.names("graveyard")) == (sorted([name, "Darksteel Ingot"]), ["Ornithopter"])


def test_all_of_them_become_spirits() -> None:
    name = new("Known Souls", "Return all creature cards from your graveyard to the battlefield. Each of them is "
               "a 1/1 Spirit with flying in addition to its other types.")  # fmt: skip
    t = Table(["Fire Elemental"], [name], graveyard=["Hill Giant", "Runeclaw Bear"])
    t.cast(name)
    assert (t.size("Hill Giant"), t.size("Runeclaw Bear")) == ((1, 1), (1, 1))
    assert "Flying" in t.keywords("Hill Giant")
    assert (t.size("Fire Elemental"), t.keywords("Fire Elemental")) == ((5, 4), set())


# ---- Whichever one ----


def test_untap_one_of_yours() -> None:
    """It isn't a target. [CR 115.10]"""
    said = meaning("Untap a creature you control.")
    assert "targets" not in said
    assert "Untap(Slot(" in said


def test_only_if_none_is_stronger() -> None:
    name = new("Known Champion", "Destroy target creature if no other creature has greater power.")
    t = Table(["Hill Giant"], [name], ["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names(player=1) == ["Runeclaw Bear"]
    t = Table(["Hill Giant"], [name], ["Runeclaw Bear"])
    t.cast(name, "Hill Giant")
    assert t.names() == []


# ---- What has to be refused ----


@pytest.mark.parametrize(
    "text, types",
    [
        # Which spell?
        ("Whenever this creature attacks, copy that spell. The copy targets this creature.", "Creature — Bear"),
        # Nothing has said which permanent or player.
        ("When this creature enters, it deals 2 damage to that permanent or player.", "Creature — Bear"),
        # Counters of several things that left together.
        ("Whenever one or more creatures you control die, put those counters on target creature you control.",
         "Enchantment"),
        # Nobody is enchanted or attacked.
        ("When this enchantment enters, draw a card. Each opponent attacking that player does the same.",
         "Enchantment"),
        # Which creature?
        ("Whenever this creature attacks, the creature gets +1/+0 until end of turn.", "Creature — Bear"),
    ],
)  # fmt: skip
def test_not_clear_enough(text: str, types: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))
