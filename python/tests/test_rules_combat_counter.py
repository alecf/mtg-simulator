"""Counterspells of all kinds, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from combat_texts import meaning, new, refused
from test_library import OPPONENT, Table

from mtg_sim import types as T

SPELL = "Instant"
INSTEAD = " If that spell is countered this way, exile it instead of putting it into its owner's graveyard."


# ---- From a sentence to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Counter target spell unless its controller pays {3}." + INSTEAD,
            "Spell(targets: [(what: [In(Stack), Spell])], effects: [MayPay(who: "
            'Controller(Target(0)), cost: [Mana("{3}")], or_else: [CounterTo(what: Target(0), '
            "to: Exile)])])",
        ),
        (
            "Counter target spell unless its controller pays {2} plus an additional {1} for each "
            "Elf you control.",
            'cost: [Generic(Sum([N(2), Count(All([Subtype("Elf"), ControlledBy(You)]))]))]',
        ),
        (
            "Counter target activated ability, triggered ability, or legendary spell.",
            "(what: [In(Stack), OneOf([ActivatedAbility, TriggeredAbility, AllOf([Spell, "
            "Supertype(Legendary)])])])",
        ),
        (
            "Counter target spell that targets a creature you control.",
            "Targets([AllOf([In(Battlefield), Type(Creature), ControlledBy(You)])])",
        ),
        (
            "For each spell and ability your opponents control, counter it unless its controller "
            "pays {4}.",
            "ForEach(what: All([In(Stack), ControlledBy(Opponents)])",
        ),
    ],
)
def test_counters(text: str, expected: str) -> None:
    assert expected in meaning(text, SPELL)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Creature spells you control can't be countered.",
            "Cant(what: BeCountered([In(Stack), Spell, Type(Creature), ControlledBy(You)]))",
        ),
        (
            "Whenever ~ becomes the target of a spell an opponent controls, counter that spell "
            "unless its controller pays {2}.",
            "MayPay(who: Controller(TriggeringOther)",
        ),
    ],
)
def test_said_by_permanents(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        "Counter target spell unless its controller sings.",
        "Counter target spell. If that spell is countered this way, exile it with three time "
        "counters on it instead of putting it into its owner's graveyard.",
        "Counter target activated ability from an artifact source.",
    ],
)
def test_refused(text: str) -> None:
    refused(text, SPELL)


# ---- In play ----


def announce(t: Table, name: str, *picks: Any) -> None:
    """Cast this and leave it on the stack."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    left = list(picks)
    while (d := t.game.decision) and d.reason != "Priority":
        t.answer(left, True, False)
    assert not left


def test_countered_unless_paid() -> None:
    leak = new("Test Leak", "Counter target spell unless its controller pays {3}." + INSTEAD, SPELL)
    for pays in (False, True):
        t = Table([], ["Lightning Bolt", leak])
        announce(t, "Lightning Bolt", OPPONENT)
        t.cast(leak, "Lightning Bolt", yes=pays)
        assert t.life() == (20, 17 if pays else 20)
        assert t.names("exile") == ([] if pays else ["Lightning Bolt"])
        assert t.names("graveyard") == (["Lightning Bolt", leak] if pays else [leak])


def test_back_to_hand() -> None:
    back = new(
        "Test Remand",
        "Counter target spell. If that spell is countered this way, put it into its owner's hand "
        "instead of into that player's graveyard.\nDraw a card.",
        SPELL,
    )
    t = Table([], ["Lightning Bolt", back])
    announce(t, "Lightning Bolt", OPPONENT)
    t.cast(back, "Lightning Bolt")
    assert t.life() == (20, 20)
    assert "Lightning Bolt" in t.names("hand")
    assert t.drawn() == 1


def test_what_cannot_be_countered() -> None:
    no = new("Test No", "Counter target spell.", SPELL)
    herald = new("Test Herald", "Creature spells can't be countered.")
    t = Table([herald], ["Runeclaw Bear", no])
    announce(t, "Runeclaw Bear")
    t.cast(no, "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear", herald]
    # Others can.
    t = Table([herald], ["Lightning Bolt", no])
    announce(t, "Lightning Bolt", OPPONENT)
    t.cast(no, "Lightning Bolt")
    assert t.life() == (20, 20)


def test_only_what_it_says() -> None:
    small = new("Test Snare", "Counter target spell with mana value 2.", SPELL)
    t = Table([], ["Lightning Bolt", small])
    announce(t, "Lightning Bolt", OPPONENT)
    # Bolt has mana value 1: there is no target.
    assert not t.options(T.Cast, small)
    t = Table([], ["Runeclaw Bear", small])
    announce(t, "Runeclaw Bear")
    t.cast(small, "Runeclaw Bear")
    assert t.names() == []


def test_for_the_first_time_each_turn() -> None:
    kite = new(
        "Test Glasskite",
        "Whenever ~ becomes the target of a spell or ability for the first time each turn, "
        "counter that spell or ability.".replace("~", "Test Glasskite"),
    )
    t = Table([], ["Shock", "Shock"], [kite])
    t.cast("Shock", kite)
    assert t.names(player=1) == [kite]
    t.cast("Shock", kite)
    assert t.names(player=1) == []
