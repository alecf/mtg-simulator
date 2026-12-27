"""Mistakes that were found by reading the cards of the library against their text."""

from collections.abc import Sequence

import pytest
from combat_texts import new
from test_library import LIBRARY, Table

from mtg_sim import Game, Position, Side
from mtg_sim import types as T


class Few(Table):
    """Only the lands that are said."""

    def __init__(
        self,
        mine: Sequence[str],
        hand: Sequence[str] = (),
        theirs: Sequence[str] = (),
        *,
        graveyard: Sequence[str] = (),
        their_hand: Sequence[str] = (),
        their_graveyard: Sequence[str] = (),
    ) -> None:
        me = Side(list(mine), hand=hand, graveyard=graveyard, library=LIBRARY)
        them = Side(
            list(theirs),
            hand=their_hand,
            graveyard=their_graveyard,
            library=LIBRARY,
        )
        position = Position([me, them], active=0, step="PrecombatMain", turn=5)
        self.game = Game(position, auto_forced=False, check_invariants=True)

    def cast_from(self, zone: str, player: int) -> None:
        """The only spell that can be cast from there."""
        d = self.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        ids = {c.id for c in self.cards(zone, player)}
        found = [i for i, o in enumerate(d.kind.options) if isinstance(o, T.Cast) and o.card in ids]
        assert found
        self.game.submit(T.Choose(found[0]))
        self.settle()


# ---- Mana of any type [CR 609.4b, 601.2a] ----


def test_mana_of_any_type_as_something_resolves() -> None:
    """The card is a spell already as it is paid for."""
    name = new(
        "Test Quistis",
        "When ~ enters, you may cast target instant or sorcery card from a graveyard, and mana of "
        "any type can be spent to cast that spell. If that spell would be put into a graveyard, "
        "exile it instead.",
        mana_cost="{1}{U}",
    )
    t = Few(["Island"] * 3, [name], ["Runeclaw Bear"], their_graveyard=["Lightning Bolt"])
    t.cast(name, "Lightning Bolt", "Lightning Bolt", "Runeclaw Bear")  # Target, cast, target.
    assert t.names("graveyard", 1) == ["Runeclaw Bear"]
    assert t.names("exile", 1) == ["Lightning Bolt"]


def test_mana_of_any_type_after_combat_damage() -> None:
    name = new(
        "Test Tinybones",
        "Whenever ~ deals combat damage to a player, you may cast target nonland permanent card "
        "from that player's graveyard, and mana of any type can be spent to cast that spell.",
    )
    t = Few(["Island", "Island", name], their_graveyard=["Runeclaw Bear"])
    t.attack(name, picks=["Runeclaw Bear"] * 2)
    assert t.names() == ["Runeclaw Bear", name]


def test_mana_of_any_type_for_the_exiled_card() -> None:
    name = new(
        "Test Summoner",
        "When ~ enters, if you cast it, target opponent reveals their hand. You choose a nonland "
        "card from it. Exile that card.\n"
        "Threshold — As long as there are seven or more cards in your graveyard, you may cast the "
        "exiled card, and mana of any type can be spent to cast that spell.",
        mana_cost="{1}{U}",
    )
    t = Few(["Island"] * 4, [name], graveyard=["Duress"] * 7, their_hand=["Runeclaw Bear"])
    t.cast(name, "Runeclaw Bear")
    assert t.names("exile", 1) == ["Runeclaw Bear"]
    t.cast_from("exile", 1)
    assert t.names() == ["Runeclaw Bear", name]


# ---- What crewed it ----


@pytest.mark.parametrize(("pilot", "cards"), [("Walking Corpse", 1), ("Runeclaw Bear", 0)])
@pytest.mark.parametrize("dies", [True, False])
def test_what_crewed_it_may_have_left(pilot: str, cards: int, dies: bool) -> None:
    name = new(
        "Test Adrestia",
        "Whenever ~ attacks, if a Zombie crewed it this turn, draw a card.\nCrew 1",
        "Artifact — Vehicle",
        power="3",
        toughness="3",
    )
    t = Table([name, pilot], ["Lightning Bolt"])
    t.activate(name)
    assert t.the(pilot).tapped
    if dies:
        t.cast("Lightning Bolt", pilot)
        assert pilot not in t.names()
    t.attack(name)
    assert t.drawn() == cards


# ---- What is worked out once [CR 608.2h] ----


def test_as_much_life_as_cards() -> None:
    name = new(
        "Test Pact",
        "Target player draws X cards and loses X life, where X is the number of cards in their "
        "graveyard.",
        "Sorcery",
    )
    # Dredge changes how many cards are in the graveyard.
    t = Table(hand=[name], graveyard=["Golgari Thug", "Duress"])
    t.cast(name, T.Player(0))
    assert t.names("hand") == ["Golgari Thug"]
    assert len(t.cards("graveyard")) > 2
    assert t.life()[0] == 18


def test_sacrificed_before_the_treasures_are_made() -> None:
    name = new(
        "Test Liner",
        "Whenever an artifact you control enters, you gain 1 life.\n"
        "When ~ deals combat damage to a player, sacrifice it and create that many Treasure tokens.",
        "Artifact Creature — Bear",
    )
    t = Table([name])
    t.attack(name)
    assert t.names() == ["Treasure Token"] * 2
    assert t.life() == (20, 18)


def test_cast_from_the_graveyard_at_max_speed() -> None:
    """Speed 1 at first, and 1 more in each turn in which the opponent loses life. [CR 702.179]"""
    racer = new("Test Racer", "Start your engines!\nHaste", power="1", toughness="1")
    name = new(
        "Test Enhancements",
        "Enchant creature\nEnchanted creature gets +1/+1.\n"
        "Max speed — You may cast this card from your graveyard.",
        "Enchantment — Aura",
    )
    t = Table([racer], graveyard=[name])
    for speed in (1, 2, 3):
        view = t.game.observe(0)
        assert view.players[0].speed == speed
        assert not t.options(T.Cast, name)
        t.attack(racer)
        while not (
            t.game.observe(0).turn == view.turn + 2
            and t.game.observe(0).step == "PrecombatMain"
            and t.game.decision
            and t.game.decision.reason == "Priority"
        ):
            d = t.game.decision
            if d and d.reason == "Priority":
                t.game.submit(T.Choose(0))
            else:
                t.answer([], True, False)
    assert t.game.observe(0).players[0].speed == 4
    t.cast(name, racer)
    assert t.size(racer) == (2, 2)
