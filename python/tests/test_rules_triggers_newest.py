"""Noncombat damage, copies, spells that counter spells, several players at once, how it was cast."""

import pytest
from test_keywords_given import meaning, new
from test_library import OPPONENT, Table
from test_rules_triggers import fight

from mtg_sim import types as T

BEAR = "Runeclaw Bear"


@pytest.fixture(autouse=True)
def spells() -> None:
    new("Test Ping", "Test Ping deals 2 damage to any target.", "Instant")
    new(
        "Test Copier",
        "When you next cast an instant or sorcery spell this turn, copy that spell.",
        "Sorcery",
    )


def test_noncombat_damage() -> None:
    """[CR 120.2]"""
    name = new(
        "Test Spitfire",
        "Whenever a source you control deals noncombat damage to an opponent, you gain that much life.",
        power="2",
        toughness="2",
    )
    t = Table([name], ["Test Ping"])
    t.cast("Test Ping", OPPONENT)
    assert t.life() == (22, 18)
    t = Table([name])
    fight(t, [name], [])
    assert t.life() == (20, 18)


def test_noncombat_damage_dealt_to() -> None:
    name = new("Test Smaug", "Whenever this creature is dealt noncombat damage, draw that many cards.",
               power="3", toughness="9")  # fmt: skip
    t = Table([name], ["Test Ping"])
    t.cast("Test Ping", name)
    assert t.drawn() == 2


def test_you_copy_a_spell() -> None:
    """[CR 707.10] A copy isn't cast."""
    name = new("Test Doctor", "Whenever you copy a spell, you gain 5 life.", "Enchantment")
    t = Table([name], ["Test Copier", "Test Ping"])
    t.cast("Test Copier")
    assert t.life()[0] == 20
    t.cast("Test Ping", OPPONENT)
    assert t.life() == (25, 16)


def test_mills_for_each_player() -> None:
    """[CR 603.2c] Once for each player, whatever number of cards it was."""
    name = new("Test Zellix", "Whenever a player mills one or more cards, you gain 1 life.", "Enchantment")  # fmt: skip
    new("Test All", "Each player mills three cards.", "Sorcery")
    t = Table([name], ["Test All"])
    t.cast("Test All")
    assert t.life()[0] == 22


def test_discards_for_each_player() -> None:
    name = new(
        "Test Tinybones",
        "Whenever a player discards one or more cards, you gain 1 life.",
        "Enchantment",
    )
    new("Test Hands", "Target player discards two cards.", "Sorcery")
    t = Table([name], ["Test Hands", BEAR, BEAR])
    t.cast("Test Hands", T.Player(0))
    assert t.life()[0] == 21


def test_a_spell_of_yours_counters_one() -> None:
    """[CR 701.6a]"""
    name = new("Test Mentor", "Whenever a spell or ability you control counters a spell, you gain 3 life.", "Enchantment")  # fmt: skip
    new("Test Counter", "Counter target spell.", "Instant")
    t = Table([name], ["Test Ping", "Test Counter"])
    t.game.submit(T.Choose(t.options(T.Cast, "Test Ping")[0]))
    aims = [OPPONENT]
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer(aims, True, False)
    t.cast("Test Counter", "Test Ping")
    assert t.life() == (23, 20)


def test_entered_from_a_graveyard() -> None:
    name = new(
        "Test Knight",
        "Whenever this creature or another creature you control enters, if that creature entered from a "
        "graveyard or you cast it from a graveyard, you gain 4 life.",
    )
    new(
        "Test Raise",
        "Return target creature card from your graveyard to the battlefield.",
        "Sorcery",
    )
    new("Test Back", "Flashback {1}", mana_cost="{1}")
    t = Table([name], ["Test Raise", BEAR], graveyard=["Goblin Piker"])
    t.cast(BEAR)
    assert t.life()[0] == 20
    t.cast("Test Raise", "Goblin Piker")
    assert t.life()[0] == 24


def test_the_second_spell_that_was_cast() -> None:
    name = new(
        "Test Cleric",
        "When this creature enters, if it was the second spell you cast this turn, you gain 4 life.",
    )
    t = Table(hand=[name])
    t.cast(name)
    assert t.life()[0] == 20
    t = Table(hand=[name, "Test Ping", BEAR])
    t.cast("Test Ping", OPPONENT)
    t.cast(name)
    assert t.life()[0] == 24
    t = Table(hand=[name, "Test Ping", "Test Ping"])
    t.cast("Test Ping", OPPONENT)
    t.cast("Test Ping", OPPONENT)
    t.cast(name)
    assert t.life()[0] == 20


def test_what_they_say() -> None:
    given = {
        "Whenever a spell or ability you control counters a spell, draw a card.": "Countered(what: [Spell], by: You)",
        "Whenever an opponent casts or copies an instant spell, they lose 1 life.": "AnyOf([Casts(who: Opponents, what: [Type(Instant)]), Copies(who: Opponents, what: [Type(Instant)])])",
        "When this creature enters, if it was the second spell you cast this turn, draw a card.": 'NotesAsCast(name: "which", only_if: Compare(HowOften(when: Casts(who: You)), Eq, N(1)))',
    }  # fmt: skip
    for text, part in given.items():
        assert part in meaning(text)


def test_lose_at_the_end_of_that_turn() -> None:
    """[CR 500.7] Not this turn, but the one after."""
    name = new(
        "Newest Fortune",
        "Take an extra turn after this one. At the beginning of that turn's end step, you lose the game.",
        "Instant",
    )
    t = Table([], [name])
    t.cast(name)
    t.to("End")
    t.to("PostcombatMain")
    assert t.life() == (20, 20) and t.game.observe(0).active == 0
    for _ in range(20):
        if t.game.decision is None:
            break
        t.game.submit(T.Choose(0))
    assert t.game.outcome and t.game.outcome.winner == 1


def test_another_combat_with_all_untapped() -> None:
    name = new(
        "Newest Fury",
        "Landfall — Whenever a land you control enters, if it's your main phase, there's an additional combat phase after "
        "this phase. At the beginning of that combat, untap all creatures you control.",
        "Creature — Bear",
        power="2",
        toughness="2",
    )
    t = Table([name], ["Forest"])
    t.attack(name)
    t.land("Forest")
    assert t.the(name).tapped
    t.to("BeginCombat")
    assert not t.the(name).tapped
