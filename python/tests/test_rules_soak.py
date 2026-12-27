"""What `mtg-cards soak` found: abilities that did nothing when cards were really played."""

import pytest
from combat_texts import meaning, new

from mtg_playtest import script, soak


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


def test_an_aura_is_found_after_what_it_was_on_has_died() -> None:
    # [CR 400.7f]
    name = new(
        "Test Halo",
        "Enchant creature\nWhen enchanted creature dies, return this card to its owner's hand.",
        "Enchantment — Aura",
    )
    play(f"""
      me: Runeclaw Bear
      me hand: Shock; {name}
      cast {name} -> Runeclaw Bear
      cast Shock -> Runeclaw Bear
      = me hand {name}
      = me graveyard Runeclaw Bear; Shock
    """)


def test_an_equipment_stays_the_same_object() -> None:
    text = "Whenever equipped creature dies, attach ~ to target creature you control.\nEquip {1}"
    assert "attached" not in meaning(text, "Artifact — Equipment")
    assert "Now(This)" not in meaning(text, "Artifact — Equipment")


def test_who_gets_a_counter_when_a_victim_dies() -> None:
    # Vampiric Embrace put it on the creature that had died.
    name = new(
        "Test Embrace",
        "Enchant creature\nWhenever a creature dealt damage by enchanted creature this turn dies, "
        "put a +1/+1 counter on that creature.",
        "Enchantment — Aura",
    )
    play(f"""
      me: Hill Giant; {name} (on Hill Giant)
      opp: Runeclaw Bear
      attack Hill Giant | Runeclaw Bear blocks Hill Giant
      to main2
      = Hill Giant +1/+1 1
    """)


# ---- The program itself ----


@pytest.mark.parametrize("name", ["Soul Warden", "Prodigal Sorcerer"])
def test_soak_sees_what_a_card_does(name: str) -> None:
    seen, why = soak.play_bare([name], 0, 1)
    assert why is None
    assert not soak.missing(name, seen)


def test_soak_says_what_never_happened() -> None:
    left = soak.missing("Soul Warden", {"Soul Warden": ["cast", "resolved"]})
    assert left == {"Soul Warden#0 Triggered: never used"}


def test_soak_through_the_playtester() -> None:
    odd, why = soak.play_page(["Soul Warden", "Prodigal Sorcerer"], 0, 1)
    assert (odd, why) == ({}, None)


def test_it_is_the_card_in_the_graveyard() -> None:
    # Jocasta, Automaton Avenger returned the commander.
    ron = meaning(
        "Whenever you attack with two or more creatures, if this card is in your graveyard, you "
        "may return it to your hand."
    )
    assert "Move(what: This, to: Hand)" in ron
    assert "Triggering" not in ron


def test_an_ability_that_exiles_its_card_from_the_graveyard() -> None:
    # 69 cards could never pay for it.
    play("""
      me graveyard: Trustworthy Scout
      me library: Trustworthy Scout
      activate Trustworthy Scout -> Trustworthy Scout
      = me hand Trustworthy Scout
      = me exile Trustworthy Scout
    """)


def test_each_other_player() -> None:
    # "Not you" alone fits no player at all.
    text = (
        "At the beginning of each other player's draw step, that player draws an additional card."
    )
    name = new("Test Well", text, "Enchantment")
    play(f"""
      me: {name}
      to opp main
      = opp library 28
    """)
