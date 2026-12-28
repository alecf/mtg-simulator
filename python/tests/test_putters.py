"""Who the parser says puts a card onto the battlefield."""

import pytest

from mtg_cards.rules.who_puts_it_there import by_others, putter


@pytest.mark.parametrize(
    ("text", "others"),
    [
        ("Return target creature card from your graveyard to the battlefield.", [False]),
        ("Each player puts a creature card from their graveyard onto the battlefield.", [True]),
        (
            "Destroy target creature. Its controller may search their library for a basic land card, "
            "put it onto the battlefield tapped, then shuffle.",
            [True],
        ),
        # Whoever is in the condition doesn't do it.
        (
            "Whenever an opponent sacrifices a permanent, put that card onto the battlefield under "
            "your control.",
            [False],
        ),
        (
            "Target opponent exiles the top card of their library, then you put it onto the "
            "battlefield under your control.",
            [False],
        ),
        (
            "Return a creature card from your graveyard to the battlefield, then that player returns "
            "a creature card from their graveyard to the battlefield.",
            [False, True],
        ),
        ("Each player who does puts a card from their hand onto the battlefield.", [True]),
        ("Repeat this process until no one puts a card onto the battlefield.", []),
    ],
)
def test_who_does_it(text: str, others: list[bool]) -> None:
    assert by_others(text) == others


def test_who_that_is() -> None:
    move = 'Move(what: Slot("it"), to: Battlefield'
    assert putter(f"{move}, under: Owner", "") == 'Owner(Slot("it"))'
    assert putter(f"{move}, under: Player(Controller(Triggering))", "") == "Controller(Triggering)"
    assert putter(move, "Target opponent puts a card onto the battlefield.") == "Target(0)"
    assert putter(move, "") is None
