"""Wordings that one or a few cards have, among them many with two faces, from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import Table, next_upkeep
from test_rules_faces_and_melding import add, card, refused, two

from mtg_sim import types as T

add(
    card("Small Cub", ""),
    card("Big Cub", "", mana_cost="{5}{G}", power="5", toughness="5"),
    card("Dear Cub", "", mana_cost="{7}{G}"),
    card("Small Rat", "", "Creature — Rat"),
    card("Plain Spell", "You gain 1 life.", "Sorcery"),
    card("Plain Relic", "", "Artifact"),
    card("Mill Spell", "Mill two cards.", "Sorcery"),
    card("Drop Spell", "Discard a card.", "Sorcery"),
)

SMALL = {"Small Cub": 30}


def spell(name: str, text: str, types: str = "Sorcery") -> str:
    add(card(name, text, types))
    return name


def test_each_with_a_different_mana_value() -> None:
    text = "Return from your graveyard to the battlefield any number of target creature cards that each have a different mana value X or less."
    add(card("Wake Call", text, "Sorcery", mana_cost="{X}{B}"))
    dead = ["Small Cub", "Small Rat", "Big Cub", "Dear Cub"]
    t = Table(hand=["Wake Call"], graveyard=dead)
    t.game.submit(T.Choose(t.options(T.Cast, "Wake Call")[0]))
    while (d := t.game.decision) and not isinstance(d.kind, T.SelectObjects):
        if isinstance(d.kind, T.AskNumber):
            t.game.submit(T.Number(6))
        else:
            t.answer([], True, False)
    t.settle("Small Rat", "Big Cub")
    # Not both that cost two, and not what costs more than X.
    assert t.names() == ["Big Cub", "Small Rat"]
    assert t.names("graveyard") == ["Dear Cub", "Small Cub", "Wake Call"]


def test_lands_that_were_milled() -> None:
    text = "Whenever one or more land cards are put into your graveyard from your library, put them onto the battlefield tapped."
    add(card("Hedge Cub", text))
    t = Table(["Hedge Cub"], ["Mill Spell"], library={"Forest": 30})
    before = len(t.cards())
    t.cast("Mill Spell")
    assert len(t.cards()) == before + 2
    t = Table(["Hedge Cub"], ["Drop Spell", "Forest"], library=SMALL)
    t.cast("Drop Spell")
    assert len(t.cards()) == before
    assert "Forest" in [c.name for c in t.cards("graveyard")]


def test_one_of_the_creatures_that_were_milled() -> None:
    text = "Whenever one or more creature cards are put into your graveyard from your library, put one of them onto the battlefield."
    add(card("Grave Cub", text))
    t = Table(["Grave Cub"], ["Mill Spell"], library=SMALL, graveyard=["Big Cub"])
    t.cast("Mill Spell")
    assert t.names() == ["Grave Cub", "Small Cub"]
    assert t.names("graveyard") == ["Big Cub", "Mill Spell", "Small Cub"]


@pytest.mark.parametrize(("name", "count"), [("Small Cub", 2), ("Big Cub", 1), ("Dear Cub", 1)])
def test_until_the_total_is_enough(name: str, count: int) -> None:
    text = (
        "Exile cards from the top of your library until you exile cards with total mana value 4 or greater. "
        "You may cast any number of spells from among them without paying their mana costs."
    )
    t = Table(hand=[spell("Stone Call", text)], library={name: 30})
    t.cast("Stone Call", *[name] * count)
    assert t.names() == [name] * count
    assert t.names("exile") == []


def test_the_total_of_each_opponent() -> None:
    text = "Each opponent exiles cards from the top of their library until that player has exiled cards with total mana value 20 or greater."
    t = Table(hand=[spell("Laugh Call", text)])
    t.cast("Laugh Call")
    # Their library is only lands: it ends when there are no more.
    assert t.game.observe(0).players[1].library_size == 0
    assert t.drawn() == 0


def test_one_of_two_is_sacrificed() -> None:
    text = "Choose two target creatures controlled by the same player. That player sacrifices one of them of their choice."
    t = Table(["Small Cub"], [spell("Blame Call", text)], ["Small Cub", "Big Cub", "Small Rat"])
    t.cast("Blame Call", "Big Cub", "Small Rat")
    left = t.names(player=1)
    assert len(left) == 2
    assert "Small Cub" in left
    assert t.names() == ["Small Cub"]


def test_one_and_the_other() -> None:
    text = "Choose two target creatures controlled by the same player. Exile one of those creatures and put two +1/+1 counters on the other."
    t = Table([], [spell("Hunger Call", text)], ["Big Cub", "Small Rat"])
    t.cast("Hunger Call", "Big Cub", "Small Rat", "Big Cub")
    assert (t.names("exile", 1), t.names(player=1)) == (["Big Cub"], ["Small Rat"])
    assert t.the("Small Rat").counters == {"+1/+1": 2}
    # Of two players, they can't both be chosen.
    t = Table(["Small Cub"], ["Hunger Call"], ["Big Cub"])
    assert t.options(T.Cast, "Hunger Call") == []


@pytest.mark.parametrize(("cats", "counters"), [(0, {"+1/+1": 1}), (1, {})])
def test_three_that_share_a_creature_type(cats: int, counters: dict[str, int]) -> None:
    text = "When Seek Cub enters, if you control three or more creatures that share a creature type, put a +1/+1 counter on Seek Cub."
    add(card("Seek Cub", text))
    t = Table(["Small Cub", "Small Rat" if cats else "Big Cub"], ["Seek Cub"])
    t.cast("Seek Cub")
    assert t.the("Seek Cub").counters == counters


@pytest.mark.parametrize(
    ("hand", "counters"),
    [(["Small Cub"] * 3, {"+1/+1": 2}), (["Small Cub", "Plain Spell"], {})],
)
def test_two_that_share_a_card_type(hand: list[str], counters: dict[str, int]) -> None:
    text = (
        "When Rowdy Cub enters, discard two cards at random. If two cards that share a card type are "
        "discarded this way, put two +1/+1 counters on Rowdy Cub."
    )
    add(card("Rowdy Cub", text))
    t = Table([], ["Rowdy Cub", *hand])
    t.cast("Rowdy Cub")
    assert len(t.names("hand")) == len(hand) - 2
    assert t.the("Rowdy Cub").counters == counters


def test_of_the_type_that_was_given_up() -> None:
    text = (
        "As an additional cost to cast this spell, sacrifice a creature.\n"
        "Destroy all creatures that share a creature type with the sacrificed creature. They can't be regenerated."
    )
    t = Table(["Small Rat"], [spell("Sick Call", text)], ["Small Cub", "Small Rat"])
    t.cast("Sick Call")
    assert (t.names(), t.names(player=1)) == ([], ["Small Cub"])


# ---- Few, but found on cards with two faces ----


def test_transforms_only_what_can() -> None:
    text = "Transform any number of Rats you control."
    add(
        two(
            "transform",
            card("Day Rat", "", "Creature — Rat"),
            card("Night Rat", "", "Creature — Rat", power="4"),
        )
    )
    t = Table(["Day Rat", "Small Rat"], [spell("Moon Call", text)])
    t.cast("Moon Call", "Day Rat", "Small Rat")
    assert t.names() == ["Night Rat", "Small Rat"]


def test_exiles_the_graveyards_of_those_chosen() -> None:
    text = "Exile any number of target players' graveyards."
    t = Table(hand=[spell("Dust Call", text), "Drop Spell", "Small Cub"], graveyard=["Big Cub"])
    t.cast("Dust Call")
    assert "Big Cub" in t.names("graveyard")
    t = Table(hand=["Dust Call"], graveyard=["Big Cub"])
    t.cast("Dust Call", T.Player(0))
    assert t.names("exile") == ["Big Cub"]


def test_double_and_trample() -> None:
    text = "Until end of turn, double target creature's power and toughness and it gains trample."
    t = Table(["Big Cub"], [spell("Grow Call", text)])
    t.cast("Grow Call", "Big Cub")
    assert t.size("Big Cub") == (10, 10)
    assert "Trample" in t.keywords("Big Cub")
    next_upkeep(t)
    assert t.size("Big Cub") == (5, 5)


def test_a_card_at_random_from_the_graveyard() -> None:
    text = "Exile a creature card from your graveyard at random."
    t = Table(hand=[spell("Odd Call", text)], graveyard=["Plain Spell", "Small Cub"])
    t.cast("Odd Call")
    assert t.names("exile") == ["Small Cub"]


def test_an_opponent_whose_two_creatures_are_chosen() -> None:
    text = "Choose two target creatures controlled by the same opponent. That player chooses and sacrifices one of those creatures. Put a -1/-1 counter on the other."
    t = Table(["Small Cub", "Small Rat"], [spell("Even Call", text)], ["Big Cub"])
    assert t.options(T.Cast, "Even Call") == []
    t = Table([], ["Even Call"], ["Big Cub", "Big Cub"])
    t.cast("Even Call", "Big Cub", "Big Cub")
    assert t.the("Big Cub").counters == {"-1/-1": 1}


def test_what_stays_refused() -> None:
    for text in (
        "Choose two target creatures controlled by the same player. That player sacrifices one of them.\nExile the other at random.",
        "Exile cards from the top of your library until you exile cards with total power 4 or greater.",
        "Transform any number of target Rats.",
        "Exile a creature card from a graveyard at random.",
    ):
        assert refused(card("Unclear Cub", text, "Sorcery")), text


def test_for_every_other_attacker() -> None:
    text = "Target creature gets +1/+1 until end of turn for each other creature you control."
    t = Table(["Small Cub", "Big Cub", "Small Rat"], [spell("Herd Call", text)])
    t.cast("Herd Call", "Big Cub")
    assert t.size("Big Cub") == (7, 7)
