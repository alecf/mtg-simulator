"""Static abilities about the rules themselves, and the same for a time.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import PARSER, new
from test_library import Table

from mtg_cards import Refused
from mtg_sim import types as T

BEARS, ELVES, GIANT = "Grizzly Bears", "Llanowar Elves", "Hill Giant"
PARSER.subtypes |= {"Giant", "Minion"}


def they_can_cast(t: Table, name: str) -> bool:
    """Whether the opponent could, if you passed now."""
    t.game.submit(T.Choose(0))
    d = t.game.decision
    assert d and d.player == 1, d
    return bool(t.options(T.Cast, name))


# ---- For a time ----


# [CR 101.2, 611.2c]
@pytest.mark.parametrize("cast", [True, False])
def test_no_spells_this_turn(cast: bool) -> None:
    hush = new("Test Hush 2", "Your opponents can't cast spells this turn.", "Instant")
    t = Table(hand=[hush, "Shock"], their_hand=["Shock"])
    if cast:
        t.cast(hush)
        assert t.options(T.Cast, "Shock")
    assert they_can_cast(t, "Shock") == (not cast)


def test_no_spells_until_your_next_turn() -> None:
    hush = new(
        "Test Long Hush", "Until your next turn, your opponents can't cast spells.", "Sorcery"
    )
    t = Table(hand=[hush], their_hand=["Shock"])
    t.cast(hush)
    t.to("End")
    t.to("Upkeep")
    assert t.game.observe(0).active == 1
    d = t.game.decision
    assert d and d.player == 1
    assert not t.options(T.Cast, "Shock")
    t.to("End")
    t.to("Upkeep")
    assert they_can_cast(t, "Shock")


# [CR 508.5]
def test_the_defending_player_is_still_that_player_after_combat() -> None:
    swarm = new(
        "Test Swarm 2",
        "Whenever Test Swarm 2 attacks, defending player can't cast spells this turn.",
        "Creature — Bear",
    )
    for who in (swarm, BEARS):
        t = Table([swarm, BEARS], their_hand=["Shock"])
        t.attack(who)
        assert they_can_cast(t, "Shock") == (who == BEARS)


# [CR 611.2c]
def test_what_would_die_later_this_turn() -> None:
    end = new(
        "Test Malice 2",
        "All creatures get -1/-1 until end of turn. If a creature an opponent controls would die "
        "this turn, exile it instead.",
        "Sorcery",
    )
    t = Table([ELVES, BEARS], theirs=[ELVES, BEARS], hand=[end, "Shock"])
    t.cast(end)
    assert (t.names("graveyard"), t.names("graveyard", 1)) == ([ELVES, end], [])
    assert t.names("exile", 1) == [ELVES]
    [theirs] = [c.id for c in t.cards(player=1) if c.name == BEARS]
    t.cast("Shock", theirs)
    assert t.names("exile", 1) == [BEARS, ELVES]


def test_from_the_graveyard_this_turn() -> None:
    will = new(
        "Test Will 2",
        "Until end of turn, you may play lands and cast spells from your graveyard. If a card would "
        "be put into your graveyard from anywhere this turn, exile that card instead.",
        "Sorcery",
    )
    t = Table(hand=[will], graveyard=["Shock", "Island"])
    t.cast(will)
    assert t.names("exile") == [will]
    assert t.options(T.PlayLand, "Island")
    t.cast("Shock")
    assert t.names("exile") == ["Shock", will]
    t = Table(graveyard=["Shock", "Island"])
    assert not t.options(T.PlayLand, "Island")
    assert not t.options(T.Cast, "Shock")


def test_what_is_only_about_what_is_there_now() -> None:
    for text in (
        "Test Bolt 2 deals 3 damage to target creature. Other creatures can't attack this turn.",
        "Until end of turn, creatures you control get +1/+1 and creatures you control can't be blocked "
        "by them.",
        "Until your next turn, target opponent can't cast spells with the chosen name.",
    ):
        with pytest.raises(Refused):
            new("Test Bolt 2", text, "Sorcery")


# ---- Life that is paid ----


# [CR 119.4]
@pytest.mark.parametrize("n", [0, 7])
def test_any_amount_of_life(n: int) -> None:
    waste = new(
        "Test Waste",
        "As Test Waste enters, pay any amount of life.\nTest Waste's power and toughness are each "
        "equal to the life paid as it entered.",
        "Creature — Minion",
        power="*",
        toughness="*",
    )
    lost = new("Test Loss 2", "Whenever you lose life, draw a card.", "Enchantment")
    t = Table([lost], hand=[waste])
    t.game.submit(T.Choose(t.options(T.Cast, waste)[0]))
    while (d := t.game.decision) and not isinstance(d.kind, T.AskNumber):
        t.game.submit(T.Choose(0)) if d.reason == "Priority" else t.answer([], True, False)
    assert t.game.decision
    assert isinstance(t.game.decision.kind, T.AskNumber)
    assert (t.game.decision.kind.min, t.game.decision.kind.max) == (0, 20)
    t.game.submit(T.Number(n))
    t.settle()
    assert t.life() == (20 - n, 20)
    if n:
        assert t.size(waste) == (n, n)
        assert t.drawn() == 1  # Paying life is losing it.
    else:
        assert waste in t.names("graveyard")
