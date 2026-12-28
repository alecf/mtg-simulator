"""Counters whose kinds are chosen, extra turns that end the game, and numbers about each candidate.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_permanents_and_tokens import PARSER, card, new

from mtg_cards import Refused
from mtg_sim import types as T

BEAR, COURSER, GIANT = "Runeclaw Bear", "Centaur Courser", "Hill Giant"


def growth(n: int = 3) -> str:
    return new(
        f"Next Growth {n}",
        f"Put {['', 'a', 'two', 'three'][n]} +1/+1 counter{'s' * (n > 1)} on target creature.",
    )


def test_a_counter_moves() -> None:
    name = new(
        "Next Grounds",
        "Move a counter from target permanent you control onto a second target permanent.",
    )
    t = Table([BEAR], [growth(), name], [GIANT])
    t.cast(growth(), BEAR)
    t.cast(name, BEAR, GIANT)
    assert (t.size(BEAR), t.size(GIANT)) == ((4, 4), (4, 4))
    t = Table([BEAR], [name], [GIANT])
    t.cast(name, BEAR, GIANT)
    assert (t.size(BEAR), t.size(GIANT)) == ((2, 2), (3, 3))


def test_only_the_same_controller() -> None:
    name = new("Next Shift", "Move a +1/+1 counter from target creature onto another target creature with the same "
               "controller.")  # fmt: skip
    t = Table([BEAR, COURSER], [growth(), name], [GIANT])
    t.cast(growth(), BEAR)
    t.cast(name, BEAR, COURSER)
    assert (t.size(BEAR), t.size(COURSER)) == ((4, 4), (4, 4))
    t = Table([BEAR], [name], [GIANT])
    assert t.options(T.Cast, name) == []


@pytest.mark.parametrize(("had", "left"), [(3, 0), (2, 0)])
def test_removed(had: int, left: int) -> None:
    """A counter of another kind can go as well."""
    name = new("Next Act", "Remove three counters from target creature.")
    t = Table([BEAR], [growth(had), name])
    t.cast(growth(had), BEAR)
    t.cast(name, BEAR)
    assert t.size(BEAR) == (2 + left, 2 + left)


def test_the_last_turn() -> None:
    name = new("Next Fortune", "Take an extra turn after this one. At the beginning of that turn's end step, you lose the "
               "game.")  # fmt: skip
    t = Table(hand=[name])
    t.cast(name)
    t.to("End")
    turn = t.game.observe(0).turn
    t.to("Upkeep")
    assert (t.game.observe(0).turn, t.game.observe(0).active) == (turn + 1, 0)
    for _ in range(200):
        d = t.game.decision
        if d is None:
            break
        t.game.submit(T.Choose(0) if d.reason == "Priority" else t.game.suggest())
    view = t.game.observe(0)
    assert (t.game.decision, t.game.outcome is not None) == (None, True)
    assert view.turn == turn + 1


def test_as_many_as_in_its_controllers_graveyard() -> None:
    name = new("Next Loch", "Destroy target creature with mana value less than or equal to the number of cards in its "
               "controller's graveyard.")  # fmt: skip
    t = Table([BEAR], [name], [GIANT], graveyard=[BEAR, BEAR])
    t.cast(name, BEAR)
    assert (BEAR in t.names(), GIANT in t.names(player=1)) == (False, True)
    t = Table([COURSER], [name], [GIANT], graveyard=[BEAR, BEAR])
    assert t.options(T.Cast, name) == []


def test_exchanged_for_less() -> None:
    name = new("Next Mischief", "When this creature enters, you may exchange control of target nonland permanent you control "
               "and target nonland permanent an opponent controls with equal or lesser mana value.",
               "Creature — Goblin", mana_cost="{G}")  # fmt: skip
    t = Table([COURSER], [name], [BEAR, GIANT])
    t.cast(name, COURSER, BEAR)
    assert (sorted(t.names()), sorted(t.names(player=1))) == (
        sorted([name, BEAR]),
        sorted([COURSER, GIANT]),
    )
    t = Table([COURSER], [name], [BEAR, GIANT])
    t.cast(name, COURSER, BEAR, yes=False)
    assert COURSER in t.names()
    t = Table([COURSER], [name], [GIANT])
    t.cast(name)
    assert (COURSER in t.names(), GIANT in t.names(player=1)) == (True, True)


def test_all_become_one() -> None:
    name = new("Next Rush", "Choose a creature on the battlefield. Any number of target creatures you control each become a "
               "copy of that creature until end of turn.", "Instant")  # fmt: skip
    t = Table([BEAR, COURSER], [name], [GIANT])
    t.cast(name, BEAR, COURSER, GIANT)
    assert t.names() == [GIANT, GIANT]
    t.to("Upkeep")
    assert sorted(t.names()) == sorted([BEAR, COURSER])


def test_only_without_a_counter() -> None:
    name = new(
        "Next Stalker",
        "Put a +1/+1 counter on target creature you control that doesn't have a +1/+1 counter on it.",
    )
    t = Table([BEAR], [name, name])
    t.cast(name, BEAR)
    assert (t.size(BEAR), t.options(T.Cast, name)) == ((3, 3), [])


def test_goaded_by_auras() -> None:
    aura = new("Next Aura", "Enchant creature", "Enchantment — Aura", mana_cost="{G}")
    name = new("Next Kaima", "At the beginning of your end step, goad each creature your opponents control that's enchanted "
               "by an Aura you control. Put a +1/+1 counter on Next Kaima for each creature goaded this way.",
               "Creature — Spirit")  # fmt: skip
    t = Table([name], [aura], [BEAR, GIANT])
    t.cast(aura, BEAR)
    t.to("End")
    t.settle()
    assert t.size(name) == (3, 3)


def test_everyone_discards() -> None:
    name = new("Next Conditioning", "Any number of target players each discard a number of cards equal to the greatest mana "
               "value among permanents you control.")  # fmt: skip
    t = Table([BEAR], [name, GIANT], their_hand=[BEAR, BEAR, GIANT])
    t.cast(name, OPPONENT)
    assert (len(t.cards("hand", 1)), t.names("hand")) == (1, [GIANT])


def test_it_was_a_human_if_there_was_one() -> None:
    name = new("Next Slaying", "Destroy up to one target creature. If it was a Human, draw a card.")
    human = new("Next Human", "", "Creature — Human")
    for target, drawn in ((human, 1), (BEAR, 0), (None, 0)):
        t = Table([human, BEAR], [name])
        t.cast(name, *([target] if target else []))
        assert len(t.cards("hand")) == drawn
        assert len(t.names()) == (1 if target else 2)


def test_as_many_as_were_sacrificed() -> None:
    name = new("Next Angel", "When this creature enters, you may sacrifice any number of other creatures. If you do, "
               "draw that many cards.", "Creature — Angel")  # fmt: skip
    t = Table([BEAR, GIANT, COURSER], [name])
    t.cast(name, BEAR, GIANT)
    assert (sorted(t.names()), len(t.cards("hand"))) == (sorted([name, COURSER]), 2)


def test_what_attacks_that_player_is_sacrificed() -> None:
    text = (
        "Whenever you attack a player, choose target nontoken creature that's attacking that player. Create a "
        "token that's a copy of that creature. The token enters tapped and attacking that player. Sacrifice it "
        "at the beginning of the next end step."
    )
    assert 'whom: TriggeringOther), slot: "made"), Delayed(' in PARSER.card(
        card(text, "Enchantment")
    )


def test_still_refused() -> None:
    for text in (
        "Remove X counters from target permanent.",
        "Move a counter from target creature.",
    ):
        with pytest.raises(Refused):
            PARSER.card(card(text, "Sorcery"))
