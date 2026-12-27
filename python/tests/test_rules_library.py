"""Cards that move between libraries, hands, graveyards, and exile, from Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

from collections.abc import Sequence
from typing import Any

import pytest
from test_library import LANDS, OPPONENT, Table

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_sim import Game, Position, Side, _native
from mtg_sim import types as T

PARSER = Parser(
    [
        "Aura",
        "Bear",
        "Dragon",
        "Forest",
        "Goblin",
        "Island",
        "Mountain",
        "Plains",
        "Swamp",
        "Zombie",
    ]
)
REST = ["Island"] * 20


def card(text: str, types: str = "Sorcery", **more: str) -> dict[str, Any]:
    c = {"name": "Test Card", "layout": "normal", "mana_cost": "{1}{G}", "type_line": types}
    if "Creature" in types:
        c |= {"power": "2", "toughness": "2"}
    return c | {"oracle_text": text} | more


def meaning(text: str, types: str = "Sorcery") -> str:
    ron = PARSER.card(card(text, types))
    _native.read_cards(f"[{ron}]")
    return ron


def new(name: str, text: str, types: str = "Sorcery", **more: str) -> str:
    """The engine gets this card, once."""
    if name not in mtg_sim.card_names():
        _native.add_cards(f"[{PARSER.card(card(text, types, name=name, **more))}]")
    return name


def deck(top: Sequence[str]) -> str:
    """In this order from the top, and Islands below."""
    return "\n".join(f"1 {name}" for name in [*top, *REST])


class Known(Table):
    """A table where the first cards of the libraries are known."""

    def __init__(
        self,
        top: Sequence[str] = (),
        hand: Sequence[str] = (),
        mine: Sequence[str] = (),
        theirs: Sequence[str] = (),
        *,
        their_top: Sequence[str] = (),
        their_hand: Sequence[str] = (),
        graveyard: Sequence[str] = (),
        their_graveyard: Sequence[str] = (),
    ) -> None:
        me = Side([*LANDS, *mine], hand=hand, graveyard=graveyard, library=deck(top))
        them = Side(
            [*LANDS, *theirs],
            hand=their_hand,
            graveyard=their_graveyard,
            library=deck(their_top),
        )
        position = Position([me, them], step="PrecombatMain", turn=5, ordered=True)
        self.game = Game(position, auto_forced=False, check_invariants=True)

    def size_of(self, player: int = 0) -> int:
        return self.game.observe(0).players[player].library_size


def look(n: int) -> str:
    """A card that shows the top of a library by drawing it."""
    words = {1: "a card", 2: "two cards", 3: "three cards", 4: "four cards"}
    return new(f"Test Look {n}", f"Target player draws {words[n]}.", "Instant")


# ---- Where cards go in a library: one grammar for all of them ----


@pytest.mark.parametrize(
    ("where", "expected"),
    [
        ("on top of its owner's library", "to: Library)"),
        ("on the bottom of its owner's library", "to: Library, bottom: true)"),
        ("into its owner's library second from the top", "to: Library, nth: 2)"),
        ("into its owner's library third from the top", "to: Library, nth: 3)"),
        ("into its owner's library just beneath the top card of that library", "nth: 2)"),
        (
            "on your choice of the top or bottom of its owner's library",
            "May(then: [Move(what: Target(0), to: Library)], "
            "or_else: [Move(what: Target(0), to: Library, bottom: true)])",
        ),
    ],
)
def test_one_place_for_all(where: str, expected: str) -> None:
    assert expected in meaning(f"Put target creature {where}.")
    assert expected.replace("Target(0)", "This") in meaning(
        f"When this creature dies, put it {where}.", "Creature — Bear"
    ).replace("Now(This)", "This")


@pytest.mark.parametrize(
    ("where", "found"),
    [
        ("into its owner's library second from the top", ["Island", "Runeclaw Bear"]),
        ("into its owner's library third from the top", ["Island", "Island", "Runeclaw Bear"]),
        ("on top of its owner's library", ["Runeclaw Bear", "Island"]),
    ],
)
def test_tucked(where: str, found: list[str]) -> None:
    name = new(f"Test Tuck {where}", f"Put target creature {where}.")
    see = look(len(found))
    t = Known([], [name, see], theirs=["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names(player=1) == [] and t.size_of(1) == len(REST) + 1
    t.cast(see, OPPONENT)
    assert sorted(c.name for c in t.cards("hand", 1)) == sorted(found)


def test_its_owner_shuffles() -> None:
    name = new("Test Chaos", "The owner of target permanent shuffles it into their library.")
    t = Known([], [name], theirs=["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names(player=1) == [] and t.size_of(1) == len(REST) + 1 and t.size_of() == len(REST)


# ---- Looking at the top cards ----


def test_some_into_the_hand_and_the_rest_below() -> None:
    name = new(
        "Test Dig",
        "Look at the top three cards of your library. You may reveal a creature card from among "
        "them and put it into your hand. Put the rest on the bottom of your library in a random "
        "order.",
    )
    t = Known(["Lightning Bolt", "Runeclaw Bear", "Shock"], [name, look(1)])
    t.cast(name, "Runeclaw Bear")
    assert t.names("hand") == ["Runeclaw Bear", "Test Look 1"]
    t.cast("Test Look 1", T.Player(0))
    assert t.names("hand") == ["Runeclaw Bear"]  # And an Island.
    # Without a creature card there is nothing to take.
    t = Known(["Lightning Bolt", "Shock", "Shock"], [name])
    t.cast(name)
    assert t.names("hand") == [] and t.size_of() == len(REST) + 3


# [CR 701.20d] What is put back on top is another object by then, so it isn't of "the rest".
@pytest.mark.parametrize(
    ("rest", "graveyard"),
    [
        ("into your graveyard", ["Lightning Bolt", "Shock"]),
        ("on the bottom of your library in a random order", []),
    ],
)
def test_one_back_on_top_and_the_rest_elsewhere(rest: str, graveyard: list[str]) -> None:
    name = new(
        f"Test Atlas {rest}",
        "Look at the top three cards of your library. You may put a creature card from among them "
        f"on top of your library. Put the rest {rest}.",
    )
    t = Known(["Lightning Bolt", "Runeclaw Bear", "Shock"], [name, look(1)])
    t.cast(name, "Runeclaw Bear")
    assert t.names("graveyard") == sorted([*graveyard, name])
    assert t.size_of() == len(REST) + 3 - len(graveyard)
    t.cast("Test Look 1", T.Player(0))
    assert t.names("hand") == ["Runeclaw Bear"]


def test_all_lands_revealed_and_the_rest_into_the_graveyard() -> None:
    name = new(
        "Test Harvest",
        "Reveal the top four cards of your library. Put all land cards revealed this way into your "
        "hand and the rest into your graveyard.",
    )
    t = Known(["Forest", "Shock", "Swamp", "Shock"], [name])
    t.cast(name)
    assert sorted(c.name for c in t.cards("hand")) == ["Forest", "Swamp"]
    assert t.names("graveyard") == ["Shock", "Shock", name]


def test_until_a_land_is_revealed() -> None:
    text = (
        "You may reveal cards from the top of your library until you reveal a land card. If you do, "
        "put that card onto the battlefield and put all other cards revealed this way into your "
        "graveyard."
    )
    name = new("Test Until", text)
    t = Known(["Shock", "Shock", "Island"], [name])
    n = len(t.cards())
    t.cast(name)
    assert len(t.cards()) == n + 1 and t.names("graveyard") == ["Shock", "Shock", name]
    t = Known(["Shock", "Shock"], [name])
    t.cast(name, yes=False)
    assert t.names("graveyard") == [name] and t.size_of() == len(REST) + 2


# ---- Searching ----


def test_search_for_several_and_split_them() -> None:
    name = new(
        "Test Voyage",
        "Search your library for up to two basic land cards, reveal those cards, put one onto the "
        "battlefield tapped and the other into your hand, then shuffle.",
    )
    t = Known(["Shock", "Forest", "Swamp"], [name])
    n = len(t.cards())
    t.cast(name, "Forest", "Swamp", "Forest")
    assert len(t.cards()) == n + 1 and [c.name for c in t.cards("hand")] == ["Swamp"]
    assert sum(c.tapped and c.name == "Forest" for c in t.cards()) >= 1


def test_the_card_found_stays_on_top() -> None:
    name = new(
        "Test Tutor",
        "Search your library for a creature card, reveal it, then shuffle and put that card on top.",
    )
    t = Known(["Shock", "Shock", "Runeclaw Bear"], [name, look(1)])
    t.cast(name, "Runeclaw Bear")
    t.cast("Test Look 1", T.Player(0))
    assert t.names("hand") == ["Runeclaw Bear"]


def test_different_names() -> None:
    name = new(
        "Test Names",
        "Search your library for up to two creature cards with different names, reveal them, put "
        "them into your hand, then shuffle.",
    )
    t = Known(["Runeclaw Bear", "Runeclaw Bear"], [name])
    t.cast(name, "Runeclaw Bear")
    assert t.names("hand") == ["Runeclaw Bear"]


# ---- Playing what was exiled ----


def test_play_the_exiled_card_this_turn_or_not_at_all() -> None:
    name = new(
        "Test Impulse", "Exile the top card of your library. You may play that card this turn."
    )
    t = Known(["Shock"], [name])
    assert t.options(T.Cast, "Shock") == []
    t.cast(name)
    assert t.names("exile") == ["Shock"]
    view = t.game.observe(0)
    [shock] = [c for c in view.exile if c.name == "Shock"]
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    assert any(getattr(o, "card", None) == shock.id for o in d.kind.options)
    t.to("Upkeep")
    d = t.game.decision
    assert d and isinstance(d.kind, T.ChooseOne)
    assert not any(getattr(o, "card", None) == shock.id for o in d.kind.options)


def test_only_a_spell_can_be_cast() -> None:
    assert "Not(Type(Land))" in meaning(
        "Exile the top card of your library. You may cast that card this turn."
    )
    assert "Not(Type(Land))" not in meaning(
        "Exile the top card of your library. You may play that card this turn."
    )


# ---- Hands ----


def test_you_choose_what_they_discard() -> None:
    name = new(
        "Test Duress",
        "Target opponent reveals their hand. You choose a nonland card from it and exile that card.",
    )
    t = Known([], [name], their_hand=["Forest", "Shock", "Runeclaw Bear"])
    t.cast(name, OPPONENT, "Runeclaw Bear")
    assert t.names("exile", 1) == ["Runeclaw Bear"] and t.names("hand", 1) == ["Shock"]
    t = Known([], [name], their_hand=["Forest"])
    t.cast(name, OPPONENT)
    assert t.names("exile", 1) == [] and len(t.cards("hand", 1)) == 1


def test_two_cards_back_on_top() -> None:
    name = new(
        "Test Storm",
        "Draw three cards, then put two cards from your hand on top of your library in any order.",
    )
    t = Known(["Shock", "Forest", "Runeclaw Bear"], [name, look(1)])
    t.cast(name, "Runeclaw Bear", "Shock")
    assert [c.name for c in t.cards("hand") if c.name != "Test Look 1"] == ["Forest"]
    # The last one that was put there is on top.
    t.cast("Test Look 1", T.Player(0))
    assert t.names("hand") == ["Shock"]


def test_a_card_in_the_next_upkeep() -> None:
    name = new("Test Trip", "Draw a card at the beginning of the next turn's upkeep.", "Instant")
    t = Known([], [name])
    t.cast(name)
    assert t.size_of() == len(REST)
    t.to("Draw")
    assert t.size_of() == len(REST) - 1


def test_if_you_do_in_a_condition() -> None:
    """What was done inside of "if ..., you may" is still known in the next sentence."""
    name = new(
        "Test Loot",
        "If you control a creature, you may draw a card. If you do, discard a card.",
    )
    t = Known(["Shock"], [name, "Runeclaw Bear"], ["Goblin Piker"])
    t.cast(name, "Shock")
    assert t.names("hand") == ["Runeclaw Bear"] and "Shock" in t.names("graveyard")
    t = Known(["Shock"], [name, "Runeclaw Bear"])
    t.cast(name)
    assert t.names("hand") == ["Runeclaw Bear"] and t.size_of() == len(REST) + 1


# ---- Graveyards ----


def test_at_random_from_the_graveyard() -> None:
    name = new("Test Memoir", "Return an instant card at random from your graveyard to your hand.")
    t = Known([], [name], graveyard=["Shock", "Runeclaw Bear"])
    t.cast(name)
    assert t.names("hand") == ["Shock"]


def test_all_of_a_kind() -> None:
    name = new(
        "Test Dawn",
        "Return all creature cards with power 2 or less from your graveyard to your hand.",
    )
    t = Known([], [name], graveyard=["Runeclaw Bear", "Centaur Courser", "Shock"])
    t.cast(name)
    assert t.names("hand") == ["Runeclaw Bear"]


# ---- What isn't understood ----


@pytest.mark.parametrize(
    "text",
    [
        # Which cards are "them"?
        "Destroy target creature. Put the rest on the bottom of your library.",
        "Put them into your hand.",
        "Draw a card, then you may play the exiled card this turn.",
        # The search would never have been done.
        "Search your library for a basic land card, reveal it, then shuffle and put that card on "
        "top. If you control a Dragon, put that card onto the battlefield tapped instead.",
        # Where these would go isn't one place.
        "Put target creature into its owner's library somewhere in the middle.",
        "Look at the top three cards of your library. Put one with the best art into your hand.",
    ],
)
def test_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)
