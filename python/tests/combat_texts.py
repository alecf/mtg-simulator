"""What the tests of damage, combat, counterspells and life totals share."""

from typing import Any

import pytest

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native

PARSER = Parser(
    [
        "Angel",
        "Aura",
        "Bear",
        "Cleric",
        "Dragon",
        "Elemental",
        "Elf",
        "Equipment",
        "Forest",
        "Giant",
        "Goblin",
        "Human",
        "Island",
        "Mountain",
        "Plains",
        "Ogre",
        "Saproling",
        "Soldier",
        "Spirit",
        "Swamp",
        "Vehicle",
        "Wall",
        "Warrior",
        "Wizard",
        "Zombie",
    ]
)


def card(text: str, types: str = "Creature — Bear", **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    c |= {"oracle_text": text} | more
    return c | {"oracle_text": c["oracle_text"].replace("~", c["name"])}


def meaning(text: str, types: str = "Creature — Bear") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


def new(name: str, text: str, types: str = "Creature — Bear", **more: str) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def refused(text: str, types: str = "Creature — Bear") -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, types))
