"""What somebody can prevent, and what depends on whether anybody does something.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import card
from test_library import Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native

PARSER = Parser(["Aura", "Bear", "Demon", "Forest", "Goblin", "Human"])


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def meaning(text: str, types: str = "Sorcery") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "Destroy target creature unless its controller pays 3 life.",
            "Sorcery",
            "MayPay(who: Controller(Target(0)), cost: [Life(N(3))], or_else: [Destroy(Target(0))])",
        ),
        (
            "Target opponent loses 5 life unless they discard a card.",
            "Sorcery",
            "or_else: [LoseLife(who: Target(0), amount: N(5))]",
        ),
        # Than the enchanted one, and not than the Aura.
        (
            "Enchant creature\nAt the beginning of the upkeep of enchanted creature's controller, "
            "destroy that creature unless they sacrifice another creature.",
            "Enchantment — Aura",
            "Not(Among(Host(This)))",
        ),
        (  # Not whoever controls the token, which there is only if they don't pay.
            "Whenever a creature an opponent controls attacks, create a 3/3 red Goblin creature token "
            "unless that creature's controller pays {3}.",
            "Enchantment",
            'MayPay(who: Controller(Triggering), cost: [Mana("{3}")], or_else: [Create(',
        ),
    ],
)
def test_its_meaning(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    "text",
    [
        # Of two, which one is prevented?
        "Draw a card and destroy target creature unless its controller pays {2}.",
        # A target for what would prevent it.
        "Draw a card unless target opponent destroys target creature.",
        # Two each time, or one of them.
        "Any player may sacrifice a creature. If a player does, that creature's controller draws a card.",
        # As many as there are, and it isn't said what "can't" is then.
        "Sacrifice two creatures. If you can't, you lose 3 life.",
        # Nobody was asked.
        "Draw a card. If a player does, you lose 3 life.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


def test_unless_any_player_pays() -> None:
    """Rhystic Tutor's wording."""
    name = new("Test Rhystic", "Unless any player pays {2}, draw two cards.")
    for pays, drawn in (True, 0), (False, 2):
        t = Table([], [name])
        t.cast(name, yes=pays)
        assert t.drawn() == drawn


def test_if_no_one_does() -> None:
    """Browbeat: each player in turn order can take the damage, even if somebody did."""
    name = new(
        "Test Browbeat",
        "Any player may have ~ deal 5 damage to them. If no one does, target player draws three "
        "cards.".replace("~", "Test Browbeat"),
    )
    t = Table([], [name])
    t.cast(name, yes=False)
    assert (t.life(), t.drawn()) == ((20, 20), 3)
    t = Table([], [name])
    t.cast(name, yes=True)
    assert (t.life(), t.drawn()) == ((15, 15), 0)


def test_if_a_player_does() -> None:
    """Desecration Demon: one counter, and only if somebody has a creature to sacrifice."""
    name = new(
        "Test Bargain",
        "Any opponent may sacrifice a creature of their choice. If a player does, you gain 3 life "
        "and draw a card.",
    )
    for theirs, yes, life, drawn, left in (
        (["Runeclaw Bear"], True, 23, 1, []),
        (["Runeclaw Bear"], False, 20, 0, ["Runeclaw Bear"]),
        ([], True, 20, 0, []),
    ):
        t = Table(["Centaur Courser"], [name], theirs=theirs)
        t.cast(name, yes=yes)
        assert (t.life(), t.drawn()) == ((life, 20), drawn)
        assert t.names() == ["Centaur Courser"] and t.names(player=1) == left


def test_if_they_cant() -> None:
    """[CR 609.3]"""
    name = new(
        "Test Despair",
        "Target opponent sacrifices a creature of their choice. If they can't, they lose 2 life "
        "and you draw a card.",
    )
    t = Table([], [name], theirs=["Runeclaw Bear"])
    t.cast(name)
    assert (t.names(player=1), t.life(), t.drawn()) == ([], (20, 20), 0)
    t = Table(["Centaur Courser"], [name])
    t.cast(name)
    assert (t.names(), t.life(), t.drawn()) == (["Centaur Courser"], (20, 18), 1)


def test_each_who_cant() -> None:
    name = new("Test Edict", "Each player sacrifices a creature. If they can't, they lose 3 life.")
    t = Table(["Centaur Courser"], [name])
    t.cast(name)
    assert (t.names(), t.life()) == ([], (20, 17))


def test_if_there_is_none_to_put() -> None:
    name = new(
        "Test Forager",
        "Mill a card. Put a land card from among the milled cards into your hand. If you can't, "
        "create a Treasure token.",
    )
    for library, hand, made in (
        ({"Forest": 5}, 1, []),
        ({"Runeclaw Bear": 5}, 0, ["Treasure Token"]),
    ):
        t = Table([], [name], library=library)
        t.cast(name)
        assert (len(t.cards("hand")), t.names()) == (hand, made)
