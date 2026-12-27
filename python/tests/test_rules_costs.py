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
SUBTYPES += ["Urza's", "Mine", "Tower", "Power-Plant", "Bobblehead", "Class", "Rogue", "Warlock"]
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


# ---- What costs less or more ----


def test_the_first_creature_spell_each_turn() -> None:
    text = "The first creature spell you cast each turn costs {2} less to cast."
    name = new("Test Shadow", text, "Enchantment")
    t = Poor([name, *["Forest"] * 3], ["Centaur Courser", "Grizzly Bears", "Runeclaw Bear"])
    t.cast("Centaur Courser")  # {2}{G} for {G}.
    assert sum(c.tapped for c in t.cards()) == 1
    t.cast("Grizzly Bears")  # {1}{G}, as it isn't the first.
    assert sum(c.tapped for c in t.cards()) == 3
    assert not t.can_cast("Runeclaw Bear")


def test_the_second_spell_each_turn() -> None:
    text = "The second spell you cast each turn costs {1} less to cast."
    name = new("Test Ringer", text, "Enchantment")
    t = Poor([name, *["Forest"] * 5], ["Grizzly Bears"] * 3)
    for tapped in (2, 3, 5):
        t.cast("Grizzly Bears")
        assert sum(c.tapped for c in t.cards()) == tapped


def test_an_opponents_spells_during_other_turns() -> None:
    text = "Each spell costs {3} more to cast except during its controller's turn."
    name = new("Test Grid", text, "Artifact")
    assert Poor([name, "Mountain"], ["Lightning Bolt"]).can_cast("Lightning Bolt")
    assert not Poor([name, "Mountain"], ["Lightning Bolt"], active=1).can_cast("Lightning Bolt")
    assert Poor([name, *["Mountain"] * 4], ["Lightning Bolt"], active=1).can_cast("Lightning Bolt")


def test_less_for_what_is_there() -> None:
    text = "This spell costs {X} less to cast, where X is the greatest power among creatures you control."
    name = new("Test Henge", text, "Artifact", mana_cost="{5}{G}")
    t = Poor(["Forest", "Forest", "Air Elemental"], [name])
    t.cast(name)
    assert name in t.names()
    assert not Poor(["Forest", "Forest", "Centaur Courser"], [name]).can_cast(name)


def test_more_to_target_this() -> None:
    text = "Spells your opponents cast that target Test Regent cost {2} more to cast."
    name = new("Test Regent", text)
    t = Poor(["Mountain"], ["Lightning Bolt"], [name, "Grizzly Bears"])
    t.cast("Lightning Bolt", "Grizzly Bears")
    assert t.names(player=1) == [name]
    t = Poor(["Mountain"] * 3, ["Lightning Bolt"], [name, "Grizzly Bears"])
    t.cast("Lightning Bolt", name)
    assert all(c.tapped for c in t.cards())


def test_life_for_colored_mana() -> None:
    text = (
        "As an additional cost to cast green permanent spells, you may pay 2 life. Those spells cost "
        "{G} less to cast if you paid life this way. This effect reduces only the amount of green "
        "mana you pay."
    )
    name = new("Test Defiler", text)
    t = Poor([name, "Mountain"], ["Grizzly Bears"])
    t.cast("Grizzly Bears", kicked=True)
    assert t.life() == (18, 20) and "Grizzly Bears" in t.names()
    # Not for other spells, and not for generic mana.
    assert not Poor([name], ["Grizzly Bears"]).can_cast("Grizzly Bears")
    assert not Poor([name], ["Lightning Bolt"]).can_cast("Lightning Bolt")
    t = Poor([name, "Forest", "Forest"], ["Grizzly Bears"])
    t.cast("Grizzly Bears")
    assert t.life() == (20, 20)


def test_less_for_the_abilities_of_others() -> None:
    text = (
        "Activated abilities of creatures you control cost {2} less to activate. This effect can't "
        "reduce the mana in that cost to less than one mana."
    )
    name = new("Test Grounds", text, "Enchantment")
    pump = new("Test Pump", "{2}: You gain 1 life.")
    t = Poor([name, pump, "Forest"])
    t.activate(pump)
    assert t.life() == (21, 20) and sum(c.tapped for c in t.cards()) == 1
    assert not Poor([pump, "Forest"]).options(T.Activate, pump)


def test_less_for_each_damaged_opponent() -> None:
    text = "This spell costs {1} less to cast for each opponent who was dealt damage this turn."
    name = new("Test Band", text)
    assert not Poor(["Forest"], [name]).can_cast(name)
    t = Poor(["Forest", "Mountain"], [name, "Lightning Bolt"])
    t.cast("Lightning Bolt", OPPONENT)
    t.cast(name)
    assert name in t.names()


def test_the_next_spell_and_those_until_a_turn() -> None:
    text = "{0}: The next creature spell you cast this turn costs {1} less to cast."
    name = new("Test Samurai", text, "Artifact")
    t = Poor([name, "Forest"], ["Grizzly Bears", "Runeclaw Bear"])
    t.activate(name)
    t.cast("Grizzly Bears")
    assert "Grizzly Bears" in t.names()
    text = "Until your next turn, spells your opponents cast cost {1} more to cast."
    name = new("Test Tax", text, "Sorcery")
    t = Poor(["Forest"] * 2, [name], ["Mountain"] * 2)
    t.cast(name)
    assert "Test Tax" in t.names("graveyard")


def test_changes_that_are_refused() -> None:
    for text in (
        "Spells you cast cost {1} less to cast for each target.",
        "Spells you cast cost {X} less to cast.",
        "Creature spells you cast of the chosen type cost {1} less to cast.",
        "Spells you cast that smell bad cost {1} less to cast.",
        "{T}: Spells you cast cost {1} less to cast.",
    ):
        with pytest.raises(Refused):
            PARSER.card(card(text))


def test_a_number_found_out_once() -> None:
    text = "{0}: Spells you cast this turn that are green cost {X} less to cast, where X is the "
    name = new("Test Scion", text + "number of artifacts you control.", "Artifact")
    t = Poor([name, "Forest", "Forest"], ["Centaur Courser", "Lightning Bolt"])
    t.activate(name)
    t.cast("Centaur Courser")  # {2}{G} for {1}{G}.
    assert "Centaur Courser" in t.names()


def test_how_much_was_spent() -> None:
    text = (
        "Whenever you cast a spell, if at least three mana was spent to cast it, you gain 1 life."
    )
    name = new("Test Aerie", text, "Enchantment")
    t = Table([name], ["Grizzly Bears", "Centaur Courser"])
    t.cast("Grizzly Bears")
    assert t.life() == (20, 20)
    t.cast("Centaur Courser")
    assert t.life() == (21, 20)


def test_three_different_ones() -> None:
    text = "Sacrifice a red creature, a green creature, and a Bear: You gain 5 life."
    name = new("Test Herald", text, "Artifact")
    t = Table([name, "Hill Giant", "Centaur Courser", "Runeclaw Bear"])
    t.activate(name, "Centaur Courser")
    assert t.life() == (25, 20) and t.names() == [name]
    assert not Table([name, "Hill Giant", "Runeclaw Bear"]).options(T.Activate, name)


def test_one_way_or_the_other() -> None:
    name = new("Test Shard", "{3}, {T} or {G}, {T}: You gain 1 life.", "Artifact")
    t = Poor([name, "Forest"])
    t.activate(name)
    assert t.life() == (21, 20) and all(c.tapped for c in t.cards())
    assert not Poor([name, "Mountain"]).options(T.Activate, name)


def test_a_total_to_tap() -> None:
    text = (
        "Tap any number of untapped creatures you control other than Test Whale with total power 5 "
        "or greater: You gain 1 life."
    )
    name = new("Test Whale", text)
    assert not Poor([name, "Centaur Courser"]).options(T.Activate, name)
    t = Poor([name, "Centaur Courser", "Grizzly Bears"])
    t.activate(name)
    assert t.life() == (21, 20) and sum(c.tapped for c in t.cards()) == 2
