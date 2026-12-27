"""What planeswalkers say, from Oracle text to play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from typing import Any

import pytest
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(
    [
        "Mountain",
        *("Ajani", "Angel", "Bear", "Dragon", "God", "Human", "Jace", "Ninja", "Pest", "Soldier"),
        *("Spirit", "Wizard", "Zombie", "Gideon", "Nissa"),
    ]
)
WALKER = "Legendary Planeswalker — Jace"
SORCERY = "Sorcery"


def card(text: str, types: str = WALKER, **more: Any) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    if "Planeswalker" in types:
        c["loyalty"] = "4"
    return c | {"oracle_text": text} | more


def meaning(text: str, types: str = WALKER, **more: Any) -> str:
    ron = PARSER.card(card(text, types, **more))
    _native.read_cards(f"[{ron}]")
    return ron


def new(name: str, text: str, types: str = WALKER, **more: Any) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def turns_into(name: str, text: str, back: str, back_text: str, **more: Any) -> str:
    """A creature with a planeswalker on its back."""
    faces = [
        card(text, "Legendary Creature — Human", name=name),
        card(back_text, name=back, mana_cost="", color_indicator=["U"]) | more,
    ]
    whole = {"name": f"{name} // {back}", "layout": "transform", "card_faces": faces}
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(whole)}]")
    return name


def attack_it(t: Table, target: str, *names: str) -> None:
    """The active player attacks this permanent, and nobody blocks."""
    whom = t.the(target).id
    while (d := t.game.decision) and d.reason != "Attackers":
        t.game.submit(T.Choose(0))
    t.game.submit(T.Attack({t.the(n).id: whom for n in names}))
    t.to("PostcombatMain")


# ---- From a line to its meaning ----


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Test Card can be your commander.", "DeckRule(CanBeCommander)"),
        (
            '−7: You get an emblem with "Whenever you cast a spell, this emblem deals 5 damage to any '
            'target."',
            "Emblem(abilities: [Triggered(when: Casts(who: You), body: (targets: [(what: "
            "[AnyTarget])], effects: [Damage(to: Target(0), amount: N(5))]))])",
        ),
        (
            '−4: You get an emblem with "Artifact creatures you control get +1/+1" and "Artifact '
            'spells you cast cost {1} less to cast."',
            "Emblem(abilities: [Static(what: [Type(Creature), Type(Artifact), ControlledBy(You)], "
            "does: [Boost(power: N(1), toughness: N(1))]), CostChange(of: Spells(cast_by: You, "
            'what: [Type(Artifact)]), by: Less(mana: "{1}"))])',
        ),
        (
            '+2: Each opponent gets an emblem with "At the beginning of your upkeep, this emblem '
            'deals 1 damage to you."',
            "Emblem(who: Opponents, abilities: [Triggered(when: Step(step: Upkeep, whose: You), "
            "body: (effects: [Damage(to: You, amount: N(1))]))])",
        ),
        (
            "0: Until end of turn, Test Card becomes a 4/4 Human Soldier creature with "
            "indestructible that's still a planeswalker. Prevent all damage that would be dealt to "
            "him this turn.",
            "[Lasting(what: This, does: [CardTypes(types: [Creature], keep: true), Subtypes(types: "
            '["Human", "Soldier"], keep: true), Base(power: N(4), toughness: N(4)), '
            "Gain([Keyword(Indestructible)])]), Rules(rules: [Replace(would: Damage(to: [This]), "
            "does: [Prevent(None)])])]",
        ),
        # Without "still", it isn't a planeswalker then. [CR 205.1a]
        (
            "As long as Test Card has seven or more loyalty counters on him, he's a 7/7 Dragon God "
            "creature with flying and indestructible.",
            "does: [CardTypes(types: [Creature])",
        ),
        (
            "Prevent all damage that would be dealt to Test Card during your turn.",
            "Replace(would: Damage(to: [This]), only_if: TurnOf(You), does: [Prevent(None)])",
        ),
    ],
)
def test_lines(text: str, expected: str) -> None:
    assert expected in meaning(text)


def test_short_names() -> None:
    text = (
        "Whenever you gain life, put a loyalty counter on Ajani.\n"
        "−2: Create a 2/2 white Soldier creature token named Ajani's Pridemate.\n"
        "−3: Destroy target Ajani planeswalker."
    )
    ron = meaning(text, "Legendary Planeswalker — Ajani", name="Ajani Resolute")
    assert 'PutCounters(kind: "loyalty", on: This)' in ron
    assert 'name: "Ajani\'s Pridemate"' in ron
    assert 'Subtype("Ajani")' in ron
    # Only legendary cards are called by the first word of their name.
    with pytest.raises(Refused):
        meaning("When Ajani enters, draw a card.", "Creature — Human", name="Ajani Resolute")


@pytest.mark.parametrize(
    "text",
    [
        "0: Test Card becomes a Human creature with power and toughness each equal to 4.",
        "When Test Card enters, exile target creature, then return it to the battlefield transformed "
        "under its owner's control.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


# ---- In play ----


def test_an_emblem_deals_damage() -> None:
    name = new(
        "Test Pyromancer",
        '−2: You get an emblem with "Whenever you cast a spell, this emblem deals 5 damage to any '
        'target."',
        loyalty="2",
    )
    t = Table([name], ["Divination"], theirs=["Centaur Courser"])
    t.activate(name)
    assert t.names() == []
    t.cast("Divination", OPPONENT)
    assert t.life() == (20, 15)


def test_an_emblem_of_the_opponent() -> None:
    name = new(
        "Test Inferno",
        '+2: Each opponent gets an emblem with "At the beginning of your upkeep, this emblem deals 1 '
        'damage to you."',
    )
    t = Table([name])
    t.activate(name)
    assert t.the(name).loyalty == 6
    t.to("Draw")  # Of the opponent.
    assert t.life() == (20, 19)
    t.to("PostcombatMain")
    t.to("Draw")
    assert t.life() == (20, 19)


def test_a_creature_that_turns_into_a_planeswalker() -> None:
    name = turns_into(
        "Test Healer",
        "{1}: Exile Test Healer, then return her to the battlefield transformed under her owner's "
        "control. If you do, create a 2/2 black Zombie creature token.",
        "Test Necromancer",
        "+2: You gain 1 life.",
        loyalty="3",
    )
    t = Table([name])
    # Twice at once: the second time there is nothing left to exile, and no Zombie.
    [i] = t.options(T.Activate, name)
    t.game.submit(T.Choose(i))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.activate(name)
    assert t.names() == ["Test Necromancer", "Zombie Token"]
    assert t.the("Test Necromancer").loyalty == 3
    # It is a new object, so its abilities can be activated. [CR 400.7]
    t.activate("Test Necromancer")
    assert t.the("Test Necromancer").loyalty == 5 and t.life() == (21, 20)
    assert t.options(T.Activate, "Test Necromancer") == []


def test_a_planeswalker_that_fights() -> None:
    name = new(
        "Gideon Tested",
        "0: Until end of turn, Gideon becomes a 4/4 Human Soldier creature with indestructible "
        "that's still a planeswalker. Prevent all damage that would be dealt to him this turn.",
        "Legendary Planeswalker — Gideon",
    )
    t = Table([name], ["Lightning Bolt"])
    t.activate(name)
    assert t.size(name) == (4, 4) and t.keywords(name) == {"Indestructible"}
    t.cast("Lightning Bolt", name)
    assert t.the(name).loyalty == 4 and t.the(name).damage == 0
    t.attack(name)
    assert t.life() == (20, 16)
    t.to("Upkeep")
    assert t.the(name).types == {"Planeswalker"}


def test_a_planeswalker_that_is_a_creature_for_a_while() -> None:
    name = new(
        "Test Bane",
        "During your turn, as long as Test Bane has one or more loyalty counters on him, he's a 3/4 "
        "Ninja creature and has hexproof.\n+1: You gain 1 life.",
    )
    t = Table([name])
    assert t.size(name) == (3, 4) and t.keywords(name) == {"Hexproof"}
    t.activate(name)  # He has it whatever he is.
    assert dict(t.the(name).counters) == {"loyalty": 5}
    t.attack(name)
    assert t.life() == (21, 17)
    t.to("Upkeep")
    assert t.the(name).types == {"Planeswalker"} and t.keywords(name) == set()


def test_loyalty_x() -> None:
    name = new("Test Steward", "+2: Scry 2.", mana_cost="{X}{G}{U}", loyalty="X")
    t = Table([], [name])
    t.cast(name)
    n = t.the(name).loyalty
    lands = [c for c in t.cards() if c.tapped]
    assert n == len(lands) - 2 and n > 0


def test_enters_with_more_loyalty() -> None:
    name = new(
        "Test Shadow",
        "Test Shadow enters with a number of loyalty counters on him equal to the number of "
        "Mountains you control.\n+1: Scry 1.",
        loyalty="1",
    )
    t = Table([], [name])
    t.cast(name)
    assert t.the(name).loyalty == 6


def test_twice_in_a_turn() -> None:
    name = new(
        "Test Dancer",
        "Whenever you gain life, you may activate loyalty abilities of Test Dancer twice this turn "
        "rather than only once.\n+1: Scry 1.\n+2: You gain 1 life.",
    )
    t = Table([name])
    t.activate(name, nth=0)
    assert t.options(T.Activate, name) == []
    t = Table([name])
    t.activate(name, nth=1)
    t.activate(name, nth=0)
    assert t.the(name).loyalty == 7 and t.options(T.Activate, name) == []


def test_attacking_a_planeswalker() -> None:
    name = new("Test Target", "+1: Scry 1.")
    t = Table(["Centaur Courser"], theirs=[name])
    attack_it(t, name, "Centaur Courser")
    assert t.the(name).loyalty == 1 and t.life() == (20, 20)
    t = Table(["Craw Wurm"], theirs=[name])
    attack_it(t, name, "Craw Wurm")
    assert t.names(player=1) == [] and t.names("graveyard", 1) == [name]
