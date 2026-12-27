"""Instructions that are followed again, and what somebody "may have" somebody else do.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from test_library import Table
from test_rules_unless import meaning, new

from mtg_cards import Refused


@pytest.mark.parametrize(
    ("text", "types", "expected"),
    [
        (
            "You may have target creature get +2/+0 until end of turn.",
            "Sorcery",
            "May(then: [Lasting(what: Target(0), does: [Boost(power: N(2))])])",
        ),
        (
            "Whenever you draw a card, you may have target player mill two cards.",
            "Enchantment",
            "May(then: [Mill(who: Target(0), count: N(2))])",
        ),
        # What becomes of the target is up to them, and not whether it is one.
        (
            "Destroy target creature. You may have that creature's controller lose 2 life.",
            "Sorcery",
            "May(then: [LoseLife(who: Controller(Target(0)), amount: N(2))])",
        ),
    ],
)
def test_its_meaning(text: str, types: str, expected: str) -> None:
    assert expected in meaning(text, types)


@pytest.mark.parametrize(
    "text",
    [
        # What was found before the last time isn't known any more.
        "Reveal the top card of your library and put that card into your hand. You may repeat this "
        "process any number of times. Destroy those cards.",
        "Draw a card. Repeat this process for each creature.",
        "You may have target creature frob until end of turn.",
        # Is it both that are up to you?
        "You may have target player draw a card or lose 1 life.",
    ],
)
def test_what_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        meaning(text)


def test_once_more() -> None:
    name = new("Test Twice", "Scry 1, then draw a card. Repeat this process once. You gain 1 life.")
    t = Table([], [name])
    t.cast(name)
    assert (t.drawn(), t.life()) == (2, (21, 20))


def test_as_long_as_it_works() -> None:
    """Each time it is about the cards milled that time, and not about those before."""
    name = new(
        "Test Grinder",
        "Mill two cards. If two cards that share a color were milled this way, draw a card and "
        "repeat this process.",
    )
    for library, drawn, milled in (
        ({"Forest": 9}, 0, 2),
        ({"Runeclaw Bear": 7}, 2, 5),
    ):
        t = Table([], [name], library=library)
        t.cast(name)
        assert len(t.cards("hand")) == drawn
        assert len(t.cards("graveyard")) == milled + 1


def test_until_it_is_declined() -> None:
    name = new(
        "Test Bargainer",
        "You lose 1 life and draw a card. You may repeat this process any number of times.",
    )
    t = Table([], [name])
    t.cast(name, yes=False)
    assert (t.drawn(), t.life()) == (1, (19, 20))


def test_you_may_have_them_do_it() -> None:
    name = new("Test Drain", "You may have target opponent lose 2 life. If you do, draw a card.")
    for yes, life, drawn in (True, 18, 1), (False, 20, 0):
        t = Table([], [name])
        t.cast(name, yes=yes)
        assert (t.life(), t.drawn()) == ((20, life), drawn)


def test_it_isnt_what_was_paid() -> None:
    """ "It" after a cost that is about something else: only what the effect mentions itself."""
    text = "Sacrifice a creature: Target creature gets +1/+1 until end of turn. Untap it."
    assert "Untap(Target(0))" in meaning(text, "Enchantment")
    with pytest.raises(Refused):
        meaning("Sacrifice a creature: Untap it.", "Enchantment")


def test_a_copy_of_what_was_chosen() -> None:
    """Cytoshape: the target isn't what it becomes a copy of."""
    text = (
        "Choose a nonlegendary creature on the battlefield. Target creature becomes a copy of that "
        "creature until end of turn."
    )
    assert 'BecomeCopy(what: Target(0), of: Slot("chosen"), until: EndOfTurn)' in meaning(text)
