"""Spells cast while something resolves, cards that come back by themselves, and what is counted for
each player, from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import LANDS, Table
from test_rules_sheets import add, card, refused, two

from mtg_sim import DeckWithSideboard, Game
from mtg_sim import types as T

GONE = "If that spell would be put into a graveyard, exile it instead."
FREE = "without paying its mana cost"

add(
    card("Small Bear", ""),
    card("Great Bear", "", mana_cost="{5}{G}", power="5", toughness="5"),
    card("Gift", "You gain 3 life.", "Sorcery", mana_cost="{1}{W}"),
    card("Great Gift", "You gain 7 life.", "Sorcery", mana_cost="{5}{W}"),
)


def test_as_much_as_the_damage() -> None:
    add(
        card(
            "Sword Bear",
            "Whenever Sword Bear deals combat damage to a player, you may cast an instant or sorcery "
            f"spell from your hand with mana value less than or equal to that damage {FREE}.",
        )
    )
    t = Table(["Sword Bear"], hand=["Gift", "Great Gift", "Small Bear"])
    t.attack("Sword Bear", picks=["Gift"])
    assert t.life() == (23, 18)
    assert t.names("hand") == ["Great Gift", "Small Bear"]


@pytest.mark.parametrize(("yes", "where"), [(True, "exile"), (False, "graveyard")])
def test_what_was_cast_from_a_graveyard_is_exiled(yes: bool, where: str) -> None:
    add(card("Read Bear", f"{{1}}: You may cast target sorcery card from your graveyard. {GONE}"))
    t = Table(["Read Bear"], graveyard=["Gift"])
    picks = ["Gift", "Gift"] if yes else ["Gift"]
    t.activate("Read Bear", *picks)
    assert t.life()[0] == (23 if yes else 20)
    assert t.names(where) == ["Gift"]


def test_from_the_graveyard_of_whoever_was_hit() -> None:
    add(
        card(
            "Thief Bear",
            "Whenever Thief Bear deals combat damage to a player, you may cast target sorcery card from "
            f"that player's graveyard {FREE}. {GONE}",
        )
    )
    t = Table(["Thief Bear"], graveyard=["Great Gift"], hand=[])
    t.attack("Thief Bear")
    assert t.life() == (20, 18)
    assert t.names("graveyard") == ["Great Gift"]


@pytest.mark.parametrize(
    ("top", "life", "hand"), [("Gift", 23, []), ("Great Gift", 20, ["Great Gift"])]
)
def test_only_if_it_is_worth_less(top: str, life: int, hand: list[str]) -> None:
    add(
        card(
            "Craft Bear",
            f"{{1}}: Reveal the top card of your library. You may cast it {FREE} if it's a spell with mana "
            "value 3 or less. If you don't cast it, put it into your hand.",
        )
    )
    t = Table(["Craft Bear"], library={top: 5})
    t.activate("Craft Bear", *([top] if not hand else []))
    assert t.life()[0] == life
    assert t.names("hand") == hand


def test_not_wanted_either() -> None:
    t = Table(["Craft Bear"], library={"Gift": 5})
    t.activate("Craft Bear")
    assert t.names("hand") == ["Gift"]
    assert t.life()[0] == 20


def test_as_much_as_the_countered_spell() -> None:
    add(
        card(
            "Swap",
            f"Counter target spell. You may cast a spell with equal or lesser mana value from your hand {FREE}.",
            "Instant",
        )
    )
    t = Table([], hand=["Swap", "Gift", "Great Bear", "Small Bear"])
    t.game.submit(__import__("mtg_sim").types.Choose(t.options(object, "Small Bear")[0]))
    while t.game.decision and t.game.decision.reason != "Priority":
        t.answer([], True, False)
    t.cast("Swap", "Small Bear", "Gift")
    assert t.names() == []
    assert t.life()[0] == 23
    assert t.names("hand") == ["Great Bear"]


def test_back_transformed() -> None:
    front = card(
        "Fallen Bear",
        "{1}{G}: Return this card from your graveyard to the battlefield transformed. Activate only as a "
        "sorcery.",
    )
    add(two("transform", front, card("Risen Bear", "", power="4", toughness="4")))
    t = Table([], graveyard=["Fallen Bear"])
    t.activate("Fallen Bear")
    assert t.names() == ["Risen Bear"]


def test_back_with_counters_and_at_a_price() -> None:
    add(
        card(
            "Grim Bear",
            "{1}{G}: Return this card from your graveyard to the battlefield tapped with two +1/+1 "
            "counters on it. You lose 1 life.",
        )
    )
    t = Table([], graveyard=["Grim Bear"])
    t.activate("Grim Bear")
    assert (t.size("Grim Bear"), t.the("Grim Bear").tapped, t.life()[0]) == ((4, 4), True, 19)


def test_as_many_lands_as_each_has() -> None:
    add(
        card(
            "Price",
            "Price deals damage to each player equal to twice the number of creatures that player "
            "controls.",
            "Sorcery",
        )
    )
    t = Table(["Small Bear"], hand=["Price"], theirs=["Small Bear", "Small Bear"])
    t.cast("Price")
    assert t.life() == (18, 16)


def test_nothing_chosen_from_the_hand() -> None:
    add(
        card(
            "Demand",
            "Target opponent reveals their hand. You may choose a nonland card from it. If you do, that "
            "player discards that card. If you don't, that player discards two cards.",
            "Sorcery",
        )
    )
    for picks, left in ((["Gift"], 2), ([], 1)):
        t = Table([], hand=["Demand"], their_hand=["Gift", "Forest", "Forest"])
        t.cast("Demand", *picks)
        assert len(t.game.observe(1).players[1].hand) == left


def test_what_stays_refused() -> None:
    for text in (
        # Some of them only.
        f"You may cast an artifact, instant, or sorcery spell from your graveyard {FREE}. If an instant or "
        "sorcery spell cast this way would be put into your graveyard, exile it instead.",
        f"You may cast a spell from your hand with mana value less than or equal to that damage {FREE}.",
        "You may cast an instant spell from your graveyard.",
    ):
        assert refused(card("Fate Bear", text, "Sorcery")), text


# ---- Conspiracies that find what they name ----


def drafted(conspiracy: str, names: list[str]) -> Game:
    """A game that begins with this conspiracy, which has been turned face up."""
    deck = {"Free Cub": 20, "Free Bear": 20}
    game = Game([DeckWithSideboard(deck, {conspiracy: 1}), {"Island": 40}], seed=2, first=0)
    while (d := game.decision) and d.reason != "Priority":
        if isinstance(d.kind, T.SelectObjects):
            game.submit(T.Select(d.kind.candidates))
        elif isinstance(d.kind, T.ChooseName):
            game.submit(T.Choose(d.kind.names.index(names.pop(0))))
        else:
            game.submit(T.YesNo(False))
    while game.observe(0).step != "PrecombatMain":
        game.submit(T.Choose(0))
    assert game.decision and isinstance(game.decision.kind, T.ChooseOne)
    [up] = [i for i, o in enumerate(game.decision.kind.options) if isinstance(o, T.TurnFaceUp)]
    game.submit(T.Choose(up))
    return game


def cast_drafted(game: Game, name: str, *, look: bool = True) -> list[str]:
    """What the hand is after a spell with this name has resolved."""
    view = game.observe(0)
    ids = [c.id for c in view.players[0].hand or () if c.name == name]
    assert game.decision and isinstance(game.decision.kind, T.ChooseOne)
    options = game.decision.kind.options
    game.submit(T.Choose(options.index(T.Cast(ids[0]))))
    while (d := game.decision) and (d.reason != "Priority" or game.observe(0).stack):
        if isinstance(d.kind, T.SelectObjects):
            game.submit(T.Select(d.kind.candidates[: d.kind.max]))
        elif isinstance(d.kind, T.AskYesNo):
            game.submit(T.YesNo(look))
        else:
            game.submit(T.Choose(0))
    return sorted(c.name for c in game.observe(0).players[0].hand or ())


def add_drafted() -> None:
    add(
        card("Free Cub", "", mana_cost="{0}"),
        card("Free Bear", "", mana_cost="{0}"),
        card(
            "Find Plan",
            "Hidden agenda\nWhenever a creature you control with the chosen name enters, you may search your library "
            "for any number of cards with that name, reveal them, put them into your hand, then shuffle.",
            types="Conspiracy",
            mana_cost="",
        ),
        card(
            "Bond Plan",
            "Double agenda\nWhenever you cast a creature spell with one of the chosen names, you may search your "
            "library for a creature card with the other chosen name, reveal it, put it into your hand, then shuffle.",
            types="Conspiracy",
            mana_cost="",
        ),
    )


def counted(hand: list[str]) -> tuple[int, int]:
    return hand.count("Free Cub"), hand.count("Free Bear")


def test_all_with_that_name() -> None:
    """[CR 702.106]"""
    add_drafted()
    game = drafted("Find Plan", ["Free Cub"])
    cubs, bears = counted([c.name for c in game.observe(0).players[0].hand or ()])
    assert counted(cast_drafted(game, "Free Bear")) == (cubs, bears - 1)
    assert counted(cast_drafted(game, "Free Cub", look=False)) == (cubs - 1, bears - 1)
    assert counted(cast_drafted(game, "Free Cub")) == (18, bears - 1)


def test_one_with_the_other_name() -> None:
    """[CR 702.106]"""
    add_drafted()
    game = drafted("Bond Plan", ["Free Cub", "Free Bear"])
    cubs, bears = counted([c.name for c in game.observe(0).players[0].hand or ()])
    assert counted(cast_drafted(game, "Free Cub")) == (cubs - 1, bears + 1)
    assert counted(cast_drafted(game, "Free Bear")) == (cubs, bears)
    game = drafted("Bond Plan", ["Free Cub", "Runeclaw Bear"])
    assert counted(cast_drafted(game, "Free Bear")) == (cubs, bears - 1)


def test_names_that_nobody_chose() -> None:
    find = "you may search your library for any number of cards with that name, reveal them, put them into your hand, then shuffle."
    assert refused(card("Odd Bear", f"Whenever a creature you control enters, {find}"))


def test_as_tough_as_it_is_there() -> None:
    """The creature is another object than the card was. [CR 400.7]"""
    text = "Return target creature card from your graveyard to the battlefield. You gain life equal to that creature's toughness."
    add(
        card("Kind Bear", text, "Sorcery"),
        card("Big Den", "Creatures you control get +1/+1.", "Enchantment"),
    )
    for den, life in (([], 24), (["Big Den"], 25)):
        t = Table(den, ["Kind Bear"], graveyard=["Craw Wurm"])
        t.cast("Kind Bear")
        assert t.life()[0] == life


@pytest.mark.parametrize("n", [0, 1, 2])
def test_as_many_cards_as_were_sacrificed(n: int) -> None:
    text = "Whenever Feast Bear attacks, you may sacrifice any number of other creatures. If you do, draw that many cards."
    add(card("Feast Bear", text))
    t = Table(["Feast Bear", "Small Bear", "Small Bear"])
    t.attack("Feast Bear", picks=["Small Bear"] * n)
    assert t.drawn() == n
    assert t.names("battlefield").count("Small Bear") == 2 - n


@pytest.mark.parametrize("enough", [True, False])
def test_fewer_than_that_many_are_not_enough(enough: bool) -> None:
    """[CR 118.3]"""
    text = (
        "Whenever a source an opponent controls deals damage to Sore Bear, that source's controller "
        "loses that much life unless they sacrifice that many permanents of their choice."
    )
    have = len(LANDS) + 1  # With the creature itself.
    power, bear = (have, "Hard Bear") if enough else (have + 1, "Harder Bear")
    hit = "Target creature an opponent controls deals damage equal to its power to target creature you control."
    add(
        card("Sore Bear", text, power="0", toughness="99"),
        card(bear, "", power=str(power), toughness="9"),
        card("Sore Plan", hit, "Sorcery"),
    )
    t = Table(["Sore Bear"], ["Sore Plan"], [bear])
    t.cast("Sore Plan", bear, "Sore Bear", yes=True)
    # Else they lose more life than they have.
    assert (t.game.decision is None) == (not enough)
    assert not enough or (t.life() == (20, 20) and not t.cards(player=1))
