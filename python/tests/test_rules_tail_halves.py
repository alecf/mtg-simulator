"""Half of something, cards that do something while they are suspended, and one of those that did
something at the same time.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_library import OPPONENT, Table
from test_rules_named_again import PARSER, new

import mtg_sim.types as T
from mtg_cards import Refused

# ---- Half ----


@pytest.mark.parametrize(("way", "left"), [("down", 2), ("up", 1)])
def test_half_the_creatures(way: str, left: int) -> None:
    """Three creatures: one goes or two, and none of the lands."""
    name = new(
        f"Test Half {way}",
        f"Target player sacrifices half the creatures they control of their choice, rounded {way}.",
    )
    t = Table(["Hill Giant"], [name], ["Runeclaw Bear", "Gray Ogre", "Air Elemental"])
    t.cast(name, OPPONENT)
    assert len(t.names(player=1)) == left and t.names() == ["Hill Giant"]


def test_half_of_each_players_own() -> None:
    """Zodiark: four and one, so two and none."""
    name = new(
        "Test Zodiark",
        "When this creature enters, each player sacrifices half the non-Goblin creatures they "
        "control of their choice, rounded down.",
        "Creature — Goblin",
    )
    mine = ["Hill Giant", "Gray Ogre", "Runeclaw Bear", "Air Elemental"]
    t = Table(mine, [name], ["Hill Giant"])
    t.cast(name)
    assert len(t.names()) == 3 and name in t.names() and t.names(player=1) == ["Hill Giant"]


@pytest.mark.parametrize(("cards", "left"), [(0, 0), (1, 1), (5, 3)])
def test_half_a_hand(cards: int, left: int) -> None:
    name = new(
        "Test Half Hand", "Target opponent discards half the cards in their hand, rounded down."
    )
    t = Table([], [name], their_hand=["Hill Giant"] * cards)
    t.cast(name, OPPONENT)
    assert len(t.names("hand", 1)) == left and len(t.names("graveyard", 1)) == cards - left


def test_half_a_library() -> None:
    name = new("Test Traumatize", "Target player mills half their library, rounded down.")
    t = Table([], [name])
    before = t.game.observe(0).players[1].library_size
    t.cast(name, OPPONENT)
    after = t.game.observe(0).players[1].library_size
    assert after == before - before // 2 and t.drawn() == 0


# ---- The sacrificed creature ----


def test_half_the_power_of_what_was_sacrificed() -> None:
    """Freyalise Supplicant: a red or white creature with power 3 is 1 damage."""
    name = new(
        "Test Supplicant",
        "{0}, Sacrifice a red or white creature: This creature deals damage to any target equal to "
        "half the sacrificed creature's power, rounded down.",
        "Creature — Goblin",
    )
    t = Table([name, "Hill Giant", "Runeclaw Bear"])
    t.activate(name, OPPONENT)
    assert t.life() == (20, 19) and t.names() == sorted(["Runeclaw Bear", name])
    assert Table([name, "Runeclaw Bear"]).options(T.Activate, name) == []


def test_the_enchanted_creature_was_sacrificed() -> None:
    """Bloodfire Infusion: its power as it was last there, and it isn't dealt anything itself."""
    name = new(
        "Test Infusion",
        "Enchant creature you control\n{0}, Sacrifice enchanted creature: This Aura deals damage "
        "equal to the sacrificed creature's power to each creature.",
        "Enchantment — Aura",
    )
    t = Table(["Hill Giant"], [name], ["Air Elemental", "Runeclaw Bear"])
    t.cast(name, "Hill Giant")
    t.activate(name)
    assert t.names() == [] and t.names(player=1) == ["Air Elemental"]


def test_discards_as_many_as_its_power() -> None:
    """Tormented Thoughts."""
    name = new(
        "Test Tormented",
        "As an additional cost to cast this spell, sacrifice a creature.\nTarget player discards a "
        "number of cards equal to the sacrificed creature's power.",
    )
    t = Table(["Runeclaw Bear"], [name], their_hand=["Hill Giant"] * 3)
    t.cast(name, OPPONENT)
    assert t.names("hand", 1) == ["Hill Giant"] and t.names() == []


# ---- Suspended ----


GARGADON = (
    "Suspend 2—{R}\nSacrifice an artifact, creature, or land: Remove a time counter from this "
    "card. Activate only if this card is suspended."
)


def in_exile(t: Table, name: str) -> list[int]:
    """What can be activated of a card in exile."""
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    ids = {c.id for c in t.cards("exile") if c.name == name}
    return [
        i for i, o in enumerate(d.kind.options) if isinstance(o, T.Activate) and o.source in ids
    ]


def time_left(t: Table, name: str) -> Any:
    [card] = [c for c in t.cards("exile") if c.name == name]
    return dict(card.counters).get("time", 0)


def test_only_while_it_is_suspended() -> None:
    """Greater Gargadon: as the last counter is removed, it is cast. [CR 702.62a]"""
    name = new("Test Gargadon", GARGADON, "Creature — Goblin", mana_cost="{9}{R}")
    t = Table(["Hill Giant", "Runeclaw Bear"], [name])
    assert t.options(T.Activate, name) == []
    t.do(T.SpecialAction, name)
    assert time_left(t, name) == 2 and t.names() == ["Hill Giant", "Runeclaw Bear"]
    t.game.submit(T.Choose(in_exile(t, name)[0]))
    t.settle("Hill Giant")
    assert time_left(t, name) == 1 and t.names() == ["Runeclaw Bear"]
    t.game.submit(T.Choose(in_exile(t, name)[0]))
    t.settle("Runeclaw Bear")
    assert t.names() == [name] and t.options(T.Activate, name) == []


@pytest.mark.parametrize(("suspended", "left"), [(True, 3), (False, None)])
def test_each_opponents_spell(suspended: bool, left: int | None) -> None:
    """Deep-Sea Kraken: not for your spells, and not while it is in your hand."""
    name = new(
        f"Test Kraken {suspended}",
        "Suspend 4—{U}\nWhenever an opponent casts a spell, if this card is suspended, remove a "
        "time counter from it.",
        "Creature — Goblin",
        mana_cost="{9}{U}",
    )
    t = Table([], [name, "Giant Growth"], ["Hill Giant"], their_hand=["Giant Growth"])
    if suspended:
        t.do(T.SpecialAction, name)
    t.cast("Giant Growth", "Hill Giant")
    assert not suspended or time_left(t, name) == 4
    t.game.submit(T.Choose(0))  # Now the opponent can do something.
    t.cast("Giant Growth", "Hill Giant")
    if suspended:
        assert time_left(t, name) == left
    else:
        assert t.cards("exile") == [] and name in t.names("hand")


# ---- One of them ----


def test_one_of_those_that_dealt_damage() -> None:
    """Not a creature that stayed at home, and without a target."""
    name = new(
        "Test Fury",
        "Whenever one or more creatures you control deal combat damage to a player, you may "
        "sacrifice one of them. If you do, draw a card.",
        "Enchantment",
    )
    t = Table([name, "Hill Giant", "Gray Ogre", "Runeclaw Bear"])
    before = t.drawn()
    t.attack("Hill Giant", "Gray Ogre", picks=["Gray Ogre"])
    assert t.names() == sorted([name, "Hill Giant", "Runeclaw Bear"]) and t.drawn() == before + 1


def test_one_of_those_goes_back() -> None:
    name = new(
        "Test Shadow",
        "Whenever one or more creatures you control deal combat damage to a player, return one of "
        "them to its owner's hand.",
        "Enchantment",
    )
    t = Table([name, "Hill Giant", "Gray Ogre", "Runeclaw Bear"])
    t.attack("Hill Giant", "Gray Ogre", picks=["Hill Giant"])
    assert t.names("hand") == ["Hill Giant"]


def test_one_of_the_dead_comes_back() -> None:
    """Rinoa: only one of those that died now, not what was in the graveyard before."""
    name = new(
        "Test Rinoa",
        "Whenever one or more creatures you control die, you may return one of them to the "
        "battlefield tapped under its owner's control with a flying counter on it.",
        "Enchantment",
    )
    wrath = new("Test Wrath", "Destroy all creatures.")
    t = Table(
        [name, "Hill Giant", "Gray Ogre"], [wrath], ["Runeclaw Bear"], graveyard=["Air Elemental"]
    )
    t.cast(wrath, "Gray Ogre")
    assert t.names() == sorted([name, "Gray Ogre"]) and t.the("Gray Ogre").tapped
    assert t.names("graveyard") == sorted(["Air Elemental", "Hill Giant", wrath])
    assert dict(t.the("Gray Ogre").counters) == {"flying": 1}


def test_all_that_attack_and_no_others() -> None:
    """Angelic Guardian."""
    name = new(
        "Test Guardian",
        "Whenever one or more creatures you control attack, they get +2/+0 until end of turn.",
        "Enchantment",
    )
    t = Table([name, "Hill Giant", "Runeclaw Bear", "Gray Ogre"])
    t.attack("Hill Giant", "Runeclaw Bear")
    assert t.life() == (20, 20 - 5 - 4)
    assert t.size("Hill Giant") == (5, 3) and t.size("Gray Ogre") == (2, 2)


@pytest.mark.parametrize(
    "text",
    [
        "Whenever one or more creatures you control enter, destroy target creature. Tap them.",
        "Whenever one or more creatures you control enter, tap it.",
        "Return one of them to its owner's hand.",
        "{T}: Remove a time counter from this card.",
        # It isn't said that this can be suspended.
        "Whenever an opponent casts a spell, if this card is suspended, draw a card.",
        # Which of the two is "the sacrificed creature"?
        "{T}, Sacrifice an artifact or creature: Draw cards equal to the sacrificed creature's power.",
    ],
)
def test_not_understood(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card({"name": "Test", "layout": "normal", "mana_cost": "{1}", "power": "1",
                     "toughness": "1", "type_line": "Creature — Goblin",
                     "oracle_text": text})  # fmt: skip
