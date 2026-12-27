"""Casting cards from hands and graveyards while something resolves, and for the rest of a turn.

What is expected here was written from the text and the rules, not from the definitions.
"""

from combat_texts import meaning, new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


def test_one_of_the_graveyard_is_exiled_after_it() -> None:
    """[CR 608.2g, 614.1a]"""
    name = new(
        "Test Diviner",
        "You may cast an instant or sorcery spell from your graveyard with mana value 2 or less "
        "without paying its mana cost. If that spell would be put into your graveyard, exile it "
        "instead.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock; Murder; Memnite
      cast {name} -> Shock; opp
      = opp life 18
      = me exile Shock
      = me graveyard Murder; Memnite; {name}
    """)
    play(f"""
      me hand: {name}
      me graveyard: Shock
      cast {name}
      = opp life 20
      = me exile none
      = me graveyard Shock; {name}
    """)


def test_only_what_was_cast_this_way_is_exiled() -> None:
    """A card that stayed where it was is a card like any other later."""
    name = new(
        "Test Primordial",
        "When ~ enters, you may cast target instant or sorcery card from your graveyard without "
        "paying its mana cost. If that spell would be put into your graveyard, exile it instead.",
    )
    play(f"""
      me hand: {name}; Snapcaster Mage
      me graveyard: Shock
      cast {name} -> Shock
      = me graveyard Shock
    """)


def test_an_instant_is_exiled_and_a_creature_is_not() -> None:
    name = new(
        "Test Scholar",
        "When ~ enters, you may cast target instant, sorcery, or artifact card from your graveyard "
        "without paying its mana cost. If an instant or sorcery spell cast this way would be put "
        "into your graveyard, exile it instead.",
    )
    play(f"""
      me hand: {name}
      me graveyard: Memnite
      opp hand: Shock
      cast {name} -> Memnite; Memnite
      = me board has Memnite
      opp cast Shock -> Memnite
      = me graveyard Memnite
    """)


def test_no_more_than_the_other_spell() -> None:
    """[CR 202.3, 608.2h]"""
    name = new(
        "Test Reinterpretation",
        "Counter target spell. You may cast a spell with equal or lesser mana value from your hand "
        "without paying its mana cost.",
        "Instant",
    )
    play(f"""
      me hand: {name}; Hill Giant; Runeclaw Bear
      opp hand: Grizzly Bears
      start: opp main
      opp cast Grizzly Bears ...
      cast {name} -> Grizzly Bears; Runeclaw Bear
      = me board has Runeclaw Bear
      = me hand Hill Giant
      = opp graveyard Grizzly Bears
    """)


def test_if_it_is_not_cast() -> None:
    name = new(
        "Test Search",
        "You may cast a creature spell from your hand with mana value 2 or less without paying its "
        "mana cost. If you don't, you gain 3 life.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}; Runeclaw Bear
      cast {name} -> Runeclaw Bear
      = me board has Runeclaw Bear
      = me life 20
    """)
    play(f"""
      me hand: {name}; Runeclaw Bear
      cast {name}
      = me life 23
    """)
    play(f"""
      me hand: {name}; Hill Giant
      cast {name}
      = me life 23
    """)


def test_if_it_was_cast() -> None:
    name = new(
        "Test Mastermind",
        "When ~ enters, you may cast target instant or sorcery card with mana value less than or "
        "equal to ~'s power from your graveyard. If that spell would be put into your graveyard, "
        "exile it instead. If you cast a spell this way, put a +1/+1 counter on ~.",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock; Murder
      cast {name} -> Shock; Shock; opp
      = opp life 18
      = me exile Shock
      = {name} +1/+1 1
    """)
    play(f"""
      me hand: {name}
      me graveyard: Shock
      cast {name} -> Shock
      = {name} +1/+1 0
    """)


def test_a_whole_graveyard_for_a_turn() -> None:
    """[CR 601.3, 305.1]"""
    name = new(
        "Test Will",
        "Until end of turn, you may play lands and cast spells from your graveyard. If a card would "
        "be put into your graveyard from anywhere this turn, exile that card instead.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me graveyard: Forest; Shock
      = me cant cast Shock
      cast {name}
      play Forest
      cast Shock -> opp
      = opp life 18
      = me exile Shock; {name}
      = me graveyard none
    """)
    zombies = new(
        "Test Untouched", "You may cast Zombie spells from your graveyard this turn.", "Sorcery"
    )
    play(f"""
      me hand: {zombies}
      me graveyard: Walking Corpse; Runeclaw Bear
      cast {zombies}
      = me cant cast Runeclaw Bear
      cast Walking Corpse
      = me board has Walking Corpse
    """)


def test_two_of_those_exiled() -> None:
    name = new(
        "Test Conjuring",
        "Exile the top three cards of your library. You may cast up to two sorcery spells with mana "
        "value 3 or less from among them without paying their mana costs. Put the exiled cards not "
        "cast this way on the bottom of your library in a random order.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Divination; Lava Spike; Divination
      cast {name} -> Lava Spike; opp; Divination
      = opp life 17
      = me library 29
      = me exile none
    """)


def test_what_stays_refused() -> None:
    refused(
        "You may cast up to two sorcery spells with total mana value 6 or less from your graveyard "
        "without paying their mana costs.",
        "Sorcery",
    )
    # For what it costs, any card that can be cast as an instant: not only instant cards.
    refused("You may cast an instant spell from your graveyard.", "Sorcery")
    # Nothing is known of the spell that it is compared with.
    refused(
        "You may cast a spell with lesser mana value from your hand without paying its mana cost.",
        "Sorcery",
    )
    ron = meaning(
        "Whenever ~ attacks, you may cast up to one target instant card from an opponent's graveyard "
        "without paying its mana cost."
    )
    assert "In(Graveyard), OwnedBy(Opponents)], min: N(0))" in ron


def test_mana_of_any_type_while_it_is_being_paid() -> None:
    """By then the card is a spell, and no longer where it was. [CR 601.2h, 609.4b]"""
    thief = new(
        "Casting Thief",
        "When this creature enters, you may cast target instant or sorcery card from a graveyard, and mana of any type can "
        "be spent to cast that spell. If that spell would be put into a graveyard, exile it instead.",
        mana_cost="{U}",
    )
    play(f"""
      me lands: 9 Island
      me hand: {thief}
      opp graveyard: Shock
      cast {thief} -> Shock; Shock; opp
      = opp life 18
      = opp exile Shock
    """)
    reader = new(
        "Casting Reader",
        "When this creature enters, target opponent reveals their hand. You choose a nonland card from it. Exile that card.\n"
        "As long as there are seven or more cards in your graveyard, you may cast the exiled card, and mana of any type can "
        "be spent to cast that spell.",
        mana_cost="{U}",
    )
    play(f"""
      me lands: 9 Island
      me hand: {reader}
      me graveyard: 7 Memnite
      opp hand: Llanowar Elves
      cast {reader}
      cast Llanowar Elves
      = me board has Llanowar Elves
    """)
