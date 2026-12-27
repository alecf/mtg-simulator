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


# ---- Tokens ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Create twice X 1/1 green Squirrel creature tokens.",
         'Create(count: Times(2, X), token: New(colors: [Green], types: [Creature], subtypes: ["Squirrel"]'),
        ("Create a tapped Powerstone token.", "Create(token: Named(Powerstone), tapped: true)"),
        ("Create a Tarmogoyf token.", 'Create(token: OfCard("Tarmogoyf"))'),
        ("Create two 1/1 white Soldier creature tokens that are attacking.",
         "power: N(1), toughness: N(1)), combat: Attacking())"),
        ("Create a Food token for each creature you control.",
         f"Create(count: Count(All([{YOURS}])), token: Named(Food))"),
        ("Create two Food tokens for each creature you control.",
         f"Create(count: Times(2, Count(All([{YOURS}]))), token: Named(Food))"),
        ("For each creature you control, create a token that's a copy of it.",
         f"Create(token: CopyOf(of: All([{YOURS}])))"),
        ("Target opponent creates two tokens that are copies of target creature you control.",
         "Create(who: Target(0), count: N(2), token: CopyOf(of: Target(1)))"),
    ],
)  # fmt: skip
def test_tokens(text: str, expected: str) -> None:
    assert expected in meaning(text, mana_cost="{X}{G}" if "X" in text else "{G}")


def test_a_token_that_much() -> None:
    """ "That many" is the damage dealt, and none is created without any."""
    elf = new("Test Lord", "Whenever this creature deals combat damage to a player, create that many "
              "1/1 green Elf Warrior creature tokens.", "Creature — Elf", power="3", toughness="3")  # fmt: skip
    for attackers in ([elf], []):
        t = Table([elf])
        t.attack(*attackers)
        assert t.names().count("Elf Warrior Token") == 3 * len(attackers)


def test_two_tokens_with_different_abilities() -> None:
    wurms = new("Test Wurms", "Create a 3/3 colorless Phyrexian Wurm artifact creature token with "
                "deathtouch and a 3/3 colorless Phyrexian Wurm artifact creature token with lifelink.")  # fmt: skip
    t = Table(hand=[wurms])
    t.cast(wurms)
    assert t.names() == ["Phyrexian Wurm Token"] * 2


def test_a_food_or_a_treasure() -> None:
    either = new("Test Either", "Create a Food token or a Treasure token.")
    t = Table(hand=[either])
    t.cast(either)
    assert t.names() in (["Food"], ["Treasure"], ["Food Token"], ["Treasure Token"])


# ---- Copies ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # All of its creature types and colors are said, or some are added. [CR 205.1a, 205.1b]
        ("it's a 1/1 green Frog",
         '[Is([Subtypes(types: ["Frog"]), Colors(colors: [Green]), Base(power: N(1), toughness: N(1))])]'),
        ("it's a 4/4 black Zombie in addition to its other colors and types",
         '[Is([Subtypes(types: ["Zombie"], keep: true), Colors(colors: [Black], keep: true), '
         "Base(power: N(4), toughness: N(4))])]"),
        ("it isn't legendary, is an artifact in addition to its other types, and has myriad",
         "[Is([Supertypes(lose: [Legendary]), CardTypes(types: [Artifact], keep: true), "
         "Gain([Keyword(Myriad)])])]"),
        ("its name is Mishra's Warform and it has flying and this ability",
         '[Is([Name("Mishra\'s Warform"), Gain([Keyword(Flying)])]), ThisAbility]'),
        ("it's an artifact and it loses all other card types", "[Is([CardTypes(types: [Artifact])])]"),
        ("it doesn't copy that creature's color", "[KeepsColor]"),
    ],
)  # fmt: skip
def test_exceptions(text: str, expected: str) -> None:
    found = meaning(f"{{1}}: This creature becomes a copy of target creature, except {text}.",
                    "Creature — Bear")  # fmt: skip
    assert f"BecomeCopy(of: Target(0), except: {expected})" in found


def test_becoming_a_copy_for_a_turn() -> None:
    shifter = new("Test Shifter", "{1}: This creature becomes a copy of target creature until end of "
                  "turn, except it's 7/5 and it has flying.", "Creature — Shapeshifter")  # fmt: skip
    t = Table([shifter], theirs=["Grizzly Bears"])
    t.activate(shifter, "Grizzly Bears")
    [copy] = [c for c in t.cards() if c.name == "Grizzly Bears"]
    assert (copy.power, copy.toughness) == (7, 5)
    t.to("Upkeep")
    assert t.size(shifter) == (2, 2)


def test_copying_a_spell() -> None:
    twin = new("Test Twin", "{1}: Copy target instant or sorcery spell you control. You may choose new "
               "targets for the copy.", "Artifact")  # fmt: skip
    gain = new("Test Gain", "You gain 3 life.", "Instant")
    t = Table([twin], [gain])
    before, _ = t.life()
    t.game.submit(T.Choose(t.options(T.Cast, gain)[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.activate(twin)
    assert t.life()[0] == before + 6
    # Without a spell there is no target.
    assert not Table([twin]).options(T.Activate, twin)


@pytest.mark.parametrize(
    "text",
    [
        "Create a 1/1 Soldier.",
        # How it is rounded isn't said.
        "Create half X Food tokens.",
        "Create a number of Food tokens.",
        # Who defends?
        "Create a 1/1 white Soldier creature token that's tapped and attacking that player.",
        "Create a token that's a copy of it.",
        "Create a token that's a copy of target creature, except it's shiny.",
        "Create a token that's a copy of target creature, except it's an artifact in addition to its "
        "other types and it loses all other card types.",
        "Copy it.",
        "Copy that spell.",
        "Copy target instant spell of your choice.",
    ],
)
def test_no_such_tokens_or_copies(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery", mana_cost="{X}{R}"))
