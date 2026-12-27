"""Keywords and abilities that something is given, loses, or is asked about, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import json
from typing import Any

import pytest
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(
    [
        "Angel",
        "Aura",
        "Bear",
        "Clue",
        "Construct",
        "Demon",
        "Dragon",
        "Elemental",
        "Elf",
        "Equipment",
        "Forest",
        "Frog",
        "Gargoyle",
        "Goblin",
        "Hamster",
        "Human",
        "Island",
        "Mercenary",
        "Mountain",
        "Pest",
        "Planet",
        "Sliver",
        "Soldier",
        "Spirit",
        "Swamp",
        "Treefolk",
        "Vampire",
        "Vehicle",
        "Wall",
        "Warrior",
        "Zombie",
        "Eldrazi",
    ]
)
YOURS = "[Type(Creature), ControlledBy(You)]"
HOST = "[Among(Host(This))]"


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


# ---- From a line to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Enchanted creature gets +1/+1 and is goaded.",
            f"Static(what: {HOST}, does: [Boost(power: N(1), toughness: N(1)), Goaded])",
        ),
        (
            "Creatures you control have ward {2}.",
            f'Static(what: {YOURS}, does: [Gain([Named(word: Ward, cost: [Mana("{{2}}")])])])',
        ),
        (
            "As long as you control an Island, this creature has flying and can't be blocked.",
            'Static(what: [This], only_if: Exists([Subtype("Island"), ControlledBy(You)]), '
            "does: [Gain([Keyword(Flying)])]), Cant(what: Block(whom: [This]), "
            'only_if: Exists([Subtype("Island"), ControlledBy(You)]))',
        ),
        (
            "This creature can't attack or block unless you control another Bear.",
            "Cant(what: Attack(what: [This]), "
            'only_if: Not(Exists([Subtype("Bear"), ControlledBy(You), Other])))',
        ),
        (
            "This creature can block creatures with shadow as though it had shadow.",
            "BlockAsThough(what: [This], whom: [Has(Shadow)], keyword: Shadow, has: true)",
        ),
        (
            "Creatures you control with defender can attack as though they didn't have defender.",
            "AttackAsThough(what: [Type(Creature), ControlledBy(You), Has(Defender)], "
            "lacks: Defender)",
        ),
        (
            "Artifact spells you cast have convoke.",
            "AsCast(of: Spells(cast_by: You, what: [Type(Artifact)]), "
            "gain: [Gain([Keyword(Convoke)])])",
        ),
        (
            "{1}{U}: This creature gains flying until end of turn. Activate only during your upkeep "
            "and only once.",
            "only_if: AllOf([TurnOf(You), During(Upkeep)]), once: true",
        ),
        (
            "{T}: Draw a card. Activate only as a sorcery and only if you control no creatures.",
            "sorcery_speed: true, only_if: Not(Exists([Type(Creature), ControlledBy(You)]))",
        ),
        (
            "When this creature enters, gain control of target creature for as long as you control "
            "this creature.",
            "Lasting(what: Target(0), does: [Control(You)], "
            "until: While(Exists([This, ControlledBy(You)])))",
        ),
        # What it is about, not the source or what made it trigger.
        (
            "When this creature enters, if enchanted creature is red, tap it.",
            "only_if: Is(Host(This), [Color(Red)]), body: (effects: [Tap(Host(This))])",
        ),
        (
            "Whenever a creature you control enters, if this creature isn't tapped, it gains "
            "flying until end of turn.",
            "[Lasting(what: This, does: [Gain([Keyword(Flying)])])]",
        ),
        # The card that came back is another object. [CR 400.7]
        (
            "When this creature dies, return it to the battlefield under its owner's control and "
            "suspect it.",
            'under: Owner, slot: "made"), Act(act: Suspect, what: Slot("made"))',
        ),
    ],
)
def test_lines(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "Create two 2/2 red Soldier creature tokens with firebending 1.",
            "abilities: [Named(word: Firebending, n: N(1))]",
        ),
        (
            'Create a colorless Vehicle artifact token named Cart with crew 1 and "This token '
            'attacks each combat if able."',
            "abilities: [Named(word: Crew, n: N(1)), Must(what: Attack(what: [This]))]",
        ),
        (
            "Create a 4/4 Dragon creature token named Test Dragon that's all colors.",
            'name: "Test Dragon", colors: [White, Blue, Black, Red, Green], types: [Creature]',
        ),
        (
            "Create Boo, a legendary 1/1 red Hamster creature token with trample and haste.",
            'name: "Boo", colors: [Red], supertypes: [Legendary]',
        ),
        # Only tokens are Scions. [CR 205.3m]
        (
            'Create a 1/1 colorless Eldrazi Scion creature token. It has "Sacrifice this token: '
            'Add {C}."',
            "abilities: [Activated(cost: [Sacrifice(what: [This])], "
            "body: (effects: [AddMana([Colorless])]))]",
        ),
        (
            "Destroy target black or red creature with flying.",
            "[Type(Creature), OneOf([Color(Black), Color(Red)]), Has(Flying)]",
        ),
        # Only the creature has to fly, but all of them have a mana value.
        (
            "Destroy target artifact, enchantment, or creature with flying.",
            "[OneOf([Type(Artifact), Type(Enchantment), AllOf([Type(Creature), Has(Flying)])])]",
        ),
        (
            "Destroy target creature or planeswalker with mana value 3 or less.",
            "[OneOf([Type(Creature), Type(Planeswalker)]), ManaValue(Le, N(3))]",
        ),
    ],
)
def test_spells(text: str, expected: str) -> None:
    assert expected in meaning(text, "Sorcery")


@pytest.mark.parametrize(
    "text",
    [
        # Which one is "it"?
        "When this creature enters, put a +1/+1 counter on target creature. It gains haste until "
        "end of turn.",
        # The engine doesn't tell the kinds of landwalk apart.
        "Creatures with islandwalk can be blocked as though they didn't have islandwalk.",
        "Target creature loses islandwalk until end of turn.",
        # Not the artifacts that come later. [CR 611.2c]
        "When this creature enters, tap all other artifacts. They don't untap during their "
        "controllers' untap steps for as long as this creature remains tapped.",
        # They aren't what they were called any more.
        "When this creature enters, gain control of all artifacts your opponents control until end "
        "of turn. Untap them.",
        "When this creature enters, tap all untapped creatures. Those creatures gain haste until "
        "end of turn.",
        # Which rules there are for "them" would change as others enter.
        "When this creature enters, goad all creatures your opponents control. Until your next "
        "turn, those creatures can't block.",
        # What its power counts for isn't something the engine has for Mounts and Vehicles.
        'When this creature enters, create a 1/1 colorless Pilot creature token with "This token '
        'saddles Mounts and crews Vehicles as though its power were 2 greater."',
        "Creature spells you cast have hexproof.",
        'Enchanted creature has "This creature sneezes."',
        "{T}: Draw a card. Activate only during the full moon.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text))


# ---- In play ----


def _seen(t: Table) -> list[dict[str, Any]]:
    found = json.loads(t.game._game.observe(0))["battlefield"]
    return [o["chars"] for o in found]


def test_a_choice_of_keywords() -> None:
    name = new(
        "Test Choice",
        "{1}: This creature gains your choice of flying or lifelink until end of turn.",
    )
    t = Table([name], theirs=["Centaur Courser"])
    t.activate(name)
    assert len(t.keywords(name) & {"Flying", "Lifelink"}) == 1
    t.to("Upkeep")
    assert not t.keywords(name)


def test_protection_from_a_chosen_color() -> None:
    new(
        "Test Ward",
        "Target creature you control gains protection from the color of your choice until end of "
        "turn.",
        "Instant",
    )
    t = Table(["Runeclaw Bear"], ["Test Ward", *["Lightning Bolt"] * 5])
    before = [a for o in _seen(t) if o["name"] == "Runeclaw Bear" for a in o["abilities"]]
    t.cast("Test Ward", "Runeclaw Bear")
    after = [a for o in _seen(t) if o["name"] == "Runeclaw Bear" for a in o["abilities"]]
    assert not before and "Protection" in str(after)


def test_losing_all_abilities_and_getting_others() -> None:
    new(
        "Test Frog",
        "Until end of turn, target creature loses all abilities, becomes a blue Frog with base "
        "power and toughness 1/1, and gains haste.",
        "Instant",
    )
    t = Table(["Air Elemental"], ["Test Frog"])
    t.cast("Test Frog", "Air Elemental")
    assert t.size("Air Elemental") == (1, 1) and t.keywords("Air Elemental") == {"Haste"}
    t.to("Upkeep")
    assert t.size("Air Elemental") == (4, 4) and t.keywords("Air Elemental") == {"Flying"}


def test_an_aura_that_takes_and_gives() -> None:
    new(
        "Test Curse",
        "Enchant creature\nEnchanted creature loses all other abilities, has base power and "
        "toughness 0/4, and has defender.",
        "Enchantment — Aura",
    )
    t = Table(["Air Elemental"], ["Test Curse"])
    t.cast("Test Curse", "Air Elemental")
    assert t.size("Air Elemental") == (0, 4) and t.keywords("Air Elemental") == {"Defender"}


def test_a_land_that_becomes_a_creature() -> None:
    name = new(
        "Test Manland",
        "{T}: Add {G}.\n{1}: Until end of turn, this land becomes a 3/3 green Elemental creature "
        "with vigilance. It's still a land.",
        "Land",
    )
    t = Table([name])
    t.activate(name)
    assert t.size(name) == (3, 3) and t.keywords(name) == {"Vigilance"}
    [seen] = [o for o in _seen(t) if o["name"] == name]
    assert {"Land", "Creature"} <= set(seen["types"])
    t.attack(name)
    assert t.life() == (20, 17)
    t.to("Upkeep")
    assert [o["types"] for o in _seen(t) if o["name"] == name] == [["Land"]]


def test_attacking_despite_defender() -> None:
    name = new(
        "Test Wall",
        "Defender\n{1}: This creature gets +1/-1 until end of turn and can attack this turn as "
        "though it didn't have defender.",
        "Creature — Wall",
    )
    t = Table([name])
    t.activate(name)
    assert t.size(name) == (3, 1)
    t.attack(name)
    assert t.life() == (20, 17)


def test_attacking_despite_defender_on_a_condition() -> None:
    name = new(
        "Test Guard",
        "Defender\nAs long as you control another Bear, this creature can attack as though it "
        "didn't have defender.",
        "Creature — Wall",
    )
    t = Table([name, "Runeclaw Bear"])
    t.attack(name)
    assert t.life() == (20, 18)
    t = Table([name])
    with pytest.raises((ValueError, AssertionError)):
        t.attack(name)


def test_what_was_made_gains_haste() -> None:
    new(
        "Test Rally",
        "Create two 1/1 red Goblin creature tokens. They gain haste until end of turn.",
        "Sorcery",
    )
    t = Table(["Goblin Piker"], ["Test Rally"])
    t.cast("Test Rally")
    assert t.names().count("Goblin Token") == 2
    given = [o["abilities"] for o in _seen(t) if o["name"] == "Goblin Token"]
    assert given == [[{"Keyword": "Haste"}]] * 2
    assert not t.keywords("Goblin Piker")
    t.to("Upkeep")
    assert [o["abilities"] for o in _seen(t) if o["name"] == "Goblin Token"] == [[], []]


def test_a_token_with_a_quoted_ability() -> None:
    new(
        "Test Pests",
        'Create a 1/1 black and green Pest creature token with "When this token dies, you gain 1 '
        'life."',
        "Sorcery",
    )
    t = Table([], ["Test Pests", "Lightning Bolt"])
    t.cast("Test Pests")
    t.cast("Lightning Bolt", "Pest Token")
    assert t.names() == [] and t.life() == (21, 20)


def test_creatures_that_are_given_a_mana_ability() -> None:
    name = new("Test Rite", 'Creatures you control have "{T}: Add {G}."', "Enchantment")
    t = Table([name, "Runeclaw Bear"], theirs=["Centaur Courser"])
    assert [bool(o["abilities"]) for o in _seen(t) if o["name"] == "Runeclaw Bear"] == [True]
    assert [bool(o["abilities"]) for o in _seen(t) if o["name"] == "Centaur Courser"] == [False]


def test_it_comes_back_when_it_dies() -> None:
    new(
        "Test Malice",
        'Until end of turn, target creature gets +2/+0 and gains "When this creature dies, return '
        "it to the battlefield tapped under its owner's control.\"",
        "Instant",
    )
    t = Table(["Runeclaw Bear"], ["Test Malice", "Lightning Bolt", "Lightning Bolt"])
    t.cast("Test Malice", "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (4, 2)
    t.cast("Lightning Bolt", "Runeclaw Bear")
    assert t.size("Runeclaw Bear") == (2, 2) and t.the("Runeclaw Bear").tapped
    # It is a new object without the ability.
    t.cast("Lightning Bolt", "Runeclaw Bear")
    assert t.names() == []


def test_flashback_for_its_mana_cost() -> None:
    new(
        "Test Mage",
        "When this creature enters, target instant or sorcery card in your graveyard gains "
        "flashback until end of turn. The flashback cost is equal to its mana cost.",
    )
    t = Table([], ["Test Mage"], graveyard=["Divination", "Lightning Bolt"])
    assert t.options(T.Cast, "Divination") == []
    t.cast("Test Mage", "Divination")
    assert t.options(T.Cast, "Lightning Bolt") == []
    t.cast("Divination")
    assert t.drawn() == 2 and t.names("exile") == ["Divination"]


def test_an_emblem() -> None:
    name = new(
        "Test Walker",
        '−2: You get an emblem with "Creatures you control get +2/+2 and have flying."',
        "Legendary Planeswalker",
        loyalty="2",
    )
    t = Table([name, "Runeclaw Bear"], theirs=["Centaur Courser"])
    t.activate(name)
    assert t.names() == ["Runeclaw Bear"]
    assert t.size("Runeclaw Bear") == (4, 4) and t.keywords("Runeclaw Bear") == {"Flying"}
    assert t.size("Centaur Courser") == (3, 3)


def test_spells_that_have_cascade() -> None:
    name = new("Test Nexus", "Creature spells you cast have cascade.", "Enchantment")
    t = Table([name], ["Centaur Courser"], library={"Runeclaw Bear": 5})
    t.cast("Centaur Courser", "Runeclaw Bear")
    assert t.names() == ["Centaur Courser", "Runeclaw Bear", name]


def test_spells_that_have_convoke() -> None:
    name = new("Test Engineer", "Creature spells you cast have convoke.")
    t = Table([name], ["Centaur Courser"])
    t.cast("Centaur Courser")
    assert "Centaur Courser" in t.names()
    # One of the creatures paid for the last of the mana.
    assert t.the(name).tapped


def test_control_for_as_long_as() -> None:
    name = new(
        "Test Thief",
        "When this creature enters, gain control of target creature for as long as you control "
        "this creature.",
    )
    t = Table([], [name, "Lightning Bolt"], theirs=["Centaur Courser"])
    t.cast(name, "Centaur Courser")
    assert "Centaur Courser" in t.names()
    t.cast("Lightning Bolt", name)
    assert t.names() == [] and t.names(player=1) == ["Centaur Courser"]


def test_flash_on_a_condition() -> None:
    name = new("Test Wurm", "Test Wurm has flash as long as you control an Elf.")
    for mine, times in (["Llanowar Elves"], 1), ([], 0):
        t = Table(mine, [name], active=1)
        while t.game.decision is None or t.game.decision.player != 0:
            t.game.submit(T.Choose(0))
        assert len(t.options(T.Cast, name)) == times


def test_only_the_creature_has_to_fly() -> None:
    new("Test Wings", "Destroy target artifact or creature with flying.", "Instant")
    t = Table([], ["Test Wings"], theirs=["Mind Stone", "Air Elemental", "Centaur Courser"])
    t.cast("Test Wings", "Mind Stone")
    assert t.names(player=1) == ["Air Elemental", "Centaur Courser"]
    t = Table([], ["Test Wings"], theirs=["Air Elemental", "Centaur Courser"])
    t.cast("Test Wings")
    assert t.names(player=1) == ["Centaur Courser"]


def test_giving_something_away() -> None:
    new("Test Gift", "Target opponent gains control of target permanent you control.", "Sorcery")
    t = Table(["Runeclaw Bear"], ["Test Gift"])
    t.cast("Test Gift", OPPONENT, "Runeclaw Bear")
    assert t.names() == [] and t.names(player=1) == ["Runeclaw Bear"]
