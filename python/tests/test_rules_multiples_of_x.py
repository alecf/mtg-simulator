"""Multiples of X, things done X times, "also", and time counters (`mtg_cards.rules.multiples_of_x`,
`suspended_cards`), from Oracle text and in play."""

import pytest
from test_library import OPPONENT, Table
from test_rules_costs import PARSER, Poor, card, new

from mtg_cards import Refused


def test_multiples_of_x() -> None:
    """[CR 107.1a]"""
    text = "You gain half X life, rounded up. You draw half X cards, rounded down."
    name = new("Test Half", text, "Sorcery", mana_cost="{X}")
    for lands, life, cards in ((3, 22, 1), (4, 22, 2), (0, 20, 0)):
        t = Poor(["Forest"] * lands, [name])
        t.cast(name)
        assert (t.life()[0], t.drawn()) == (life, cards)
    name = new("Test Fivefold", "Test Fivefold deals five times X damage to any target.", "Sorcery",
               mana_cost="{X}")  # fmt: skip
    t = Poor(["Forest"] * 2, [name])
    t.cast(name, OPPONENT)
    assert t.life() == (20, 10)


def test_so_many_times() -> None:
    """Each time is one of its own: something triggers from every one."""
    name = new("Test Inquiry", "Investigate X times.", "Sorcery", mana_cost="{X}")
    for x in (0, 3):
        t = Poor(["Forest"] * x, [name])
        t.cast(name)
        assert len(t.names()) == x, t.names()


def test_the_process_x_times() -> None:
    text = "Repeat the following process X times. Each opponent loses 3 life."
    name = new("Test Torment", text, "Sorcery", mana_cost="{X}")
    t = Poor(["Forest"] * 2, [name])
    t.cast(name)
    assert t.life() == (20, 14)


def test_each_time_has_a_token_of_its_own() -> None:
    text = (
        "Repeat the following process X times. Create a 1/1 white Soldier creature token, then put "
        "a +1/+1 counter on it."
    )
    name = new("Test Troop", text, "Sorcery", mana_cost="{X}")
    t = Poor(["Forest"] * 3, [name])
    t.cast(name)
    assert [(c.power, c.toughness) for c in t.cards() if c.name not in ("Forest",)] == [(2, 2)] * 3


def test_also() -> None:
    text = (
        "Test Fury deals 3 damage to target creature. If you control an artifact, Test Fury also "
        "deals 2 damage to that creature's controller."
    )
    name = new("Test Fury", text, "Sorcery", mana_cost="{R}")
    for mine, life in (([], 20), (["Sol Ring"], 18)):
        t = Table(mine, [name], ["Grizzly Bears"])
        t.cast(name, "Grizzly Bears")
        assert t.life()[1] == life


def test_time_counters_on_either() -> None:
    """A suspended card is a target as well as a permanent is, but no other card in exile."""
    put = new("Test Delay", "Exile target creature and put two time counters on it. If it doesn't "
              "have suspend, it gains suspend.", "Sorcery", mana_cost="{U}")  # fmt: skip
    more = new("Test Haste", "Remove two time counters from target permanent or suspended card.",
               "Sorcery", mana_cost="{U}")  # fmt: skip
    t = Table(["Grizzly Bears"], [put, more])
    t.cast(put, "Grizzly Bears")
    assert t.names("exile") == ["Grizzly Bears"]
    # Without its last counter it is cast for nothing. [CR 702.62a]
    t.cast(more, "Grizzly Bears", "Grizzly Bears")
    assert "Grizzly Bears" in t.names() and "Haste" in t.keywords("Grizzly Bears")
    plain = new("Test Exile", "Exile target creature.", "Sorcery", mana_cost="{U}")
    t = Table(["Grizzly Bears"], [plain, more])
    t.cast(plain, "Grizzly Bears")
    with pytest.raises(Exception):  # noqa: B017
        t.cast(more, "Grizzly Bears")


@pytest.mark.parametrize(
    "text",
    [
        "You gain half X life.",
        "Repeat the following process X times. Destroy target creature.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery", mana_cost="{X}{G}"))
