"""The last cards with two faces and Vehicles, from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import Table
from test_rules_faces_and_melding import add, card, refused, two

from mtg_sim import types as T

add(
    card("Small Cub", ""),
    card("Vast Cub", "", mana_cost="{5}{G}", power="9", toughness="9"),
    card("Iron Cub", "", "Artifact Creature — Bear"),
    card("Plain Spell", "You gain 1 life.", "Sorcery"),
    card("Other Spell", "You gain 2 life.", "Sorcery"),
    card("Kill Call", "Destroy target creature.", "Sorcery"),
)


def with_x(t: Table, name: str, x: int, *picks: object) -> None:
    """Cast it for this X; damage is divided as is suggested."""
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    left = list(picks)
    for _ in range(200):
        d = t.game.decision
        assert d
        if d.reason == "Priority" and not t.game.observe(0).stack:
            break
        if isinstance(d.kind, T.AskNumber):
            t.game.submit(T.Number(x))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer(left, True, False)


@pytest.mark.parametrize(("x", "damage"), [(5, 5), (6, None)])
def test_twice_as_much_if_it_is_large(x: int, damage: int | None) -> None:
    text = (
        "Smash Call deals X damage divided as you choose among up to two target creatures and/or planeswalkers. "
        "If X is 6 or more, Smash Call deals twice X damage divided as you choose among them instead."
    )
    add(card("Smash Call", text, "Sorcery", mana_cost="{X}{R}{R}"))
    t = Table([], ["Smash Call"], ["Vast Cub"])
    with_x(t, "Smash Call", x, "Vast Cub")
    if damage is None:
        assert t.names(player=1) == [], t.the("Vast Cub").damage  # 12 damage.
    else:
        assert t.the("Vast Cub").damage == damage


@pytest.mark.parametrize("counters", [0, 2])
def test_one_or_more_counters(counters: int) -> None:
    text = "{1}, Remove one or more +1/+1 counters from Shot Cub: It deals that much damage to target creature. Convert Shot Cub."
    add(
        two("transform", card("Shot Cub", text), card("Shot Bear", "")),
        card("Grow Call", "Put two +1/+1 counters on target creature.", "Sorcery"),
    )
    t = Table(["Shot Cub"], ["Grow Call"], ["Vast Cub"])
    if not counters:
        assert t.options(T.Activate, "Shot Cub") == []
        return
    t.cast("Grow Call", "Shot Cub")
    t.game.submit(T.Choose(t.options(T.Activate, "Shot Cub")[0]))
    left = ["Vast Cub"]
    asked = 0
    for _ in range(100):
        d = t.game.decision
        assert d
        if d.reason == "Priority" and not t.game.observe(0).stack:
            break
        if isinstance(d.kind, T.AskNumber):
            asked = d.kind.min
            t.game.submit(T.Number(2))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer(left, True, False)
    assert asked == 1
    assert t.the("Vast Cub").damage == 2
    assert t.the("Shot Bear").counters == {}


def test_copies_of_many() -> None:
    text = (
        "Exile any number of target instant, sorcery, and/or Gideon planeswalker cards from your graveyard. Copy them. "
        "You may cast any number of the copies."
    )
    add(card("Tale Call", text, "Sorcery"))
    t = Table(hand=["Tale Call"], graveyard=["Plain Spell", "Other Spell", "Small Cub"])
    t.cast("Tale Call", "Plain Spell", "Other Spell", "Plain Spell", "Other Spell")
    assert t.life()[0] == 23
    assert t.names("exile") == ["Other Spell", "Plain Spell"]
    assert t.names("graveyard") == ["Small Cub", "Tale Call"]


def test_many_become_one_and_come_back() -> None:
    text = (
        "{5}, Exile this Vehicle and four other artifact creatures and/or Vehicles you control: Create Mechabear, a legendary 10/10 "
        "Bear artifact creature token with flying, vigilance, trample, lifelink, and haste that's all colors. When that token leaves "
        "the battlefield, return all cards exiled with this Vehicle except this card to the battlefield tapped under their owners' control.\nCrew 2"
    )
    add(card("Core", text, "Artifact — Vehicle", power="2", toughness="4"))
    t = Table(["Core", *["Iron Cub"] * 4, "Small Cub"], ["Kill Call"])
    t.do(T.Activate, "Core")
    assert t.names() == ["Mechabear", "Small Cub"]
    assert len(t.the("Mechabear").colors) == 5
    t.cast("Kill Call", "Mechabear")
    assert t.names() == ["Iron Cub"] * 4 + ["Small Cub"]
    assert t.names("exile") == ["Core"]
    assert all(c.tapped for c in t.cards() if c.name == "Iron Cub")
    t = Table(["Core", *["Iron Cub"] * 3, "Small Cub"])
    assert len(t.options(T.Activate, "Core")) == 1  # Only crew.


def test_only_what_is_still_exiled() -> None:
    """A card that has left exile isn't exiled with anything any more. [CR 607.2a]"""
    text = (
        "{1}: Exile the top card of your library.\n{2}: You gain 1 life for each card exiled with Keep Cub.\n"
        "{3}: Put a card exiled with Keep Cub into its owner's hand."
    )
    add(card("Keep Cub", text))
    t = Table(["Keep Cub"])
    t.activate("Keep Cub")
    t.activate("Keep Cub")
    t.activate("Keep Cub", nth=1)
    assert t.life()[0] == 22
    t.activate("Keep Cub", nth=2)
    t.activate("Keep Cub", nth=1)
    assert t.life()[0] == 23


def test_what_stays_refused() -> None:
    for text in (
        "Unclear Call deals X damage to target creature. If X is 6 or more, Unclear Call deals twice X damage to it instead of that.",
        "Copy target instant card from your graveyard. You may cast any number of the copies.",
        "You may play target land card from your graveyard. If you do, it enters tapped.",
    ):
        assert refused(card("Unclear Call", text, "Sorcery", mana_cost="{X}{R}")), text
