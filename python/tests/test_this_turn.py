"""Cards that ask what has happened this turn, made from their Oracle text."""

import json
from typing import Any

import pytest

from mtg_cards import Parser, Refused
from mtg_sim import _native

PARSER = Parser(["Bear"])
CREATURE = 'name: "Test Card", types: [Creature], power: 2, toughness: 2'

DIED = "Moves(what: [Type(Creature)], from: Battlefield, to: Graveyard)"
ENTERED = "Moves(what: [Type(Land), ControlledBy(You)], to: Battlefield)"
END = "At the beginning of your end step, "
DRAW = "body: (effects: [Draw(who: You)])"


def card(text: str, types: str = "Creature — Bear") -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if types.startswith("Creature"):
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text}


def read(ron: str) -> Any:
    return json.loads(_native.read_cards(f"[{ron}]"))[0]["abilities"]


def abilities(c: dict[str, Any]) -> Any:
    return read(PARSER.card(c))


def written(ron: str) -> Any:
    return read(f"({CREATURE}, abilities: [{ron}])")


@pytest.mark.parametrize(
    ("asks", "ron"),
    [
        ("a creature died", f"Happened(when: {DIED})"),
        ("three or more creatures died", f"Compare(HowOften(when: {DIED}), Ge, N(3))"),
        ("you gained life", "Happened(when: GainsLife(who: You))"),
        ("you gained 3 or more life", "Compare(HowMuch(when: GainsLife(who: You)), Ge, N(3))"),
        ("an opponent lost life", "Happened(when: LosesLife(who: Opponents))"),
        ("you've drawn two or more cards", "Compare(HowOften(when: Draws(who: You)), Ge, N(2))"),
        (
            "you've cast a noncreature spell",
            "Happened(when: Casts(who: You, what: [Not(Type(Creature))]))",
        ),
        (
            "a permanent left the battlefield under your control",
            "Happened(when: Moves(what: [ControlledBy(You)], from: Battlefield))",
        ),
        (
            "you had a land enter the battlefield under your control",
            f"Happened(when: {ENTERED})",
        ),
    ],
)
def test_what_is_asked(asks: str, ron: str) -> None:
    made = abilities(card(f"{END}if {asks} this turn, draw a card."))
    step = "Step(step: End, whose: You)"
    assert made == written(f"Triggered(when: {step}, only_if: {ron}, {DRAW})")


def test_what_it_happened_to() -> None:
    text = "Destroy target creature that was dealt damage this turn."
    what = "[Type(Creature), Happened(when: Damage(source: []), to: Other)]"
    spell = f"Spell(targets: [(what: {what})], effects: [Destroy(Target(0))])"
    assert abilities(card(text, "Instant")) == written(spell)


def test_something_else_instead() -> None:
    text = "You gain 4 life.\nMorbid — If a creature died this turn, you gain 8 life instead."
    life = "GainLife(who: You, amount: N({}))"
    then = f"then: [{life.format(8)}], or_else: [{life.format(4)}]"
    spell = f"Spell(effects: [If(cond: Happened(when: {DIED}), {then})])"
    assert abilities(card(text, "Instant")) == written(spell)


@pytest.mark.parametrize(
    "text",
    [
        # This creature isn't the spell it was, so that would count as another one.
        "When this creature enters, if you've cast another spell this turn, draw a card.",
        # One opponent alone has to have lost that much.
        f"{END}if an opponent lost 3 or more life this turn, draw a card.",
        # Not the same thing with another number.
        "Draw a card. If a creature died this turn, you gain 8 life instead.",
    ],
)
def test_refusing_what_is_unclear(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))
