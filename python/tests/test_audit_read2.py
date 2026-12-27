"""What was wrong in definitions that the parser made, read against their text (second part).

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_keywords_given import card, new
from test_library import OPPONENT, Table

from mtg_cards import Parser, Refused
from mtg_sim import types as T

PARSER = Parser(["Bear", "Dragon", "Goblin", "Siege", "Wall"])
ENCHANTMENT = "Enchantment"


def fight(t: Table, attacks: dict[str, Any], blocks: dict[str, str]) -> None:
    """A combat in which these attack this, and the opponent blocks like this."""
    done = False
    while not (done and t.game.observe(0).step == "PostcombatMain"):
        d = t.game.decision
        assert d
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the(n).id: whom for n, whom in attacks.items()}))
            done = True
        elif d.reason == "Blockers":
            t.game.submit(T.Block({t.the(b).id: (t.the(a).id,) for b, a in blocks.items()}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)


# ---- Dealt damage by several sources at once ----


def test_each_that_is_dealt_damage_is_dealt_it_once() -> None:
    """[CR 603.2c]"""
    text = "Whenever a creature you control is dealt damage, draw a card."
    assert "together: true" in PARSER.card(card(text, ENCHANTMENT))
    # By a single source: what each of them deals counts for itself.
    text = "Whenever an opponent is dealt 3 or more damage by a single source, draw a card."
    assert "together: true" not in PARSER.card(card(text, ENCHANTMENT))


def test_two_blockers_deal_damage_once() -> None:
    """[CR 603.2c]"""
    rite = new(
        "Test Rite",
        "Whenever a creature you control is dealt damage, put a +1/+1 counter on it.",
        ENCHANTMENT,
    )
    slab = new("Test Slab", "Vigilance", power="0", toughness="9")
    other = new("Test Block", "Vigilance", power="0", toughness="9")
    theirs = ["Runeclaw Bear", "Goblin Piker"]
    t = Table([rite, slab], theirs=theirs)
    fight(t, {slab: OPPONENT}, {"Runeclaw Bear": slab, "Goblin Piker": slab})
    assert t.the(slab).counters == {"+1/+1": 1}
    # Two creatures that are dealt damage are two events.
    t = Table([rite, slab, other], theirs=theirs)
    fight(t, {slab: OPPONENT, other: OPPONENT}, {"Runeclaw Bear": slab, "Goblin Piker": other})
    assert t.the(slab).counters == t.the(other).counters == {"+1/+1": 1}


def test_that_much_is_all_of_it() -> None:
    """[CR 603.2c]"""
    raptors = new(
        "Test Raptors",
        "Whenever a creature you control is dealt damage, you gain that much life.",
        ENCHANTMENT,
    )
    slab = new("Test Slab", "Vigilance", power="0", toughness="9")
    t = Table([raptors, slab], theirs=["Runeclaw Bear", "Goblin Piker"])
    fight(t, {slab: OPPONENT}, {"Runeclaw Bear": slab, "Goblin Piker": slab})
    assert t.life() == (24, 20)


# ---- What it is attacking ----


def test_a_battle_is_neither_player_nor_planeswalker() -> None:
    """[CR 508.1b]"""
    rider = new(
        "Test Rider",
        "Whenever this creature attacks, it deals 1 damage to the player or planeswalker it's "
        "attacking.",
        power="0",
    )
    t = Table([rider])
    fight(t, {rider: OPPONENT}, {})
    assert t.life() == (20, 19)
    t = Table([rider], ["Invasion of Belenon"])
    t.cast("Invasion of Belenon")
    siege = t.the("Invasion of Belenon")
    fight(t, {rider: siege.id}, {})
    assert t.the("Invasion of Belenon").counters == siege.counters == {"defense": 5}
    assert t.life() == (20, 20)


# ---- "They" and "this ability" ----


def test_only_who_drew_pays_more() -> None:
    """The spells of the player who drew cost more, not those that others cast in that turn."""
    text = (
        "At the beginning of each player's draw step, that player may draw an additional card. If "
        "they do, spells they cast this turn cost {2} more to cast."
    )
    master = new("Test Loremaster", text)

    def bolt(t: Table) -> int:
        before = sum(c.tapped for c in t.cards())
        t.cast("Lightning Bolt", OPPONENT)
        return sum(c.tapped for c in t.cards()) - before

    # In their turn, once they have passed.
    t = Table([master], ["Lightning Bolt"])
    t.to("Draw")
    assert t.drawn(1) == 2
    t.game.submit(T.Choose(0))
    assert bolt(t) == 1
    # In mine, after I have drawn, and after I haven't.
    for yes, mana in ((True, 3), (False, 1)):
        t = Table([master], ["Lightning Bolt"])
        t.to("Draw")
        t.to("PrecombatMain")
        t.to("Draw", yes=yes)
        assert bolt(t) == mana


def test_a_mana_ability_so_often() -> None:
    """The engine doesn't count how often those have been activated. [CR 605.1a]"""
    text = (
        "{1}: Add {B}. If this ability has been activated four or more times this turn, sacrifice "
        "this creature at the beginning of the next end step."
    )
    with pytest.raises(Refused):
        PARSER.card(card(text))
