"""What a look at all rules together brought up: general rules that dropped a part of a sentence, or
took it for something else, while a rule for one card hid that."""

import pytest
from test_audit_read11 import game
from test_rules_choices import meaning, refused

SORIN = "Sorin the Mirthless"


@pytest.mark.parametrize(("answer", "life", "hand"), [("yes", 14, ["Craw Wurm"]), ("no", 20, [])])
def test_life_only_for_a_card_that_was_taken(answer: str, life: int, hand: list[str]) -> None:
    """ "You may reveal that card and put it into your hand. If you do, ...": it was looked at in either
    case. Craw Wurm's mana value is 6. [CR 608.2c]"""
    t = game(SORIN, l0="Craw Wurm")
    t.activate(SORIN, f"0:{answer}")
    assert (t.life()[0], t.names("hand")) == (life, hand)


def test_asked_when_it_is_done() -> None:
    """Whether it attacked is known only as the turn ends, whichever comes first in the sentence."""
    first = "At the beginning of the next end step, destroy it if it didn't attack this turn."
    last = "Destroy it at the beginning of the next end step if it didn't attack this turn."
    for text in (first, last):
        ron = meaning(f"Untap target creature. {text}", "Sorcery")
        assert ron.index("Delayed(") < ron.index("Attacked")
    refused(
        "Untap target creature. Sacrifice it at the beginning of the next end step if it's red."
    )


def test_them_are_both() -> None:
    ron = meaning(
        "{T}: Tap ~ and all Goblins you control. An opponent gains control of them.",
        "Creature — Goblin",
    )
    assert 'Lasting(what: Each([This, All([Subtype("Goblin")' in ron
