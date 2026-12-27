"""What somebody did "this way".

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import card
from test_library import OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native

PARSER = Parser(["Bear", "Goblin", "Island", "Zombie"])


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    if name not in mtg_sim.card_names():
        if "Creature" in types:
            more = {"power": "2", "toughness": "2"} | more
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


@pytest.mark.parametrize(("discarded", "lands"), [("Forest", 1), ("Runeclaw Bear", 0)])
def test_a_land_that_was_discarded(discarded: str, lands: int) -> None:
    name = new(
        "Test Reveler",
        "Discard a card. If you discard a land card this way, put it from your graveyard onto the "
        "battlefield tapped.",
    )
    t = Table([], [name, "Forest", "Runeclaw Bear"])
    before = len(t.cards())
    t.cast(name, discarded)
    assert len(t.cards()) == before + lands
    assert t.names("graveyard") == sorted([name] if lands else [name, discarded])


@pytest.mark.parametrize(("mine", "bears"), [(["Runeclaw Bear"], 1), ([], 0)])
def test_only_if_you_sacrificed_one(mine: list[str], bears: int) -> None:
    name = new(
        "Test Edict",
        "Each player sacrifices a creature of their choice. If you sacrificed a creature this way, "
        "create a 2/2 green Bear creature token.",
    )
    t = Table(mine, [name], ["Hill Giant"])
    t.cast(name)
    assert t.names(player=1) == [] and len(t.names()) == bears


def test_another_card_than_that() -> None:
    name = new(
        "Test Brew",
        "Each player sacrifices a creature of their choice. If you sacrificed a permanent this way, "
        "you may return another permanent card from your graveyard to your hand.",
    )
    t = Table(["Runeclaw Bear"], [name])
    t.cast(name)
    assert t.names("hand") == []  # There is only the one that was sacrificed.
    t = Table(["Runeclaw Bear"], [name], graveyard=["Hill Giant"])
    t.cast(name, "Hill Giant")
    assert t.names("hand") == ["Hill Giant"]


def test_as_much_as_that_card_costs() -> None:
    """The target is chosen when it is known what was discarded. [CR 603.12]"""
    name = new(
        "Test Encore",
        "Discard a card. When you discard a nonland card this way, Test Encore deals damage equal to "
        "that card's mana value to target creature or player.",
    )
    t = Table([], [name, "Hill Giant", "Forest"])
    t.cast(name, "Hill Giant", OPPONENT)
    assert t.life()[1] == 16
    t = Table([], [name, "Hill Giant", "Forest"])
    t.cast(name, "Forest")
    assert t.life()[1] == 20


def test_as_many_as_were_sacrificed() -> None:
    name = new(
        "Test Rotbelly",
        "You may sacrifice up to two creatures. When you sacrifice one or more creatures this way, "
        "each opponent sacrifices that many creatures of their choice.",
    )
    theirs = ["Hill Giant"] * 3
    t = Table(["Runeclaw Bear"] * 3, [name], theirs)
    t.cast(name, "Runeclaw Bear", "Runeclaw Bear")
    assert len(t.names()) == 1 and len(t.names(player=1)) == 1
    t = Table(["Runeclaw Bear"] * 3, [name], theirs)
    t.cast(name, yes=False)
    assert len(t.names()) == 3 and len(t.names(player=1)) == 3


def test_what_was_sacrificed_as_a_cost() -> None:
    name = new(
        "Test Gowron",
        "Sacrifice another creature: You gain 1 life. If you sacrificed a Bear this way, you draw a card.",
        "Creature — Goblin",
    )
    t = Table([name, "Runeclaw Bear", "Hill Giant", "Hill Giant"])
    t.activate(name, "Hill Giant")
    assert (t.life()[0], t.drawn()) == (21, 0)
    t.activate(name, "Runeclaw Bear")
    assert (t.life()[0], t.drawn()) == (22, 1)


@pytest.mark.parametrize(("hand", "life"), [(["Forest"], 20), ([], 23)])
def test_if_nothing_was_put(hand: list[str], life: int) -> None:
    name = new(
        "Test Prancer",
        "You may put a land card from your hand onto the battlefield. If you didn't put a card onto "
        "the battlefield this way, you gain 3 life.",
    )
    t = Table([], [name, *hand])
    t.cast(name, *hand)
    assert t.life()[0] == life


def test_you_return_it() -> None:
    """ "You" before what you do changes nothing."""
    name = new(
        "Test Bounce",
        "You draw a card, then you return a creature you control to its owner's hand.",
    )
    t = Table(["Runeclaw Bear"], [name])
    t.cast(name)
    assert "Runeclaw Bear" in t.names("hand") and t.drawn() == 1


def test_no_more_than_that_damage() -> None:
    name = new(
        "Test Technician",
        "Whenever this creature deals combat damage to a player, you may put a creature card with mana "
        "value less than or equal to that damage from your hand onto the battlefield.",
        "Creature — Goblin",
    )
    t = Table([name], ["Runeclaw Bear", "Hill Giant"])
    t.attack(name, picks=["Runeclaw Bear"])
    assert t.names("hand") == ["Hill Giant"]


@pytest.mark.parametrize(
    "text",
    [
        "Draw a card. If you discarded a card this way, draw a card.",
        "Target player discards a card. If that player sacrificed a creature this way, draw a card.",
        "Sacrifice two creatures. When you sacrifice one or more creatures this way, put a +1/+1 "
        "counter on it.",
        "Discard a card. When you discard a card this way, you may play that card instead.",
        "Put a +1/+1 counter on target creature. If you put a creature this way, draw a card.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))
