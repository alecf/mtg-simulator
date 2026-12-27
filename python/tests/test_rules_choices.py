"""Modes, words, votes, dice, and coins, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

from dataclasses import dataclass
from typing import Any

import pytest
from test_library import LANDS, LIBRARY, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import Game, Position, Side, _native
from mtg_sim import types as T

PARSER = Parser(
    ["Aura", "Bear", "Dragon", "Elf", "Forest", "Goblin", "Human", "Island", "Saga", "Siege",
     "Soldier", "Spirit", "Swamp", "Warrior", "Zombie"]
)  # fmt: skip


def card(text: str, types: str = "Creature — Bear", **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def meaning(text: str, types: str = "Creature — Bear") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


def new(name: str, text: str, types: str = "Creature — Bear", **more: str) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


@dataclass(frozen=True)
class Mode:
    """Which mode to choose, counted from 0."""

    index: int


class Chooser(Table):
    """A table where modes (`Mode`), words, and numbers can be among the picks, too."""

    def __init__(self, *args: Any, seed: int = 0, their_life: int = 20, **how: Any) -> None:
        if not seed:
            super().__init__(*args, **how)
            return
        mine, hand, theirs = [*args, (), (), ()][:3]
        me = Side([*LANDS, *mine], hand=hand, library=LIBRARY)
        them = Side([*LANDS, *theirs], library=LIBRARY, life=their_life)
        position = Position([me, them], step="PrecombatMain", turn=5)
        self.game = Game(position, seed=seed, auto_forced=False, check_invariants=True)

    def answer(self, picks: list[Any], yes: bool, kicked: bool) -> None:
        d = self.game.decision
        assert d
        k, first = d.kind, picks[0] if picks else None
        if isinstance(k, T.ChooseOne) and any(isinstance(o, T.ChooseMode) for o in k.options):
            want = T.ChooseMode(first.index) if isinstance(first, Mode) else T.DoneChoosing()
            if isinstance(first, Mode):
                picks.pop(0)
            assert want in k.options, (want, k.options)
            self.game.submit(T.Choose(k.options.index(want)))
        elif isinstance(k, T.ChooseOne) and T.ChooseWord(str(first)) in k.options:
            self.game.submit(T.Choose(k.options.index(T.ChooseWord(str(picks.pop(0))))))
        elif isinstance(k, T.ChooseName) and first in k.names:
            self.game.submit(T.Choose(k.names.index(picks.pop(0))))
        elif isinstance(k, T.AskNumber) and isinstance(first, int):
            self.game.submit(T.Number(picks.pop(0)))
        else:
            super().answer(picks, yes, kicked)


def refused(text: str, types: str = "Creature — Bear") -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))


# ---- Modes ----


@pytest.mark.parametrize(
    ("head", "limits"),
    [
        ("Choose one —", ""),
        ("Choose two —", "min: 2, max: 2, "),
        ("Choose up to one —", "min: 0, "),
        ("Choose up to two —", "min: 0, max: 2, "),
        ("Choose one or more —", "max: 3, "),
        ("Choose any number —", "min: 0, max: 3, "),
        ("Choose three. You may choose the same mode more than once.", "min: 3, max: 3, repeat: true, "),
        ("Choose up to four. You may choose the same mode more than once.", "min: 0, max: 4, repeat: true, "),
        ("An opponent chooses one —", "by: Opponents, "),
    ],
)  # fmt: skip
def test_how_many_modes(head: str, limits: str) -> None:
    text = f"{head}\n• You gain 2 life.\n• Draw a card.\n• Scry 2."
    assert f"Spell(modes: ({limits}options: [" in meaning(text, "Sorcery")


@pytest.mark.parametrize(
    "head", ["Choose four —", "Choose one or both —", "Choose one at random —", "Choose X —"]
)
def test_modes_that_cannot_be_chosen_like_that(head: str) -> None:
    refused(f"{head}\n• You gain 2 life.\n• Draw a card.\n• Scry 2.", "Sorcery")


def test_modes_of_a_triggered_ability() -> None:
    name = new(
        "Test Channeler",
        "When this creature enters, choose one —\n• You gain 3 life.\n"
        "• Return another target creature to its owner's hand.",
    )
    t = Chooser(["Runeclaw Bear"], [name, name])
    t.cast(name, Mode(0))
    assert t.life() == (23, 20) and t.names() == ["Runeclaw Bear", name]
    t.cast(name, Mode(1), "Runeclaw Bear")
    assert t.life() == (23, 20) and t.names() == [name, name]


def test_modes_of_a_triggered_ability_after_an_if() -> None:
    name = new(
        "Test Warden",
        "At the beginning of your end step, if you gained life this turn, choose one —\n"
        "• You gain 1 life.\n• Draw a card.",
    )
    new("Test Potion", "You gain 3 life.", "Sorcery")
    t = Chooser([name], ["Test Potion"])
    t.cast("Test Potion")
    t.to("End", Mode(1))
    assert t.life() == (23, 20) and t.drawn() == 1
    t = Chooser([name])
    t.to("End")
    assert t.drawn() == 0


def test_modes_of_an_ability_that_says_when() -> None:
    name = new(
        "Test Amplifier",
        "{1}: Choose one. Activate only as a sorcery and only once each turn.\n"
        "• You gain 2 life.\n• This creature gets +1/+1 until end of turn.",
    )
    assert "sorcery_speed: true, per_turn: 1, body: (modes: " in meaning(
        "{1}: Choose one. Activate only as a sorcery and only once each turn.\n"
        "• You gain 2 life.\n• Scry 1."
    )
    t = Chooser([name])
    t.activate(name, Mode(1))
    assert t.size(name) == (3, 3) and t.options(T.Activate, name) == []
