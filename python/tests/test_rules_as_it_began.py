"""How things were as the turn began, and other small questions that the engine can answer now.

Played as the texts, the rulings and the rules say, in the language of the cards' tests.
"""

from test_rules_choices import printed

from mtg_playtest import script


def run(lines: str) -> None:
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


def play(card: str, lines: str) -> None:
    printed(card)
    run(lines)


def test_the_hand_as_the_turn_began() -> None:
    """In a second upkeep too it is the hand that there was then. [CR 608.2i]"""
    play("Mindstorm Crown", """
    me: Mindstorm Crown; Paradox Haze (on me)
    start: opp main
    to my draw
    = me hand 3 Wastes
    = me life 20
    """)  # fmt: skip


def test_one_damage_with_a_card_in_hand() -> None:
    play("Mindstorm Crown", """
    me: 2 Mindstorm Crown
    me hand: Shock
    start: opp main
    to my draw
    = me life 18
    = me hand Shock; Wastes
    """)  # fmt: skip


def test_untapped_lands_as_the_turn_began() -> None:
    """They have untapped since. It knows of them even if it wasn't there. [CR 608.2i]"""
    play("Power Surge", """
    me: Power Surge
    me lands: Forest
    opp lands: 5 Island
    opp hand: Opt
    start: opp upkeep
    opp cast Opt
    to opp main
    = opp life 15
    to my upkeep
    = me life 19
    to opp upkeep
    = opp life 11
    """)  # fmt: skip


def test_started_the_turn_untapped() -> None:
    """[CR 603.4]"""
    play("Rasputin Dreamweaver", """
    me hand: Rasputin Dreamweaver
    cast Rasputin Dreamweaver
    = Rasputin Dreamweaver dream 7
    activate Rasputin Dreamweaver
    activate Rasputin Dreamweaver
    to my upkeep
    resolve
    = Rasputin Dreamweaver dream 6
    attack Rasputin Dreamweaver
    to my upkeep
    = Rasputin Dreamweaver dream 6
    """)  # fmt: skip


def test_a_land_was_explored() -> None:
    """As it was revealed. [CR 701.44a]"""
    play("Nicanzil, Current Conductor", """
    me: Nicanzil, Current Conductor
    me hand: Merfolk Branchwalker; Forest
    me library: Island
    cast Merfolk Branchwalker -> Forest
    = me hand Island
    = Nicanzil, Current Conductor +1/+1 0
    = Merfolk Branchwalker +1/+1 0
    """)  # fmt: skip


def test_a_nonland_card_was_explored() -> None:
    play("Nicanzil, Current Conductor", """
    me: Nicanzil, Current Conductor
    me hand: Merfolk Branchwalker; Forest
    me library: Shock
    cast Merfolk Branchwalker -> yes
    = me hand Forest
    = me graveyard Shock
    = Nicanzil, Current Conductor +1/+1 1
    = Merfolk Branchwalker +1/+1 1
    """)  # fmt: skip


def test_counters_on_a_creature_of_an_opponent() -> None:
    """One after another, not all on the same one if you like. [CR 118.3, 702.24a]"""
    play("Sheltering Ancient", """
    me: Sheltering Ancient
    opp: Hill Giant; Memnite
    start: opp main
    to my upkeep -> yes; Hill Giant
    = Hill Giant +1/+1 1
    to opp main
    to my upkeep -> yes; Hill Giant; Memnite
    = Hill Giant +1/+1 2
    = Memnite +1/+1 1
    = me board Sheltering Ancient
    """)  # fmt: skip


def test_nothing_to_put_them_on() -> None:
    play("Sheltering Ancient", """
    me: Sheltering Ancient; Hill Giant
    start: opp main
    to my draw
    = me board Hill Giant
    = Hill Giant +1/+1 0
    """)  # fmt: skip


def test_the_others_draw_up_to_three() -> None:
    """[CR 101.4]"""
    run("""
    me hand: Indentured Djinn
    cast Indentured Djinn -> 2
    = me hand none
    = opp hand 2 Wastes
    """)  # fmt: skip


def test_only_the_graveyard_can_be_searched() -> None:
    """[CR 101.2, 608.2d]"""
    run("""
    me: Mindlock Orb
    me hand: Vraska's Scorn
    me graveyard: Vraska, Scheming Gorgon
    me library: Vraska, Scheming Gorgon; Shock
    cast Vraska's Scorn -> opp; yes
    = me hand Vraska, Scheming Gorgon
    = me top Vraska, Scheming Gorgon
    """)  # fmt: skip


def test_either_or_both_can_be_searched() -> None:
    run("""
    me hand: Vraska's Scorn
    me graveyard: Vraska, Scheming Gorgon
    cast Vraska's Scorn -> opp; yes; graveyard
    = me hand Vraska, Scheming Gorgon
    """)  # fmt: skip


def test_spelljack_and_a_land_on_the_back() -> None:
    """The card can be played as a land too. [CR 712.9]"""
    run("""
    me hand: Spelljack
    opp hand: Valakut Awakening
    opp cast Valakut Awakening ...
    cast Spelljack -> Valakut Awakening
    = opp exile Valakut Awakening
    to my main
    play Valakut Awakening
    = me board Valakut Stoneforge
    """)  # fmt: skip
