"""Effects on permanents from Oracle text: tokens, counters, sizes, control, copies.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_library import Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_cards.parse import all_subtypes
from mtg_playtest.oracle import Texts
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(all_subtypes(Texts().cards.values()))
YOURS = "Type(Creature), ControlledBy(You)"


def card(text: str, types: str, **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def meaning(text: str, types: str = "Sorcery", **more: str) -> str:
    ron = PARSER.card(card(text, types, **more))
    _native.read_cards(f"[{ron}]")
    return ron


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


# ---- Numbers and descriptions ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("your life total", "Life(You)"),
        ("half your life total, rounded down", "Half(of: Life(You))"),
        ("2 plus the number of cards in your hand", "Sum([N(2), HandSize(You)])"),
        ("the number of cards in your hand minus 4", "Sum([HandSize(You), N(-4)])"),
        ("your devotion to black and red", "Devotion(to: [Black, Red])"),
        ("the total toughness of creatures you control", f"Toughness(All([{YOURS}]))"),
        ("the greatest power among creatures you control", f"Highest(Power, All([{YOURS}]))"),
        ("the number of colors among permanents you control", "ColorsAmong(All([ControlledBy(You)]))"),
        (
            "the number of differently named lands you control",
            "DifferentNames(All([Type(Land), ControlledBy(You)]))",
        ),
        (
            "twice the number of artifacts your opponents control",
            "Times(2, Count(All([Type(Artifact), ControlledBy(Opponents)])))",
        ),
    ],
)  # fmt: skip
def test_numbers(text: str, expected: str) -> None:
    assert f"GainLife(who: You, amount: {expected})" in meaning(f"You gain life equal to {text}.")


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("creature with mana value X or less", "Type(Creature), ManaValue(Le, X)"),
        ("creature with power or toughness 1 or less",
         "Type(Creature), OneOf([Power(Le, N(1)), Toughness(Le, N(1))])"),
        ("creature with power less than or equal to the number of Islands you control",
         'Type(Creature), Power(Le, Count(All([Subtype("Island"), ControlledBy(You)])))'),
        ("creature with no counters on it", "Type(Creature), Not(HasCounter(None))"),
        ("creature without a +1/+1 counter on it", 'Type(Creature), Not(HasCounter("+1/+1"))'),
        ("permanent that isn't an Elf or a Goblin",
         'Not(OneOf([Subtype("Elf"), Subtype("Goblin")]))'),
        ("noncreature, nonland permanent", "Not(Type(Creature)), Not(Type(Land))"),
        ("creature with trample or haste", "Type(Creature), OneOf([Has(Trample), Has(Haste)])"),
        ("permanent you own but don't control", "OwnedBy(You), Not(ControlledBy(You))"),
        ("Aura attached to a creature", 'Subtype("Aura"), AttachedTo([Type(Creature)])'),
    ],
)  # fmt: skip
def test_descriptions(text: str, expected: str) -> None:
    assert f"(what: [{expected}])" in meaning(
        f"Destroy target {text}.", mana_cost="{X}{B}" if "X" in text else "{B}"
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Whenever this creature deals combat damage to a player, destroy target artifact that "
            "player controls.",
            "(what: [Type(Artifact), ControlledBy(TriggeringOther)])",
        ),
        (
            "Whenever this creature attacks, tap target creature defending player controls.",
            "(what: [Type(Creature), ControlledBy(Defender)])",
        ),
        # The spell that was cast, and not the creature that it is for.
        (
            "Whenever you cast a noncreature spell, target creature gets +X/+0 until end of turn, "
            "where X is that spell's mana value.",
            "Boost(power: ManaValue(Triggering))",
        ),
        (
            "Whenever you cast a spell, this creature deals damage equal to that spell's mana value "
            "to target creature.",
            "Damage(to: Target(0), amount: ManaValue(Triggering))",
        ),
    ],
)
def test_whose_and_which(text: str, expected: str) -> None:
    assert expected in meaning(text, "Creature — Bear")


@pytest.mark.parametrize(
    "text",
    [
        # Nobody defends.
        "When this creature enters, tap target creature defending player controls.",
        "When this creature enters, destroy target creature that player controls.",
        "When this creature enters, you gain life equal to that spell's mana value.",
        # Less than nothing isn't a bonus, which the format can't say. [CR 107.1b]
        "Target creature gets -X/-X until end of turn, where X is 7 minus the number of cards in "
        "your hand.",
        "Destroy target creature. Destroy target creature. You gain life equal to that creature's "
        "power.",
    ],
)
def test_which_is_not_clear(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Creature — Bear" if text.startswith("When") else "Sorcery"))


def test_a_number_that_is_a_difference() -> None:
    wisdom = new(
        "Test Difference", "You gain life equal to the number of cards in your hand minus 3."
    )
    # Less than nothing is nothing. [CR 107.1b]
    for hand, gained in ((["Forest"] * 5, 2), (["Forest"], 0)):
        t = Table(hand=[wisdom, *hand])
        before, _ = t.life()
        t.cast(wisdom)
        assert t.life()[0] == before + gained


def test_destroys_only_what_is_described() -> None:
    small = new("Test Small", "Destroy target creature with power or toughness 1 or less.")
    wall = new("Test Wall", "Defender", "Creature — Wall", power="0", toughness="5")
    t = Table(hand=[small], theirs=[wall, "Grizzly Bears"])
    t.cast(small, wall)
    assert t.names(player=1) == ["Grizzly Bears"]
    # A creature that is neither can't be a target, so the spell can't be cast.
    t = Table(hand=[small], theirs=["Grizzly Bears"])
    assert not t.options(T.Cast, small)
