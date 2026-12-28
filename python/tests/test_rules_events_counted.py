"""Events and conditions that are counted: each counter, the most of them, turns taken."""

import pytest
from test_keywords_given import new
from test_library import OPPONENT, Table
from test_rules_triggers import fight

from mtg_sim import types as T

BEAR, GOBLIN, GIANT = "Runeclaw Bear", "Goblin Piker", "Hill Giant"


def test_each_counter() -> None:
    """[CR 603.2c]"""
    each = new(
        "Test Each",
        "Whenever a +1/+1 counter is put on a creature you control, you gain 1 life.",
        "Enchantment",
    )
    new("Test Growth", "Put three +1/+1 counters on target creature.", "Sorcery")
    t = Table([each, BEAR], ["Test Growth"], [GIANT])
    t.cast("Test Growth", BEAR)
    assert t.life()[0] == 23
    t = Table([each, BEAR], ["Test Growth"], [GIANT])
    t.cast("Test Growth", GIANT)
    assert t.life()[0] == 20


def test_counters_removed() -> None:
    name = new(
        "Test Loser",
        "This creature enters with three +1/+1 counters on it.\nWhenever one or more +1/+1 counters are "
        "removed from this creature, you gain that much life.\nRemove two +1/+1 counters from this "
        "creature: Draw a card.",
    )
    t = Table(hand=[name])
    t.cast(name)
    assert t.life()[0] == 20
    t.activate(name)
    assert t.life()[0] == 22 and t.drawn() == 1


def test_but_the_first_one() -> None:
    """[CR 504.1]"""
    name = new(
        "Test Sheoldred",
        "Whenever an opponent draws a card except the first one they draw in each of their draw steps, "
        "you gain 1 life.",
        "Enchantment",
    )
    new("Test Gift", "Target player draws two cards.", "Sorcery")
    t = Table([name], ["Test Gift"], step="PostcombatMain")
    t.cast("Test Gift", OPPONENT)
    assert t.life()[0] == 22
    t.to("Draw")
    t.to("PrecombatMain")
    assert t.life()[0] == 22


def test_until_your_next_turn() -> None:
    """Their attack is still in it, but not one in the turn after yours began. [CR 603.7c]"""
    new(
        "Test Ambush",
        "Until your next turn, whenever a creature attacks, you gain 1 life.",
        "Sorcery",
    )
    t = Table([BEAR], ["Test Ambush"])
    t.cast("Test Ambush")
    t.attack(BEAR)
    assert t.life()[0] == 21
    t.to("Upkeep")
    t.to("End")
    t.to("Upkeep")
    t.attack(BEAR)
    assert t.life()[0] == 21


# [CR 120.3a]
def test_one_opponent_lost_so_much() -> None:
    name = new(
        "Test Spy",
        "At the beginning of your end step, if an opponent lost 3 or more life this turn, draw a card.",
    )
    for attacker, drawn in ((GIANT, 1), (BEAR, 0)):
        t = Table([name, attacker])
        t.attack(attacker)
        t.to("End")
        assert t.drawn() == drawn


def test_the_same_name() -> None:
    name = new(
        "Test Choir",
        "This creature gets +3/+3 as long as you control three or more creatures with the same name.",
    )
    assert Table([name, BEAR, BEAR, GOBLIN], theirs=[BEAR]).size(name) == (2, 2)
    assert Table([name, BEAR, BEAR, BEAR]).size(name) == (5, 5)


def test_mana_values() -> None:
    name = new(
        "Test Infiltrator",
        "As long as there are three or more mana values among cards in your graveyard, this creature "
        "gets +2/+2.",
    )
    assert Table([name], graveyard=[BEAR, GOBLIN, GIANT]).size(name) == (2, 2)
    assert Table([name], graveyard=[BEAR, "Shock", GIANT]).size(name) == (4, 4)


@pytest.mark.parametrize(("grown", "drawn"), [(True, 1), (False, 0)])
def test_stronger_than_its_base_power(grown: bool, drawn: int) -> None:
    """[CR 208.4b]"""
    name = new(
        "Test Baird",
        "At the beginning of your end step, if you control a creature with power greater than its base "
        "power, draw a card.",
        "Enchantment",
    )
    new("Test Push", "Put a +1/+1 counter on target creature.", "Sorcery")
    t = Table([name, BEAR], ["Test Push"])
    if grown:
        t.cast("Test Push", BEAR)
    t.to("End")
    assert t.drawn() == drawn


def test_who_has_the_most() -> None:
    name = new(
        "Test Crown",
        "At the beginning of your end step, if a player controls more creatures than each other player, "
        "draw a card.",
        "Enchantment",
    )
    for mine, theirs, drawn in (([BEAR], [BEAR], 0), ([BEAR, GOBLIN], [BEAR], 1), ([], [BEAR], 1)):
        t = Table([name, *mine], theirs=theirs)
        t.to("End")
        assert t.drawn() == drawn


def test_this_combat() -> None:
    new(
        "Test Rush",
        "Whenever a creature you control becomes blocked this combat, you gain 1 life.",
        "Instant",
    )
    t = Table([BEAR], ["Test Rush"], [GIANT])
    t.to("BeginCombat")
    t.cast("Test Rush")
    fight(t, [BEAR], [(GIANT, BEAR)])
    assert t.life()[0] == 21


def test_those_that_attack_one_of_them() -> None:
    """All of those, and nobody else. [CR 508.3d]"""
    new(
        "Test Curse Breaker",
        "Until your next turn, whenever one or more creatures attack one of your opponents, those "
        "creatures get +2/+2 until end of turn.",
        "Sorcery",
    )
    t = Table([BEAR, GOBLIN, GIANT], ["Test Curse Breaker"])
    t.cast("Test Curse Breaker")
    t.attack(BEAR, GOBLIN)
    assert t.life()[1] == 20 - 4 - 4
    assert t.size(BEAR) == (4, 4) and t.size(GIANT) == (3, 3)


def test_until_they_attack_in_their_turn() -> None:
    new(
        "Test Unseen",
        "Until your next turn, whenever a creature deals combat damage to you, destroy that creature.",
        "Sorcery",
    )
    t = Table([], ["Test Unseen"], [BEAR])
    t.cast("Test Unseen")
    for _ in range(400):
        d = t.game.decision
        assert d
        view = t.game.observe(0)
        if view.active == 1 and view.step == "PostcombatMain":
            break
        if d.reason == "Attackers" and view.active == 1:
            t.game.submit(T.Attack({t.the(BEAR).id: T.Player(0)}))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert t.life()[0] == 18 and t.names(player=1) == []


def test_whoever_puts_it_there() -> None:
    name = new(
        "Wanted Burden",
        "Whenever a player puts a nontoken creature onto the battlefield, that player loses 1 life.",
        "Enchantment",
    )
    t = Table([name], ["Runeclaw Bear"])
    t.cast("Runeclaw Bear")
    assert t.life() == (19, 20)


def test_that_player_returns_one() -> None:
    name = new(
        "Wanted Overburden",
        "Whenever a player puts a nontoken creature onto the battlefield, that player returns a land they control to its "
        "owner's hand.",
        "Enchantment",
    )
    t = Table([name], ["Runeclaw Bear"])
    lands = len(t.cards())
    t.cast("Runeclaw Bear")
    assert len(t.cards()) == lands and len(t.cards("hand")) == 1
