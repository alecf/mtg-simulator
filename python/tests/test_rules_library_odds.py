"""Cards that move between zones: sentences of few cards, and who, which, and how many.

What is expected here was written from the text and the rules, not from the definitions.
"""

from combat_texts import meaning, new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Where a card itself goes ----


def test_never_in_a_graveyard() -> None:
    """[CR 113.6, 614.1a]"""
    name = new(
        "Test Colossus",
        "If ~ would be put into a graveyard from anywhere, reveal ~ and shuffle it into its "
        "owner's library instead.",
    )
    out = new("Test Rummage Two", "Discard a card.", "Sorcery")
    play(f"""
      me: {name}
      me hand: {out}; {name}
      opp hand: Murder
      cast {out}
      = me graveyard {out}
      = me library 31
      opp cast Murder -> {name}
      = me graveyard {out}
      = me library 32
    """)


def test_a_land_out_of_the_hand() -> None:
    """[CR 113.6m]"""
    name = new(
        "Test Gates",
        "{T}: Add {C}.\n{4}: Put this card from your hand onto the battlefield.",
        "Land",
    )
    play(f"""
      me hand: {name}
      activate {name}
      = me board has {name}
      = me hand none
      = me untapped 17
    """)
    play(f"""
      me: {name}
      = me cant activate {name} #2
    """)


# ---- Whom it is about ----


def test_that_player_had_it() -> None:
    name = new(
        "Test Quarry",
        "Destroy target artifact, enchantment, or nonbasic land an opponent controls. That player "
        "may search their library for a land card with a basic land type, put it onto the "
        "battlefield, then shuffle.",
        "Instant",
    )
    play(f"""
      me hand: {name}
      opp: Memnite; Command Tower; Hill Giant
      opp library: Forest
      = cast {name} targets Memnite; Command Tower
      cast {name} -> Memnite; yes; Forest
      = opp graveyard Memnite
      = opp library 30
    """)
    # Whose it is can't be said if there was no target, or if it may be anybody's.
    refused("That player draws a card.", "Sorcery")


def test_each_finds_one() -> None:
    """[CR 101.4]"""
    name = new(
        "Test Ruin",
        "Each player searches their library for a basic land card, puts it onto the battlefield, "
        "then shuffles.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Snow-Covered Forest
      opp library: Snow-Covered Island
      cast {name} -> Snow-Covered Forest; Snow-Covered Island
      = me library 30
      = opp library 30
    """)


# ---- Sizes that are compared ----


def test_small_enough_to_return() -> None:
    name = new(
        "Test Shaman",
        "At the beginning of your end step, choose target creature card in your graveyard. If that "
        "card's mana value is less than or equal to the number of cards in your hand, return it to "
        "the battlefield. Otherwise, put it into your hand.",
    )
    for hand, to in ((2, "board has"), (1, "hand has")):
        play(f"""
          me: {name}
          me hand: {hand} Wastes
          me graveyard: Runeclaw Bear
          to my end
          = me {to} Runeclaw Bear
        """)


def test_life_one_of_them_lost() -> None:
    """One player has to have lost that much, not all of them together."""
    ron = meaning(
        "At the beginning of each end step, if an opponent lost 3 or more life this turn, you may "
        "draw a card."
    )
    assert 'Compare(Most(of: Opponents, each: LifeLost(Slot("it"))), Ge, N(3))' in ron
    name = new(
        "Test Cutthroat",
        "At the beginning of each end step, if an opponent lost 3 or more life this turn, draw a "
        "card.",
    )
    play(f"""
      me: {name}
      me hand: Lightning Bolt
      cast Lightning Bolt -> opp
      to my end
      = me library 29
    """)
    play(f"""
      me: {name}
      me hand: Shock
      cast Shock -> opp
      to my end
      = me library 30
    """)
    refused(
        "At the beginning of each end step, if an opponent lost 3 or more damage this turn, draw a card."
    )


def test_half_of_them() -> None:
    """[CR 107.1a]"""
    abyss = new(
        "Test Abyss",
        "Target player draws cards equal to half the number of cards in their library and loses "
        "half their life. Round up each time.",
        "Sorcery",
    )
    play(f"""
      me hand: {abyss}
      opp life: 7
      opp library: Shock
      cast {abyss} -> opp
      = opp library 15
      = opp life 3
    """)
    rupture = new(
        "Test Rupture",
        "Any number of target players each mill half their library, rounded down.",
        "Sorcery",
    )
    play(f"""
      me hand: {rupture}
      opp library: Shock
      cast {rupture} -> me; opp
      = me library 15
      = opp library 16
    """)
    # X is the spell's, though the creature isn't there yet. [CR 107.3i]
    hydroid = new(
        "Test Krasis",
        "When you cast this spell, you gain half X life and draw half X cards. Round down each "
        "time.\nThis creature enters with X +1/+1 counters on it.",
        mana_cost="{X}{G}{U}",
        power="0",
        toughness="0",
    )
    play(f"""
      me hand: {hydroid}
      cast {hydroid} -> 5
      = me life 22
      = me library 28
      = {hydroid} 5/5
    """)


# ---- Hands and graveyards ----


def test_one_card_less() -> None:
    name = new(
        "Test Deal",
        "Each player discards all the cards in their hand, then draws that many cards minus one.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}; 3 Shock
      opp hand: Shock
      cast {name}
      = me library 28
      = opp library 30
      = opp graveyard Shock
    """)


def test_buried_below() -> None:
    name = new(
        "Test Endurance",
        "Up to one target player puts all the cards from their graveyard on the bottom of their "
        "library in a random order.",
        "Instant",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock
      opp graveyard: Shock; Memnite
      cast {name} -> opp
      = opp graveyard none
      = opp library 32
      = me graveyard Shock; {name}
    """)


def test_scroll_rack() -> None:
    name = new(
        "Test Rack",
        "{1}, {T}: Exile any number of cards from your hand face down. Put that many cards from the "
        "top of your library into your hand. Then look at the exiled cards and put them on top of "
        "your library in any order.",
        "Artifact",
    )
    play(f"""
      me: {name}
      me hand: Shock; Memnite; Murder
      me library: Hill Giant; Runeclaw Bear
      activate {name} -> Shock; Memnite; Memnite; Shock
      = me hand Hill Giant; Runeclaw Bear; Murder
      = me top Shock
      = me library 32
    """)


def test_paid_or_put_back() -> None:
    name = new(
        "Test Sylvan",
        "At the beginning of your draw step, you may draw two additional cards. If you do, choose "
        "two cards in your hand drawn this turn. For each of those cards, pay 4 life or put the "
        "card on top of your library.",
        "Enchantment",
    )
    play(f"""
      me: {name}
      me hand: Murder
      me library: Shock; Memnite; Hill Giant
      start: opp main
      to my main -> yes; Shock; Memnite; Shock; yes; no
      = me life 16
      = me hand Murder; Shock; Hill Giant
      = me top Memnite
    """)


# ---- Copies, exile, and what waits ----


def test_copied_and_returned() -> None:
    """[CR 707.10]"""
    name = new(
        "Test Reversal",
        "Copy target instant or sorcery spell, then return it to its owner's hand. You may choose "
        "new targets for the copy.",
        "Instant",
    )
    play(f"""
      me hand: {name}
      opp hand: Lightning Bolt
      opp cast Lightning Bolt -> me ...
      cast {name} -> Lightning Bolt; opp
      = opp life 17
      = me life 20
      = opp hand Lightning Bolt
    """)


def test_until_the_token_leaves() -> None:
    """[CR 603.7a]"""
    name = new(
        "Test Ineffable",
        "Exile the top card of your library face down and look at it. Create a 2/2 colorless Spirit "
        "creature token. When that token leaves the battlefield, put the exiled card into your hand.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}; Shock
      me library: Hill Giant
      cast {name}
      = me hand Shock
      = me exile has Hill Giant
      cast Shock -> Spirit
      = me hand Hill Giant
    """)


def test_both_come_back() -> None:
    name = new(
        "Test Hearth",
        "Exile up to one target creature you own, then search your library for a basic land card. "
        "Put both cards onto the battlefield under your control, then shuffle.",
        "Sorcery",
    )
    play(f"""
      me: Hill Giant (+1/+1 1)
      me hand: {name}
      me library: Snow-Covered Forest
      cast {name} -> Hill Giant; Snow-Covered Forest
      = Hill Giant 3/3
      = me library 30
    """)
    play(f"""
      me hand: {name}
      me library: Snow-Covered Forest
      cast {name} -> Snow-Covered Forest
      = me library 30
    """)


# ---- What an event was about ----


def test_out_of_the_graveyard_together() -> None:
    """[CR 603.2c]"""
    shredder = new(
        "Test Shredder",
        "Whenever one or more creature cards are put into your graveyard from your library, put "
        "them onto the battlefield tapped.",
        "Enchantment",
    )
    reaver = new(
        "Test Reaver",
        "Whenever one or more creature cards are put into your graveyard from your library, put one "
        "of them onto the battlefield.",
        "Enchantment",
    )
    mill = new("Test Mill Three", "Target player mills three cards.", "Sorcery")
    play(f"""
      me: {shredder}
      me hand: {mill}
      me library: Hill Giant; Shock; Memnite
      cast {mill} -> me
      = me board Hill Giant; Memnite; {shredder}
      = Hill Giant tapped
    """)
    play(f"""
      me: {reaver}
      me hand: {mill}
      me library: Hill Giant; Shock; Memnite
      cast {mill} -> me; Memnite
      = me board Memnite; {reaver}
    """)
    play(f"""
      me: {shredder}
      me hand: {mill}
      opp library: Hill Giant
      cast {mill} -> opp
      = opp graveyard has Hill Giant
    """)


def test_taken_from_a_graveyard() -> None:
    name = new(
        "Test Tergrid",
        "Whenever an opponent sacrifices a nontoken permanent or discards a permanent card, you may "
        "put that card from a graveyard onto the battlefield under your control.",
    )
    out = new("Test Mugging", "Target player discards a card.", "Sorcery")
    play(f"""
      me: {name}
      me hand: {out}
      opp hand: Hill Giant
      cast {out} -> opp; yes
      = me board Hill Giant; {name}
    """)
    play(f"""
      me: {name}
      me hand: {out}
      opp hand: Shock
      cast {out} -> opp
      = opp graveyard Shock
    """)


def test_sacrificed_and_measured() -> None:
    """As it was on the battlefield. [CR 608.2h]"""
    name = new(
        "Test Disciple",
        "When this creature enters, sacrifice another creature. You gain X life and draw X cards, "
        "where X is that creature's power.",
    )
    play(f"""
      me: Hill Giant (+1/+1 1)
      me hand: {name}
      cast {name}
      = me life 24
      = me library 26
      = me graveyard Hill Giant
    """)
    play(f"""
      me hand: {name}
      cast {name}
      = me life 20
      = me board {name}
    """)


# ---- Whole cards ----


def test_second_sun() -> None:
    name = "Approach of the Second Sun"
    text = (
        "If this spell was cast from your hand and you've cast another spell named ~ this game, "
        "you win the game. Otherwise, put ~ into its owner's library seventh from the top and you "
        "gain 7 life."
    )
    new(name, text, "Sorcery")
    play(f"""
      me hand: {name}
      cast {name}
      = me life 27
      = me library 31
      = me graveyard none
    """)


def test_there_or_in_hand() -> None:
    name = new(
        "Test Genesis",
        "Look at the top four cards of your library. You may put a land card from among them onto "
        "the battlefield tapped. If you don't, put a card from among them into your hand. Put the "
        "rest on the bottom of your library in a random order.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Command Tower; Shock; Memnite; Murder
      cast {name} -> Command Tower
      = me board Command Tower
      = Command Tower tapped
      = me hand none
      = me library 33
    """)
    play(f"""
      me hand: {name}
      me library: Command Tower; Shock; Memnite; Murder
      cast {name} -> none; Shock
      = me board none
      = me hand Shock
      = me library 33
    """)


def test_a_zombie_as_it_enters() -> None:
    """[CR 611.2e]"""
    name = new(
        "Test Rise",
        "Put target creature card from a graveyard onto the battlefield under your control. That "
        "creature is a black Zombie in addition to its other colors and types.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      opp graveyard: Hill Giant
      cast {name} -> Hill Giant
      = Hill Giant is Zombie
      = Hill Giant is Giant
      = Hill Giant is black
      = Hill Giant is red
      = me board Hill Giant
    """)
