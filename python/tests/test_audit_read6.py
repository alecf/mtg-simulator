"""What reading the cards against their texts brought to light."""

import re

import pytest
from test_keywords_given import card
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(["Aura", "Kobold"])


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def made(text: str, types: str = "Creature — Kobold") -> str:
    return PARSER.card(card(text, types))


def refused(text: str, types: str = "Artifact") -> None:
    with pytest.raises(Refused):
        made(text, types)


# ---- Names end where the sentence goes on ----


GIVEN = (
    "At the beginning of your upkeep, tap ~ and all creatures named Kobolds of Kher Keep, then {}."
)


def test_a_name_and_what_is_done_then() -> None:
    found = made(GIVEN.format("an opponent gains control of them"))
    assert found.count('Named("Kobolds of Kher Keep")') == 2
    assert 'does: [Control(Slot("player"))], until: Forever' in found


def test_a_name_is_not_the_rest_of_the_sentence() -> None:
    try:
        found = made(GIVEN.format("draw a card"))
    except Refused:
        return
    assert 'Named("Kobolds of Kher Keep")' in found and "Draw(" in found


def test_an_opponent_gains_control_of_them() -> None:
    """Rohgahh of Kher Keep. Those of the other name stay, untapped."""
    name = new(
        "Test Rohgahh",
        "At the beginning of your upkeep, you may pay {R}{R}{R}. If you don't, tap ~ and all creatures "
        "named Kobolds of Kher Keep, then an opponent gains control of them.",
        "Creature — Kobold",
        power="5",
        toughness="5",
    )
    kobolds = "Kobolds of Kher Keep"
    for paid in (False, True):
        t = Table([name, kobolds, kobolds, "Hill Giant"], step="Untap")
        t.to("Draw", yes=paid)
        gone = [kobolds, kobolds, name]
        assert t.names(player=1) == ([] if paid else gone)
        assert t.names() == (["Hill Giant", *gone] if paid else ["Hill Giant"])
        tapped = [c.name for c in t.cards(player=1) if c.tapped]
        assert sorted(tapped) == ([] if paid else gone)


# ---- "Other creatures" than the chosen one ----


WAR_CRY = "Target opponent chooses a creature they control. Other creatures they control can't block this turn."


def test_the_chosen_creature_can_block() -> None:
    found = made(WAR_CRY, "Sorcery")
    [slot] = re.findall(r'Choose\(.*?slot: "(\w+)"', found)
    assert f'Not(Among(Slot("{slot}")))' in found and "Not(Among(Target(0)))" not in found


def test_who_can_block_then() -> None:
    """Goblin War Cry: the chosen one alone."""
    name = new("Test Cry", WAR_CRY)
    t = Table(["Centaur Courser"], [name], theirs=["Hill Giant", "Grizzly Bears"])
    chosen = t.the("Hill Giant").id
    t.cast(name, chosen)
    while (d := t.game.decision) and d.reason != "Blockers":
        if d.reason == "Attackers":
            t.game.submit(T.Attack({t.the("Centaur Courser").id: OPPONENT}))
        else:
            assert d.reason == "Priority"
            t.game.submit(T.Choose(0))
    assert t.game.decision and isinstance(t.game.decision.kind, T.DeclareBlockers)
    assert {blocker for blocker, _ in t.game.decision.kind.pairs} == {chosen}


def test_other_creatures_than_a_player() -> None:
    refused("Target opponent loses 1 life. Other creatures can't block this turn.", "Sorcery")


def test_other_creatures_than_the_target() -> None:
    found = made("Tap target creature. Other creatures can't block this turn.", "Sorcery")
    assert "Not(Among(Target(0)))" in found


# ---- Spells and their abilities, a cost and what is added to it, and what died together ----


def test_less_for_what_is_paid_in_addition() -> None:
    """Not off the spell's own mana cost. [CR 118.7a]"""
    assert 'paid: "Buyback"), by: Less(' in made("Buyback costs cost {2} less.", "Artifact")
    assert "More(" in made("Buyback costs cost {2} more.", "Artifact")


def test_targets_of_spells_alone() -> None:
    """The abilities of a spell aren't spells. [CR 113.7]"""
    assert "from: [Spell]" in made("Creatures can't be the targets of spells.", "Enchantment")
    theirs = made("~ can't be the target of black or red spells your opponents control.")
    assert "Spell, " in theirs and "of: Opponents" in theirs
    both = made("~ can't be the target of spells or abilities.", "Artifact")
    assert "BeTargeted(" in both and "Spell" not in both


def test_the_greatest_of_those_that_die_together() -> None:
    """Compared with what was there before. [CR 603.10a]"""
    found = made(
        "Whenever a creature an opponent controls with the greatest power among creatures that player "
        "controls dies, draw a card."
    )
    assert "Highest(Power, All(" in found
