"""What each player does with a number of their own, for all at once, and other costs for abilities.

Played as the texts and the rules say, in the language of the cards' tests.
"""

import pytest
from test_rules_choices import new, printed

from mtg_playtest import script


def play(card: str, lines: str) -> None:
    printed(card)
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- As many for each player as they have ----


def test_as_many_zombies_as_each_discarded() -> None:
    """[CR 608.2e]"""
    play("Awaken the Erstwhile", """
    me hand: Awaken the Erstwhile; Shock
    opp hand: Shock; Memnite; Hill Giant
    cast Awaken the Erstwhile
    = me count Zombie 1
    = opp count Zombie 3
    = opp hand none
    """)  # fmt: skip


def test_a_cat_for_each_untapped_forest() -> None:
    play("Waiting in the Weeds", """
    me hand: Waiting in the Weeds
    me lands: 5 Forest
    opp: 2 Forest; Forest (tapped)
    opp lands: none
    cast Waiting in the Weeds
    = me count Cat 2
    = opp count Cat 2
    """)  # fmt: skip


def test_as_many_cards_as_in_each_hand() -> None:
    play("Folio of Fancies", """
    me: Folio of Fancies
    opp hand: Shock; Memnite; Hill Giant
    activate Folio of Fancies #2
    = opp library 27
    = me library 30
    """)  # fmt: skip


@pytest.mark.parametrize("kicked, left", [("", 22), (" -> kicked 2", 15)])
def test_eight_cards_or_half_of_them(kicked: str, left: int) -> None:
    play("Maddening Cacophony", f"""
    me hand: Maddening Cacophony
    cast Maddening Cacophony{kicked}
    = opp library {left}
    = me library 30
    """)  # fmt: skip


# ---- The same thing chosen by two players ----


def test_what_both_chose_gets_two_counters() -> None:
    """[CR 122.1, 608.2e]"""
    play("Eye of Doom", """
    me hand: Eye of Doom
    opp: Hill Giant; Memnite
    cast Eye of Doom -> Hill Giant; Hill Giant
    = Hill Giant doom 2
    = Memnite doom 0
    activate Eye of Doom
    = opp board Memnite
    """)  # fmt: skip


# ---- Another cost for an ability ----


def test_a_loyalty_counter_rather_than_crewing() -> None:
    """[CR 118.9, 702.122a]"""
    play("Heart of Kiran", """
    me: Heart of Kiran; Jace Beleren
    activate Heart of Kiran
    = Jace Beleren loyalty 2
    = Heart of Kiran is Creature
    """)  # fmt: skip
    # Not enough power, and nobody with a loyalty counter.
    play(
        "Heart of Kiran",
        """
    me: Heart of Kiran; Memnite
    = me cant activate Heart of Kiran
    """,
    )


def test_the_first_equip_ability_each_turn() -> None:
    """[CR 118.9, 702.6a]"""
    play("Bruenor Battlehammer", """
    me: Bruenor Battlehammer; Bonesplitter; Loxodon Warhammer; Memnite
    me lands: none
    activate Loxodon Warhammer -> Memnite
    = Memnite 6/1
    = me cant activate Bonesplitter
    """)  # fmt: skip


def test_the_first_equip_ability_of_your_turns_at_any_time() -> None:
    play("Forge Anew", """
    me: Forge Anew; Loxodon Warhammer; Memnite
    me lands: none
    attack Memnite ...
    activate Loxodon Warhammer -> Memnite
    = Memnite 4/1
    """)  # fmt: skip
    play(
        "Forge Anew",
        """
    me: Forge Anew; Loxodon Warhammer; Memnite
    start: opp main
    = me cant activate Loxodon Warhammer
    """,
    )


def test_cycling_for_nothing_with_a_full_hand() -> None:
    """[CR 118.9, 702.29a]"""
    play("New Perspectives", """
    me: New Perspectives
    me lands: none
    me hand: Drifting Meadow; 6 Wastes
    activate Drifting Meadow
    = me graveyard Drifting Meadow
    """)  # fmt: skip
    play(
        "New Perspectives",
        """
    me: New Perspectives
    me lands: none
    me hand: Drifting Meadow; 5 Wastes
    = me cant activate Drifting Meadow
    """,
    )


def test_the_first_card_cycled_each_turn() -> None:
    play("Gavi, Nest Warden", """
    me: Gavi, Nest Warden
    me lands: none
    me hand: Drifting Meadow; Slippery Karst
    activate Drifting Meadow
    = me graveyard Drifting Meadow
    = me cant activate Slippery Karst
    """)  # fmt: skip


# ---- What convoked it ----


def test_two_counters_for_each_that_convoked_it() -> None:
    """[CR 702.51c]"""
    play("Ancient Imperiosaur", """
    me: Memnite; Llanowar Elves; Hill Giant
    me lands: 4 Forest
    me hand: Ancient Imperiosaur
    cast Ancient Imperiosaur
    = Ancient Imperiosaur 12/12
    """)  # fmt: skip


# ---- What is known by how it was cast ----


def test_a_spell_from_exile_costs_two_more() -> None:
    """[CR 118.8, 601.2f]"""
    game = """
    me hand: Elite Spellbinder
    opp hand: Shock
    opp lands: {} Mountain
    cast Elite Spellbinder -> opp; Shock
    = opp exile Shock
    to opp main
    """
    play("Elite Spellbinder", game.format(2) + "= opp cant cast Shock")
    play("Elite Spellbinder", game.format(3) + "opp cast Shock -> me\n= me life 18")


# ---- Tokens for the controllers of several things ----


def test_tokens_for_what_was_destroyed_come_at_once() -> None:
    """[CR 111.2, 603.2c, 608.2h] "One or more" sees them once, whoever gets them, and nobody gets one
    for what wasn't destroyed."""
    new("One Or More", "Whenever one or more creatures enter, you gain 1 life.", "Enchantment")
    text = "Destroy all creatures. They can't be regenerated. For each creature destroyed this way, its "
    text += "controller creates a 1/1 white Spirit creature token with flying."
    new("March Of All", text, "Sorcery")
    play("Hill Giant", """
    me: Hill Giant; Memnite; One Or More
    opp: Goblin Piker; Darksteel Myr
    me hand: March Of All
    cast March Of All
    = me count Spirit 2
    = opp count Spirit 1
    = opp board has Darksteel Myr
    = me life 21
    """)  # fmt: skip
