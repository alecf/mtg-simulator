"""What the second audit of cards written by hand found, played from their text and the rules.

Most of it is in the tests of those cards. Here is what needs an empty library, a third player, or
the parser.
"""

from typing import Any

from test_keywords_given import PARSER, card, new
from test_library import LANDS, Table

from mtg_cards import Parser
from mtg_playtest import script
from mtg_sim import Game, Position, Side, _native
from mtg_sim import types as T


def play(text: str) -> None:
    for test in script.tests_in(text):
        assert script.run(test) is None


def test_nothing_is_revealed_from_an_empty_library() -> None:
    """Counterbalance: there is no card with the same mana value. [CR 701.20a]"""
    t = Table(["Counterbalance"], their_hand=["Memnite"], library={}, active=1)
    ours = T.Choose(t.options(T.Cast, "Memnite")[0])
    t.game.submit(ours)
    t.settle()
    assert t.names(player=1) == ["Memnite"]
    t = Table(["Counterbalance"], their_hand=["Memnite"], library={"Ornithopter": 5}, active=1)
    t.game.submit(T.Choose(t.options(T.Cast, "Memnite")[0]))
    t.settle()
    assert t.names(player=1) == []


class Three:
    """A game of three, in which the first player acts."""

    def __init__(self, *boards: list[str], hand: list[str]) -> None:
        library = {"Wastes": 30}
        sides = [
            Side([*LANDS, *board], hand=hand if i == 0 else [], library=library)
            for i, board in enumerate(boards)
        ]
        self.game = Game(Position(sides, turn=5), auto_forced=False, check_invariants=True)

    def cast(self, name: str) -> list[int]:
        """Who chooses targets, one after another, for what triggers."""
        d = self.game.decision
        assert d and isinstance(d.kind, T.ChooseOne)
        ids = [c.id for c in self.game.observe(0).players[0].hand if c.name == name]
        found: list[Any] = [
            i for i, o in enumerate(d.kind.options) if isinstance(o, T.Cast) and o.card in ids
        ]
        self.game.submit(T.Choose(found[0]))
        who = []
        while d := self.game.decision:
            if d.reason != "Priority":
                if d.reason == "Targets":
                    who.append(d.player)
                self.game.submit(self.game.suggest())
            elif not self.game.observe(0).stack:
                break
            else:
                self.game.submit(T.Choose(0))
        return who


def test_they_sacrifice_at_the_same_time() -> None:
    """Each of two Blood Artists sees both go. [CR 101.4, 603.10a]"""
    for name in ("Soul Shatter", "Flare of Malice"):
        t = Three([], ["Blood Artist"], ["Blood Artist"], hand=[name])
        assert sorted(t.cast(name)) == [1, 1, 2, 2], name


def test_an_assassin_that_crewed_it_and_left() -> None:
    """Adrestia asks whether one crewed it, not whether it is still there. [CR 702.122c]"""
    text = "Whenever this Vehicle attacks, if an Assassin crewed it this turn, draw a card.\nCrew 1"
    ship = card(text, "Artifact — Vehicle", name="Assassins' Ship", power="4", toughness="3")
    _native.add_cards(f"[{Parser(['Assassin', 'Vehicle']).card(ship)}]")
    play("""
- it left
me: Assassins' Ship; Royal Assassin; Hill Giant
me hand: Shock
activate Assassins' Ship -> Royal Assassin
cast Shock -> Royal Assassin
attack Assassins' Ship
= me hand Wastes

- it crewed something else
me: Assassins' Ship; Royal Assassin; Hill Giant; Sky Skiff
activate Sky Skiff -> Royal Assassin
activate Assassins' Ship -> Hill Giant
attack Assassins' Ship
= me hand none
""")


def test_a_copy_of_a_spell_is_no_card() -> None:
    """It is put into a graveyard, but isn't a card. [CR 108.2, 707.10]"""
    new(
        "Heap",
        "Whenever a red card is put into an opponent's graveyard from anywhere, draw a card.",
        "Enchantment",
    )
    play("""
- the spell and what copied it, not the copy
me: Heap
opp hand: Shock; Fork
opp cast Shock -> me ...
opp cast Fork -> Shock; me
= me life 16
= me hand 2 Wastes
""")
    for text in (
        "At the beginning of your end step, if three or more creature cards were put into "
        "graveyards from anywhere this turn, draw a card.",
        "Whenever a creature card is put into your graveyard from anywhere, you gain 1 life.",
        "Whenever one or more cards are put into a library from anywhere, you gain 1 life.",
    ):
        assert "Not(Token), Not(SpellCopy)" in PARSER.card(card(text)), text
