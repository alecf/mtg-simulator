"""Single cards about cards between zones, once more.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import new

from mtg_cards import Refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


def test_cast_out_of_your_graveyard_this_turn() -> None:
    """[CR 601.3]"""
    name = new(
        "Tapping Lord",
        "{T}: You may cast target creature card from your graveyard this turn.",
        power="1",
        toughness="1",
    )
    play(f"""
      me: {name}
      me graveyard: 2 Grizzly Bears
      = me cant cast Grizzly Bears
      activate {name} -> Grizzly Bears
      cast Grizzly Bears
      = me count Grizzly Bears 1
      = me graveyard Grizzly Bears
    """)
    again = new(
        "Lent Spell",
        "Choose an instant or sorcery card in your graveyard. You may cast it this turn. If that spell would be put into your graveyard, exile it instead.",
        "Sorcery",
        mana_cost="{0}",
    )
    play(f"""
      me hand: {again}
      me graveyard: Shock
      cast {again} -> Shock
      cast Shock -> opp
      = opp life 18
      = me exile Shock
    """)


def test_play_the_milled_card() -> None:
    name = new("Milling Ark", "{T}: Mill a card. You may play that card this turn.", "Artifact")
    play(f"""
      me: {name}
      me library: Island
      activate {name}
      play Island
      = me count Island 5
    """)


def test_a_cost_that_is_only_given_stays_refused() -> None:
    """Ninja Teen: on the stack the engine forgets the given ability, and undoes the cast without a
    word. [CR 400.7g]"""
    with pytest.raises(Refused):
        new(
            "Lending Class",
            "Creature cards in your graveyard have sneak {3}{B}.\nYou may cast creature spells from "
            "your graveyard using their sneak abilities.",
            "Enchantment",
        )
