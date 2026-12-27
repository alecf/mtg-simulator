"""Costs, mana and what was paid, from Oracle text (`mtg_cards.rules.costs*`), and that in play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from collections.abc import Sequence
from typing import Any

import pytest
from test_library import LIBRARY, OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import Game, Position, Side, _native
from mtg_sim import types as T

SUBTYPES = ["Bear", "Dragon", "Eldrazi", "Elemental", "Elf", "Forest", "Goblin", "Human", "Island"]
SUBTYPES += ["Mountain", "Plains", "Soldier", "Swamp", "Zombie", "Aura", "Equipment", "Treasure"]
PARSER = Parser(SUBTYPES)


def card(text: str, types: str = "Creature — Bear", **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    if "Land" in types:
        c["mana_cost"] = ""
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


class Poor(Table):
    """A table where the first player has only the lands that are named."""

    def __init__(
        self,
        mine: Sequence[str] = (),
        hand: Sequence[str] = (),
        theirs: Sequence[str] = (),
        *,
        graveyard: Sequence[str] = (),
        active: int = 0,
        step: Any = "PrecombatMain",
    ) -> None:
        me = Side([*mine], hand=hand, graveyard=graveyard, library=LIBRARY)
        them = Side([*theirs], library=LIBRARY)
        position = Position([me, them], active=active, step=step, turn=5)
        self.game = Game(position, auto_forced=False, check_invariants=True)
        if active:
            self.game.submit(T.Choose(0))  # The opponent does nothing.

    def can_cast(self, name: str) -> bool:
        return bool(self.options(T.Cast, name))


# ---- From a line to its meaning ----

YOURS = "[Type(Creature), ControlledBy(You)]"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "{T}: Add one mana of any color. Spend this mana only to cast a legendary spell, and "
            "that spell can't be countered.",
            "AddManaOf(choices: AnyColor, only: [Cast([Supertype(Legendary)])], "
            "when_spent: (at_once: true, on: Cast([]), body: (effects: [Rules(rules: "
            "[Cant(what: BeCountered([Among(Triggering)]))], until: Forever)])))",
        ),
        (
            "{T}: Add {R}. When you spend this mana to cast a Dragon creature spell, scry 2.",
            'when_spent: (on: Cast([Type(Creature), Subtype("Dragon")]), '
            "body: (effects: [Act(act: Scry, count: N(2))]))",
        ),
        (
            "{T}: Add X mana of any one color, where X is the number of creatures you control.",
            f"AddManaOf(choices: AnyColor, count: Count(All({YOURS})), same: true)",
        ),
        (
            "{T}: Add {C}. This mana can't be spent to cast a nonartifact spell.",
            "only: [Except(Cast([Not(Type(Artifact))]))]",
        ),
        (
            "{T}: Add one mana of any type that a land you control could produce.",
            "CouldProduce(what: All([Type(Land), ControlledBy(You)]))",
        ),
        (
            "As an additional cost to cast this spell, behold an Elf or pay {2}.",
            'AdditionalCost([OneOf([[Behold(what: [Subtype("Elf")])], [Mana("{2}")]])])',
        ),
        (
            "Sacrifice an artifact: Draw a card. If the sacrificed artifact was a creature, scry 1.",
            'cost: [Sacrifice(what: [Type(Artifact)], slot: "sacrificed")]',
        ),
    ],
)
def test_lines(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        # Which of the two was "the sacrificed creature"?
        "Sacrifice this creature and another creature: You gain life equal to the sacrificed "
        "creature's power.",
        # Nothing is sacrificed.
        "{T}: You gain life equal to the sacrificed creature's power.",
        "{T}: Add {G}. Spend this mana only to cast sleepy spells.",
        "{T}: Add {G}. Spend this mana wisely.",
        "{T}: Add one mana of the chosen color.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


# ---- Mana ----


def test_mana_only_for_some_spells() -> None:
    text = "{T}: Add {G}{G}. Spend this mana only to cast creature spells."
    name = new("Test Grove", text, "Land")
    t = Poor([name], ["Grizzly Bears", "Rampant Growth"])
    assert t.can_cast("Grizzly Bears") and not t.can_cast("Rampant Growth")
    t.cast("Grizzly Bears")
    assert "Grizzly Bears" in t.names()


def test_filter_land() -> None:
    name = new("Test Filter", "{R/G}, {T}: Add {R}{R}, {R}{G}, or {G}{G}.", "Land")
    t = Poor([name, "Mountain"], ["Grizzly Bears"])
    # It costs {1}{G}: the filter makes that of the Mountain's {R}.
    t.cast("Grizzly Bears")
    assert "Grizzly Bears" in t.names()
    assert not Poor([name, "Island"], ["Grizzly Bears"]).can_cast("Grizzly Bears")


# ---- What was paid ----


def test_the_sacrificed_creature() -> None:
    text = "Sacrifice another creature: You gain life equal to the sacrificed creature's toughness."
    name = new("Test Altar", text)
    t = Table([name, "Centaur Courser"])
    t.activate(name)
    assert t.life() == (23, 20) and "Centaur Courser" in t.names("graveyard")


def test_if_the_sacrificed_creature_was() -> None:
    text = "Sacrifice a creature: Draw a card. If the sacrificed creature was a Bear, "
    name = new("Test Pit", text + "you gain 3 life.", "Artifact")
    t = Table([name, "Centaur Courser", "Grizzly Bears"])
    t.activate(name, "Centaur Courser")
    assert t.life() == (20, 20) and t.drawn() == 1
    t.activate(name)
    assert t.life() == (23, 20) and t.drawn() == 2


def test_additional_cost_that_the_spell_asks_about() -> None:
    text = (
        "As an additional cost to cast this spell, sacrifice a creature.\n"
        "Test Fling deals damage equal to the sacrificed creature's power to target player."
    )
    name = new("Test Fling", text, "Instant")
    t = Table(["Centaur Courser"], [name])
    t.cast(name, OPPONENT)
    assert t.life() == (20, 17) and not t.names()


def test_all_that_were_sacrificed() -> None:
    text = (
        "As an additional cost to cast this spell, sacrifice any number of creatures.\n"
        "You gain X life, where X is the total power of the sacrificed creatures."
    )
    name = new("Test Pyre", text, "Sorcery")
    t = Table(["Centaur Courser", "Grizzly Bears", "Air Elemental"], [name])
    t.cast(name, "Centaur Courser", "Grizzly Bears")
    assert t.life() == (25, 20) and t.names() == ["Air Elemental"]
    t = Table(["Centaur Courser"], [name])
    t.cast(name)
    assert t.life() == (20, 20) and t.names() == ["Centaur Courser"]


# ---- Other costs ----


def test_instead_of_the_mana_cost() -> None:
    text = (
        "If it's not your turn, you may exile a green card from your hand rather than pay this "
        "spell's mana cost.\nYou gain 3 life."
    )
    name = new("Test Force", text, "Instant")
    t = Poor([], [name, "Grizzly Bears"], active=1)
    t.cast(name)
    assert t.life() == (23, 20) and t.names("exile") == ["Grizzly Bears"]
    # Not on your own turn, and not with a card of another color.
    assert not Poor([], [name, "Grizzly Bears"]).can_cast(name)
    assert not Poor([], [name, "Air Elemental"], active=1).can_cast(name)


def test_flash_for_more() -> None:
    text = "You may cast this spell as though it had flash if you pay {2} more to cast it."
    name = new("Test Flash", text + "\nYou gain 3 life.", "Sorcery")
    assert not Poor(["Forest"] * 3, [name], active=1).can_cast(name)
    t = Poor(["Forest"] * 4, [name], active=1)
    t.cast(name)
    assert t.life() == (23, 20) and all(c.tapped for c in t.cards())
    # When a sorcery can be cast, it costs what it says.
    t = Poor(["Forest"] * 2, [name])
    t.cast(name)
    assert t.life() == (23, 20)
