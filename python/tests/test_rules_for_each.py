""" "For each opponent, ...", "for each creature destroyed this way, its controller ...".

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import card
from test_library import Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native

PARSER = Parser(["Bear", "Forest", "Goblin", "Human", "Spirit"])


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def meaning(text: str, types: str = "Sorcery") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # One for each of them, and all of them are "those creatures". [CR 608.2f]
        (
            "For each opponent, gain control of up to one target creature that player controls "
            "until end of turn. Untap those creatures.",
            "targets: [(what: [Type(Creature), ControlledBy(Opponents)], min: N(0), max: N(1), "
            "each: Opponents)]",
        ),
        (
            "For each player, that player loses 1 life unless they pay {1}.",
            'ForEach(what: Players, slot: "they", do: [MayPay(who: Slot("they"), ',
        ),
        # As much at once as there are.
        (
            "Mill three cards. For each land card milled this way, you gain 2 life.",
            "GainLife(who: You, amount: Times(2, Count(Those(",
        ),
    ],
)
def test_its_meaning(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        # Nothing of that kind happens.
        "Destroy all creatures. For each creature exiled this way, its controller draws a card.",
        "Draw a card. For each creature destroyed this way, its controller draws a card.",
        # Two targets for each of them.
        "For each opponent, target player destroys target creature that player controls.",
        # Whose controller, of what was destroyed or of the target?
        "Tap target creature. For each creature destroyed this way, its controller draws a card.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


def test_its_controller_and_not_its_owner() -> None:
    """Each token goes to who controlled the creature, as it last was. [CR 608.2h]"""
    name = new(
        "Test Rampage",
        "Destroy all creatures. For each creature destroyed this way, its controller creates a "
        "1/1 white Spirit creature token with flying.",
    )
    t = Table(["Runeclaw Bear"], [name], theirs=["Runeclaw Bear", "Centaur Courser"])
    t.cast(name)
    assert t.names() == ["Spirit Token"] and t.names(player=1) == ["Spirit Token"] * 2


def test_what_stays_was_not_destroyed() -> None:
    """[CR 702.12b]"""
    stone = new("Test Stone", "Indestructible", "Creature — Bear", power="1", toughness="1")
    name = new(
        "Test Wake",
        "Destroy all creatures. For each creature destroyed this way, its controller draws a card.",
    )
    t = Table([stone, "Runeclaw Bear"], [name], theirs=[stone])
    t.cast(name)
    assert (t.names(), t.names(player=1)) == ([stone], [stone])
    assert (t.drawn(), t.drawn(1)) == (1, 0)


def test_targets_that_were_exiled() -> None:
    name = new(
        "Test Swine",
        "Exile any number of target creatures. For each creature exiled this way, its controller "
        "loses life equal to its power.",
    )
    t = Table(["Runeclaw Bear"], [name], theirs=["Centaur Courser"])
    t.cast(name, "Runeclaw Bear", "Centaur Courser")
    assert t.life() == (18, 17)
    t = Table(["Runeclaw Bear"], [name], theirs=["Centaur Courser"])
    t.cast(name, "Centaur Courser")
    assert t.life() == (20, 17) and t.names() == ["Runeclaw Bear"]


def test_discarded_before_others_were_drawn() -> None:
    """Seasoned Pyromancer counts what was discarded, and not what was drawn after it."""
    name = new(
        "Test Pyromancer",
        "Discard two cards, then draw two cards. For each nonland card discarded this way, create "
        "a 1/1 white Spirit creature token.",
    )
    t = Table([], [name, "Runeclaw Bear", "Forest"])
    t.cast(name)
    assert t.names() == ["Spirit Token"] and len(t.cards("hand")) == 2
    t = Table([], [name, "Forest", "Forest"])
    t.cast(name)
    assert t.names() == []


def test_one_target_for_each_opponent() -> None:
    name = new(
        "Test Hex",
        "For each opponent, tap up to one target creature that player controls. Put a stun counter "
        "on each of those creatures.",
    )
    t = Table(["Runeclaw Bear"], [name], theirs=["Centaur Courser"])
    t.cast(name, "Centaur Courser")
    assert t.the("Centaur Courser").tapped and not t.the("Runeclaw Bear").tapped
    t = Table(["Runeclaw Bear"], [name], theirs=["Centaur Courser"])
    t.cast(name)
    assert not t.the("Centaur Courser").tapped
