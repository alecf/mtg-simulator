"""Wordings of cards with several faces, Sagas, and Vehicles that few others have, from their Oracle text.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import OPPONENT, Table
from test_rules_sheets import add, card, refused, two

THEN = "When you next cast a creature spell this turn, "


def test_next_creature_enters_with_a_counter() -> None:
    add(
        card(
            "Smith Bear",
            f"{{1}}: {THEN}that creature enters with two additional +1/+1 counters on it.",
        )
    )
    add(card("Small Bear", ""), card("Late Bear", ""))
    t = Table(["Smith Bear"], hand=["Small Bear", "Late Bear"])
    t.activate("Smith Bear")
    t.cast("Small Bear")
    t.cast("Late Bear")
    assert (t.size("Small Bear"), t.size("Late Bear")) == ((4, 4), (2, 2))


def test_next_creature_gains_haste() -> None:
    # What it was given as a spell, it has as a permanent. [CR 400.7a]
    add(card("Quick Bear", f"{{1}}: {THEN}it gains haste until end of turn."))
    t = Table(["Quick Bear"], hand=["Small Bear", "Late Bear"])
    t.activate("Quick Bear")
    t.cast("Small Bear")
    t.cast("Late Bear")
    assert t.keywords("Small Bear") == {"Haste"}
    assert t.keywords("Late Bear") == set()


def test_only_what_was_discarded_counts() -> None:
    front = card(
        "Reading Bear",
        "{1}: Draw a card, then discard a card. If a creature card is discarded this way, untap this "
        "creature, then transform it.",
    )
    add(two("transform", front, card("Raging Bear", "")))
    for discarded, becomes in (("Shock", "Reading Bear"), ("Runeclaw Bear", "Raging Bear")):
        t = Table(["Reading Bear"], hand=["Shock", "Runeclaw Bear"], library={"Runeclaw Bear": 9})
        t.activate("Reading Bear", discarded)
        assert t.names("graveyard") == [discarded]
        assert t.names() == [becomes]


def test_counters_removed_and_turned_over() -> None:
    front = card(
        "Omen Bear",
        "{1}: Put an omen counter on this creature. Then if it has two or more omen counters on it, "
        "remove those counters and transform it.",
    )
    add(two("transform", front, card("Doom Bear", "")))
    t = Table(["Omen Bear"])
    t.activate("Omen Bear")
    assert t.names() == ["Omen Bear"]
    t.activate("Omen Bear")
    assert t.names() == ["Doom Bear"]
    assert not t.the("Doom Bear").counters


def test_one_from_each_graveyard() -> None:
    add(card("Grave Bear", "{1}: Exile a creature card from each graveyard."))
    t = Table(["Grave Bear"], graveyard=["Small Bear", "Shock"])
    t.activate("Grave Bear")
    assert (t.names("graveyard"), t.names("exile")) == (["Shock"], ["Small Bear"])


def test_a_token_with_a_name() -> None:
    add(
        card(
            "Awoken Bear",
            "{1}: Create Ashaya, the Awoken World, a legendary 4/4 green Bear creature token.",
        )
    )
    t = Table(["Awoken Bear"])
    t.activate("Awoken Bear")
    assert t.names() == ["Ashaya, the Awoken World", "Awoken Bear"]


def test_mills_as_many_as_it_costs() -> None:
    add(
        card(
            "Miller Bear",
            "Sacrifice this creature: Target player mills cards equal to this creature's power.",
        )
    )
    t = Table(["Miller Bear"])
    t.activate("Miller Bear", OPPONENT)
    assert len(t.cards("graveyard", 1)) == 2


@pytest.mark.parametrize(
    "text",
    [
        # Each has a number of their own.
        "{1}: Each opponent mills cards equal to the number of cards in their hand.",
        # It isn't the spell that gains it, and what else it is isn't clear enough.
        "Whenever you cast a spell, put a +1/+1 counter on this creature and it gains haste until end "
        "of turn.",
        # Whose haste is this?
        "{1}: Draw a card. It gains haste until end of turn.",
    ],
)
def test_refused(text: str) -> None:
    assert refused(card("Odd Bear", text))
