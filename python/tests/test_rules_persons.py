"""Everything that "you" can do, done by somebody else: "its controller", "each opponent", "they".

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_keywords_given import card
from test_library import Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import _native
from mtg_sim import types as T

PARSER = Parser(["Angel", "Bear", "Forest", "Goblin", "Orc", "Army", "Soldier", "Vampire"])
THEY = 'Slot("they")'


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
        (
            "Target player reveals their hand, then discards a card.",
            "Reveal(what: All([In(Hand), OwnedBy(Target(0))])), Discard(who: Target(0))",
        ),
        # All at once where it can be. [CR 101.4]
        (
            "Each player discards their hand, then draws seven cards.",
            "Discard(who: Players, these: All([In(Hand)])), Draw(who: Players, count: N(7))",
        ),
        (
            "Each player searches their library for a basic land card, puts it onto the battlefield,"
            " then shuffles.",
            'Search(who: Players, what: [Type(Land), Supertype(Basic)], slot: "it"), '
            'Move(what: Slot("it"), to: Battlefield, under: Owner), Shuffle(who: Players)',
        ),
        # A number of their own for each of them.
        (
            "Each opponent loses 1 life for each creature card in their graveyard.",
            'ForEach(what: Opponents, slot: "each", do: [LoseLife(who: Slot("each"), amount: '
            'Count(All([Type(Creature), In(Graveyard), OwnedBy(Slot("each"))])))])',
        ),
        # Who is who.
        (
            "Target opponent loses 2 life and you gain 2 life.",
            "LoseLife(who: Target(0), amount: N(2)), GainLife(who: You, amount: N(2))",
        ),
        (
            "Target player discards two cards. If you control a Vampire, that player loses 2 life.",
            "Discard(who: Target(0), count: N(2)), "
            'If(cond: Exists([Subtype("Vampire"), ControlledBy(You)]), '
            "then: [LoseLife(who: Target(0), amount: N(2))])",
        ),
        (
            "Target player mills three cards. Then amass Orcs X, where X is the number of creature "
            "cards in that player's graveyard.",
            'Act(act: Amass, kind: "Orc", count: Count(All([Type(Creature), In(Graveyard), '
            "OwnedBy(Target(0))])))",
        ),
        (
            "Target opponent may pay {2}. If they don't, you draw a card.",
            'MayPay(who: Target(0), cost: [Mana("{2}")], or_else: [Draw(who: You)])',
        ),
        # Which player.
        (
            "Destroy target land. That land's controller loses 2 life.",
            "LoseLife(who: Controller(Target(0)), amount: N(2))",
        ),
        (
            "Each opponent who controls a creature loses 2 life.",
            "LoseLife(who: Those(Opponents, [Controls([Type(Creature)], Ge, N(1))]), amount: N(2))",
        ),
        (
            "You draw two cards, then each other player draws a card.",
            "Draw(who: All([Player, Not(Among(You))]))",
        ),
    ],
)
def test_its_meaning(text: str, expected: str) -> None:
    assert expected in meaning(text)


@pytest.mark.parametrize(
    "text",
    [
        # Whose turn is it to do that?
        "Its controller draws a card.",
        "Destroy target creature. Target player draws a card. That creature's controller draws "
        "a card and that player's owner discards one.",
        # Nothing says what it is.
        "Each opponent frobs a card.",
        # Under whose control that is can't be said yet.
        "Target opponent puts target creature card from your graveyard onto the battlefield under "
        "their control.",
        # Two things that are chosen at once, but only one of them is about them.
        "Target player who frobs loses 2 life.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(card(text, "Sorcery"))


def test_other_than_who_did_it() -> None:
    def who(event: str) -> str:
        return meaning(f"Whenever {event}, each other player draws a card.", "Enchantment")

    assert "Not(Among(You))" in who("you cast a spell")
    assert "Not(Among(TriggeringPlayer))" in who("a player casts a spell")


def test_its_controller_and_not_you() -> None:
    name = new("Test Path", "Destroy target creature. Its controller draws two cards.")
    t = Table([], [name], theirs=["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert (t.drawn(), t.drawn(1)) == (0, 2)
    t = Table(["Runeclaw Bear"], [name])
    t.cast(name, "Runeclaw Bear")
    assert (t.drawn(), t.drawn(1)) == (2, 0)


def test_they_pay_or_you_get_something() -> None:
    name = new(
        "Test Tithe",
        "Whenever an opponent casts a spell, that player may pay {2}. If the player doesn't, you "
        "gain 3 life.",
        "Enchantment",
    )
    for pays, life in (True, 20), (False, 23):
        t = Table([name], their_hand=["Runeclaw Bear"], active=1)
        d = t.game.decision
        assert d and d.player == 1
        i = next(i for i, o in enumerate(t.game.decision.kind.options) if isinstance(o, T.Cast))  # type: ignore[union-attr]
        t.game.submit(T.Choose(i))
        t.settle(yes=pays)
        assert t.life() == (life, 20)


def test_each_decides_before_anything_happens() -> None:
    """[CR 101.4]: what the first player puts onto the battlefield isn't there yet when the second
    one chooses."""
    name = new(
        "Test Tell", "Each player may put a creature card from their hand onto the battlefield."
    )
    t = Table([], [name, "Runeclaw Bear"], their_hand=["Centaur Courser"])
    t.game.submit(T.Choose(t.options(T.Cast, name)[0]))
    asked = []
    while (d := t.game.decision) and (d.reason != "Priority" or t.game.observe(0).stack):
        if isinstance(d.kind, T.SelectObjects):
            asked.append((d.player, t.names()))
            t.game.submit(T.Select(d.kind.candidates[:1]))
        elif d.reason == "Priority":
            t.game.submit(T.Choose(0))
        else:
            t.answer([], True, False)
    assert asked == [(0, []), (1, [])]
    assert t.names() == ["Runeclaw Bear"] and t.names(player=1) == ["Centaur Courser"]
    # The second player has nothing to put there, and nothing of the first one's is moved again.
    t = Table([], [name, "Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names() == ["Runeclaw Bear"] and t.names(player=1) == []


def test_only_who_wants_to() -> None:
    name = new("Test Wheel", "Each player may discard their hand and draw three cards.")
    for wants, drawn, left in (True, 3, 3), (False, 0, 1):
        t = Table([], [name, "Runeclaw Bear"], their_hand=["Runeclaw Bear"])
        t.cast(name, yes=wants)
        assert (t.drawn(), t.drawn(1)) == (drawn, drawn)
        assert len(t.cards("hand")) == left


def test_unless_they_do() -> None:
    name = new(
        "Test Tax", "Each opponent sacrifices a creature of their choice unless they pay {1}."
    )
    for pays, left in (True, ["Runeclaw Bear"]), (False, []):
        t = Table(["Centaur Courser"], [name], theirs=["Runeclaw Bear"])
        t.cast(name, yes=pays)
        assert t.names() == ["Centaur Courser"] and t.names(player=1) == left


def test_as_many_as_each_has() -> None:
    """Folio of Fancies: each opponent mills another number of cards."""
    name = new(
        "Test Folio", "Each opponent mills cards equal to the number of cards in their hand."
    )
    t = Table([], [name, "Forest"], their_hand=["Forest"] * 3)
    t.cast(name)
    assert (len(t.cards("graveyard", 1)), t.names("graveyard")) == (3, [name])


def test_opponents_who_cannot() -> None:
    """Whoever has no creature couldn't sacrifice one, and you aren't an opponent of yours."""
    name = new(
        "Test Toll", "Each player sacrifices a creature. Each opponent who can't loses 3 life."
    )
    t = Table([], [name])
    t.cast(name)
    assert t.life() == (20, 17)
    t = Table(["Runeclaw Bear"], [name], ["Grizzly Bears"])
    t.cast(name)
    assert t.life() == (20, 20) and t.names(player=1) == []
