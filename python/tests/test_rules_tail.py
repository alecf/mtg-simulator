"""What one card or a few say, in play.

What is expected here was written from the text and the rules, not from the definitions.
"""

from __future__ import annotations

from typing import Any

import pytest
from test_keywords_given import PARSER, meaning, new
from test_library import OPPONENT
from test_rules_choices import Chooser

from mtg_cards import Refused
from mtg_sim import types as T

BEARS, ELVES, GIANT, SHOCK, SOL = (
    "Grizzly Bears",
    "Llanowar Elves",
    "Hill Giant",
    "Shock",
    "Sol Ring",
)
ANGEL, COUNTERSPELL = "Serra Angel", "Counterspell"
PARSER.subtypes |= {"Dragon", "Equipment", "Giant", "Saproling", "Locus", "Mouse", "Hamster"}
SORCERY, INSTANT = "Sorcery", "Instant"


class Tail(Chooser):
    """A table where a spell can be left on the stack."""

    def start(self, name: str, *picks: Any) -> None:
        """Cast it, and leave it on the stack."""
        self.game.submit(T.Choose(self.options(T.Cast, name)[0]))
        left = list(picks)
        while not self.game.decision or self.game.decision.reason != "Priority":
            self.answer(left, True, False)
        assert not left, left

    def pile(self, name: str, player: int = 0) -> int:
        return self.names("graveyard", player).count(name)


# ---- Whether it can be countered ----


def blaze() -> str:
    return new(
        "Test Banefire",
        "~ deals X damage to any target.\nIf X is 5 or more, this spell can't be countered and the "
        "damage can't be prevented.",
        SORCERY,
        mana_cost="{X}{R}",
    )


# [CR 101.2]
@pytest.mark.parametrize(("x", "life"), [(4, 20), (5, 15)])
def test_not_countered_if_x_is_large(x: int, life: int) -> None:
    t = Tail(hand=[blaze(), COUNTERSPELL])
    t.start(blaze(), x, OPPONENT)
    t.cast(COUNTERSPELL, blaze())
    assert t.life()[1] == life


@pytest.mark.parametrize("filled", [False, True])
def test_not_countered_with_a_graveyard(filled: bool) -> None:
    craft = new(
        "Test Firecraft",
        "~ deals 4 damage to any target.\nSpell mastery — If there are two or more instant and/or "
        "sorcery cards in your graveyard, this spell can't be countered.",
        SORCERY,
        mana_cost="{1}{R}{R}",
    )
    t = Tail(hand=[craft, COUNTERSPELL], graveyard=[SHOCK, SHOCK if filled else BEARS])
    t.start(craft, OPPONENT)
    t.cast(COUNTERSPELL, craft)
    assert t.life()[1] == (16 if filled else 20)


# ---- Each other creature ----


def test_each_other_creature_than_what_was_returned() -> None:
    greedy = new(
        "Test Greedily",
        "Put target creature card from a graveyard onto the battlefield under your control. That "
        "creature deals damage equal to its power to each other creature.",
        SORCERY,
    )
    t = Tail([BEARS], hand=[greedy], theirs=[ELVES], graveyard=[GIANT])
    t.cast(greedy, GIANT)
    assert t.names() == [GIANT] and t.names(player=1) == []


def test_each_other_creature_of_that_player() -> None:
    execution = new(
        "Test Execution",
        "Destroy target creature an opponent controls. Each other creature that player controls "
        "gets -2/-0 until end of turn.",
        INSTANT,
    )
    t = Tail([BEARS], hand=[execution], theirs=[GIANT, ANGEL])
    t.cast(execution, GIANT)
    assert (t.size(ANGEL), t.size(BEARS)) == ((2, 4), (2, 2))


# ---- Again and again ----


def test_a_process_x_times() -> None:
    torment = new(
        "Test Torment",
        "Repeat the following process X times. Each opponent loses 3 life unless that player "
        "sacrifices a nonland permanent of their choice or discards a card.",
        SORCERY,
        mana_cost="{X}{B}{B}",
    )
    t = Tail([BEARS], hand=[torment], theirs=[GIANT])
    t.cast(torment, 3, GIANT)
    # The giant for the first, and nothing is left for the others.
    assert t.life() == (20, 14) and t.names(player=1) == [] and t.names() == [BEARS]


def test_a_process_no_times() -> None:
    t = Tail(hand=["Test Torment"], theirs=[GIANT])
    t.cast("Test Torment", 0)
    assert t.life() == (20, 20) and t.names(player=1) == [GIANT]


@pytest.mark.parametrize("pays", [True, False])
def test_life_for_each_creature(pays: bool) -> None:
    wave = new(
        "Test Wave",
        "For each creature, its controller sacrifices it unless they pay X life.",
        SORCERY,
        mana_cost="{X}{B}",
    )
    t = Tail([BEARS, ELVES], hand=[wave], theirs=[GIANT])
    t.cast(wave, 2, yes=pays)
    assert t.life() == ((16, 18) if pays else (20, 20))
    assert (len(t.names()), len(t.names(player=1))) == ((2, 1) if pays else (0, 0))


# ---- From graveyards and back ----


# [CR 400.7]
def test_living_and_dead_change_places() -> None:
    death = new(
        "Test Living Death",
        "Each player exiles all creature cards from their graveyard, then sacrifices all creatures "
        "they control, then puts all cards they exiled this way onto the battlefield.",
        SORCERY,
    )
    t = Tail([BEARS], hand=[death], theirs=[ELVES], graveyard=[GIANT, SOL])
    t.cast(death)
    assert t.names() == [GIANT] and t.names(player=1) == []
    assert t.names("graveyard") == [BEARS, SOL, death] and t.names("graveyard", 1) == [ELVES]


def test_what_left_this_turn_returns() -> None:
    sunrise = new(
        "Test Sunrise",
        "Each player returns to the battlefield all artifact, creature, enchantment, and land cards "
        "in their graveyard that were put there from the battlefield this turn.",
        INSTANT,
    )
    t = Tail(hand=[SHOCK, sunrise], theirs=[BEARS], graveyard=[GIANT])
    t.cast(SHOCK, BEARS)
    assert t.names(player=1) == []
    t.cast(sunrise)
    # The giant has been there for longer.
    assert t.names(player=1) == [BEARS] and t.names() == []


def test_mill_for_what_was_shuffled_away() -> None:
    spiral = new(
        "Test Spiral",
        "Shuffle all cards from your graveyard into your library. Target player mills that many cards.",
        INSTANT,
    )
    t = Tail(hand=[spiral], graveyard=[GIANT, SOL, SHOCK])
    t.cast(spiral, OPPONENT)
    assert len(t.cards("graveyard", 1)) == 3
    assert t.names("graveyard") == [spiral]


# ---- Into a library ----


# [CR 608.2h]
@pytest.mark.parametrize(("top", "there"), [(GIANT, [GIANT]), (SHOCK, [])])
def test_a_permanent_becomes_another(top: str, there: list[str]) -> None:
    warp = new(
        "Test Warp",
        "The owner of target permanent shuffles it into their library, then reveals the top card of "
        "their library. If it's a permanent card, they put it onto the battlefield.",
        INSTANT,
    )
    t = Tail(["Black Lotus"] if top == SHOCK else [SOL], hand=[warp], library={top: 60})
    target = t.names()[0]
    t.cast(warp, target)
    # Among 61 cards the one shuffled in is hardly ever on top.
    assert t.names() == there


# ---- Counters, tokens ----


def test_poison_makes_small() -> None:
    outbreak = new(
        "Test Outbreak",
        "Each opponent gets a poison counter. Each creature your opponents control gets -1/-1 "
        "until end of turn for each poison counter its controller has.",
        SORCERY,
    )
    t = Tail([BEARS], hand=[outbreak, outbreak], theirs=[ELVES, GIANT])
    t.cast(outbreak)
    assert t.names(player=1) == [GIANT] and t.size(GIANT) == (2, 2)
    t.cast(outbreak)
    assert t.names(player=1) == [] and t.size(BEARS) == (2, 2)


def test_copies_of_several() -> None:
    gang = new(
        "Test Gang",
        "For each of X target permanents, create X tokens that are copies of that permanent.",
        SORCERY,
        mana_cost="{X}{X}{X}{G}{U}",
    )
    t = Tail([BEARS], hand=[gang], theirs=[GIANT])
    t.cast(gang, 2, BEARS, GIANT)
    assert t.names() == [BEARS] * 3 + [GIANT] * 2 and t.names(player=1) == [GIANT]


def test_a_copy_for_everybody_else() -> None:
    fractured = new(
        "Test Fractured",
        "Exile target nonland permanent. Each player other than its controller creates a token "
        "that's a copy of it.",
        SORCERY,
    )
    t = Tail([BEARS], hand=[fractured, fractured], theirs=[GIANT])
    t.cast(fractured, GIANT)
    assert t.names() == [BEARS, GIANT]
    assert t.names(player=1) == []
    t.cast(fractured, BEARS)
    assert t.names() == [GIANT] and t.names(player=1) == [BEARS]


@pytest.mark.parametrize(("x", "left"), [(2, 1), (5, 0)])
def test_all_other_creatures_if_x_is_large(x: int, left: int) -> None:
    coup = new(
        "Test Coup",
        "Create X 1/1 white Soldier creature tokens. If X is 5 or more, destroy all other creatures.",
        SORCERY,
        mana_cost="{X}{W}{W}",
    )
    t = Tail(hand=[coup], theirs=[GIANT])
    t.cast(coup, x)
    assert len(t.names()) == x and len(t.names(player=1)) == left


# ---- Turns ----


# [CR 500.7]
def test_a_last_turn() -> None:
    fortune = new(
        "Test Fortune",
        "Take an extra turn after this one. At the beginning of that turn's end step, you lose the game.",
        INSTANT,
    )
    t = Tail(hand=[fortune])
    t.cast(fortune)
    before = t.game.observe(0).turn
    t.to("Upkeep")
    view = t.game.observe(0)
    assert (view.turn, view.active) == (before + 1, 0)
    while t.game.decision:
        t.game.submit(t.game.suggest())
        if t.game.observe(0).turn > before + 1:
            break
    assert t.game.decision is None and t.game.outcome
    assert t.game.outcome.winner == 1


# ---- Chosen words ----


@pytest.mark.parametrize(("name", "drawn"), [("Forest", 2), (GIANT, 1)])
def test_predicting(name: str, drawn: int) -> None:
    predict = new(
        "Test Predict",
        "Choose a card name, then target player mills a card. If a card with the chosen name was "
        "milled this way, you draw two cards. Otherwise, you draw a card.",
        INSTANT,
    )
    t = Tail(hand=[predict], library={"Forest": 40})
    t.cast(predict, T.Player(0), name)
    assert len(t.cards("hand")) == drawn


# ---- Refused ----


@pytest.mark.parametrize(
    ("text", "types"),
    [
        ("If X is 5 or more, this spell can't be answered.", SORCERY),
        (
            "Repeat the following process X times. Each opponent loses 3 life unless that player "
            "sings a song.",
            SORCERY,
        ),
        ("If a creature you control would connive, it sings instead.", "Creature — Bear"),
        ("~ and Two-Headed Test have unknownwalk.", "Creature — Bear"),
    ],
)
def test_refused(text: str, types: str) -> None:
    with pytest.raises(Refused):
        meaning(text, types)
