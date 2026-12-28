"""What costs at least so much, what can be done as though something had haste, and what else
abilities cost (`mtg_cards.rules.costs_at_least`), from Oracle text and in play."""

from typing import Any

import pytest
from test_library import OPPONENT
from test_rules_costs import Poor, meaning, new
from test_rules_costs_pay import play

from mtg_cards import Refused
from mtg_sim import types as T


def tapped(t: Any, name: str) -> int:
    return sum(c.tapped for c in t.cards() if c.name == name)


def test_at_least_three() -> None:
    """[CR 601.2f] Only while it's untapped, and what costs more stays as it is."""
    text = (
        "As long as this artifact is untapped, each spell that would cost less than three mana to "
        "cast costs three mana to cast.\n{T}: You gain 1 life."
    )
    name = new("Test Sphere", text, "Artifact")
    lands = ["Mountain"] * 5
    t = Poor([name, *lands], ["Lightning Bolt", "Hill Giant"])
    t.cast("Lightning Bolt", OPPONENT)
    assert tapped(t, "Mountain") == 3
    t = Poor([name, *lands], ["Hill Giant"])
    t.cast("Hill Giant")
    assert tapped(t, "Mountain") == 4
    t = Poor([name, *lands], ["Lightning Bolt"])
    t.activate(name)
    t.cast("Lightning Bolt", OPPONENT)
    assert tapped(t, "Mountain") == 1


def test_activating_as_though_with_haste() -> None:
    """[CR 302.6] It is not haste: they still can't attack."""
    text = (
        "You may activate abilities of creatures you control as though those creatures had haste."
    )
    name = new("Test Elixir", text, "Artifact")
    pinger = new("Test Pinger", "{T}: You gain 1 life.", mana_cost="{R}")
    for mine, can in (([name], True), ([], False)):
        t = Poor([*mine, "Mountain"], [pinger])
        t.cast(pinger)
        assert bool(t.options(T.Activate, pinger)) is can


def test_an_additional_loyalty() -> None:
    """[CR 606.5] The two are paid as one."""
    text = "Planeswalkers' loyalty abilities you activate cost an additional [+1] to activate."
    name = new("Test Lion", text)
    walker = new("Test Walker", "−2: You gain 1 life.", "Legendary Planeswalker", loyalty="4")
    for mine, left in (([name], 3), ([], 2)):
        t = Poor([*mine, "Forest", "Forest"], [walker])
        t.cast(walker)
        t.activate(walker)
        assert t.the(walker).counters["loyalty"] == left


def test_an_additional_sacrifice() -> None:
    text = (
        'Activated abilities of nontoken Bears cost an additional "Sacrifice a land" to activate.'
    )
    name = new("Test Suppression", text, "Enchantment")
    bear = new("Test Active Bear", "Pay 1 life: You gain 2 life.")
    t = Poor([name, bear])
    assert not t.options(T.Activate, bear)
    t = Poor([name, bear, "Forest"])
    t.activate(bear)
    assert t.life() == (21, 20) and "Forest" not in t.names()


@pytest.mark.parametrize(
    "text",
    [
        "Activated abilities of Bears cost an additional [+1] to activate.",
        "Activated abilities of Bears cost an additional sacrifice to activate.",
        "Creatures you control can attack as though they had haste and flying.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text, "Enchantment")


def test_only_from_the_graveyard() -> None:
    text = "You may cast this card from your graveyard, but not from anywhere else."
    name = new("Test Haakon", text, mana_cost="{B}")
    t = Poor(["Swamp"], [name])
    assert not t.can_cast(name)
    t = Poor(["Swamp"], graveyard=[name])
    t.cast(name)
    assert name in t.names()


def test_any_mana_for_its_abilities() -> None:
    """[CR 609.4b] Of this, not of another."""
    text = (
        "You may spend mana as though it were mana of any color to pay the activation costs of "
        "this artifact's abilities.\n{U}: You gain 1 life."
    )
    name = new("Test Refractor", text, "Artifact")
    other = new("Test Fountain", "{U}: You gain 2 life.", "Artifact")
    t = Poor([name, other, "Mountain"])
    assert t.options(T.Activate, name) and not t.options(T.Activate, other)


def test_not_blocked_by_the_monarchs() -> None:
    found = meaning("This creature can't be blocked by creatures the monarch controls.")
    assert "ControlledBy(All([Player, Holds(Monarch)]))" in found


def test_paying_that_to_cast_it() -> None:
    """[CR 118.9]"""
    text = "As long as you control a Bear, you may pay {R} to cast this spell."
    name = new("Test Hazard", text, mana_cost="{5}{R}")
    assert Poor(["Mountain", "Grizzly Bears"], [name]).can_cast(name)
    assert not Poor(["Mountain", "Hill Giant"], [name]).can_cast(name)


# ---- Whose library it was, and what was attached before ----


def test_only_their_own_library() -> None:
    """An opponent who searches yours hasn't searched "their library"."""
    trap = new(
        "Test Archive Trap",
        "If an opponent searched their library this turn, you may pay {0} rather than pay this "
        "spell's mana cost.\nTarget opponent mills thirteen cards.",
        "Instant",
        mana_cost="{3}{U}{U}",
    )
    bribe = new(
        "Test Bribe",
        "Search target opponent's library for a creature card and put that card onto the battlefield "
        "under your control. Then that player shuffles.",
        "Sorcery",
    )
    fetch = new(
        "Test Fetch",
        "Search your library for a basic land card, reveal it, put it into your hand, then shuffle.",
        "Sorcery",
        mana_cost="{U}",
    )
    for searched, can in ((bribe, "cant"), (fetch, "can")):
        play(f"""
          start: opp main
          me hand: {trap}
          me lands: none
          me library: Hill Giant
          opp hand: {searched}
          = me cant cast {trap}
          opp cast {searched}
          = me {can} cast {trap}
        """)
    # Yours doesn't count either.
    play(f"""
      me hand: {trap}; {fetch}
      me lands: 1 Island
      cast {fetch}
      = me cant cast {trap}
    """)


def test_only_what_was_attached_before_is_spared() -> None:
    """[CR 702.16p]"""
    blessing = new(
        "Test Benevolence",
        "Flash\nEnchant creature\nAs this Aura enters, choose a color.\nEnchanted creature has "
        "protection from the chosen color. This effect doesn't remove Auras and Equipment you "
        "control that are already attached to it.",
        "Enchantment — Aura",
        mana_cost="{W}",
    )
    curse = new(
        "Test Curse",
        "Enchant creature\nEnchanted creature gets +1/+1.",
        "Enchantment — Aura",
        mana_cost="{B}",
    )
    blade = new(
        "Test Blade of Ink",
        "Equipped creature gets +2/+0.\nEquip {0}",
        "Artifact — Equipment",
        mana_cost="{1}",
    )
    ink = new("Test Ink", "Target permanent becomes black until end of turn.", "Instant")
    # Yours stays and the opponent's doesn't, though both were there.
    play(f"""
      start: opp main
      me: Hill Giant
      me hand: {blessing}; {curse}
      opp hand: {curse}
      opp cast {curse} -> Hill Giant
      to my main
      cast {curse} -> Hill Giant
      cast {blessing} -> Hill Giant; black
      = me board Hill Giant; {curse}; {blessing}
      = opp board none
      = Hill Giant 4/4
    """)
    # What comes later can't be attached, whoever controls it.
    play(f"""
      me: Hill Giant; Gray Ogre
      me hand: {blessing}; {curse}
      cast {blessing} -> Hill Giant; black
      = cast {curse} targets Gray Ogre
    """)
    # Attached later while it could be, it isn't one of those that were there already.
    for first, power in ((True, 5), (False, 3)):
        equip = f"activate {blade} -> Hill Giant"
        bless = f"cast {blessing} -> Hill Giant; black"
        play(f"""
          me: Hill Giant; {blade}
          me hand: {blessing}; {ink}
          {equip if first else bless}
          {bless if first else equip}
          cast {ink} -> {blade}
          = me board Hill Giant; {blade}; {blessing}
          = Hill Giant {power}/3
        """)
