"""Cards between zones that say what hardly any other card says.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Discarding ----


def test_who_did_not_discard_a_dear_card() -> None:
    name = new(
        "Test Marauder",
        "When this creature enters, any number of target opponents each discard a card. For each of those "
        "opponents who didn't discard a card with mana value 4 or greater, draw a card.",
        mana_cost="{B}",
    )
    # [CR 608.2c]: with an empty hand no such card was discarded either.
    for theirs, target, mine in (
        ("Hill Giant", "opp", "none"),
        ("Shock", "opp", "Wastes"),
        ("none", "opp", "Wastes"),
        ("Shock", "none", "none"),
    ):
        play(f"""
          me hand: {name}
          opp hand: {theirs}
          cast {name} -> {target}
          = me hand {mine}
        """)


def test_a_discarded_land_comes_back() -> None:
    name = new(
        "Test Reveler",
        "When this creature enters, draw a card, then discard a card. If you discard a land card this way, put it "
        "from your graveyard onto the battlefield tapped.\nLandfall — Whenever a land you control enters, you may "
        "pay {1}{G}{U}. If you do, return this card from your graveyard to your hand.",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}; Evolving Wilds; Shock
      cast {name} -> Evolving Wilds
      = me board has Evolving Wilds
      = me graveyard none
    """)
    play(f"""
      me hand: {name}; Evolving Wilds; Shock
      cast {name} -> Shock
      = me board lacks Evolving Wilds
      = me graveyard Shock
    """)


def test_the_card_that_yours_is_like() -> None:
    name = new(
        "Test Dread",
        "At the beginning of your upkeep, each player discards a card. Each opponent who discarded a card that "
        "shares a card type with the card you discarded loses 3 life.",
        "Enchantment",
    )
    for theirs, life in (("Lightning Bolt", 17), ("Memnite", 20)):
        play(f"""
          me: {name}
          me hand: Shock
          start: opp main2
          opp hand: {theirs}
          to my main
          = opp life {life}
          = me graveyard Shock
        """)


def test_one_of_each_value() -> None:
    name = new(
        "Test Queen",
        "{4}, {T}: Discard all the cards in your hand, then draw that many cards. You may choose an artifact or "
        "creature card with mana value 1 you discarded this way, then do the same for artifact or creature cards "
        "with mana values 2 and 3. Return those cards to the battlefield. Activate only as a sorcery.",
    )
    play(f"""
      me: {name}
      me hand: Llanowar Elves; Grizzly Bears; Shock
      activate {name} -> Llanowar Elves; Grizzly Bears
      = me board has Llanowar Elves; Grizzly Bears
      = me graveyard Shock
      = me library 27
    """)


# ---- Graveyards ----


def test_not_put_there_this_combat() -> None:
    name = new(
        "Test Lich",
        "Trample\nWhenever this creature deals combat damage to a player or planeswalker, return to your hand "
        "target creature or planeswalker card in your graveyard that wasn't put there this combat.",
    )
    play(f"""
      me: {name}
      me graveyard: Memnite
      attack {name} -> Memnite
      = me hand Memnite
    """)


def test_a_threshold_that_brings_them_back() -> None:
    name = new(
        "Test Meditation",
        "Destroy all enchantments.\nThreshold — If there are seven or more cards in your graveyard, instead "
        "destroy all enchantments, then return all cards in your graveyard destroyed this way to the battlefield.",
        "Sorcery",
    )
    for lands, board in (("7 Forest", "has"), ("6 Forest", "lacks")):
        play(f"""
          me: Glorious Anthem
          opp: Glorious Anthem
          me hand: {name}
          me graveyard: {lands}
          cast {name}
          = me board {board} Glorious Anthem
          = opp board lacks Glorious Anthem
        """)


def test_theirs_and_then_one_of_yours() -> None:
    name = new(
        "Test Jailbreak",
        "Return target permanent card in an opponent's graveyard to the battlefield under their control. When that "
        "permanent enters, return up to one target permanent card with equal or lesser mana value from your "
        "graveyard to the battlefield.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      opp graveyard: Grizzly Bears
      me graveyard: Llanowar Elves; Hill Giant
      cast {name} -> Grizzly Bears; Llanowar Elves
      = opp board has Grizzly Bears
      = me board has Llanowar Elves
      = me graveyard Hill Giant; {name}
    """)


def test_an_opponent_chooses_what_stays() -> None:
    name = new(
        "Test Evil",
        "Choose up to four target cards in your graveyard. If you control an artifact, return those "
        "cards to your hand. Otherwise, an opponent chooses two of them. Leave the chosen cards in your graveyard "
        "and put the rest into your hand.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock; Memnite; Forest
      cast {name} -> Shock; Memnite; Forest; Shock; Forest
      = me hand Memnite
      = me graveyard Shock; Forest; {name}
    """)


def test_activated_in_a_graveyard() -> None:
    """The card is exiled for it, and was in the graveyard as that was done. [CR 602.2a]"""
    name = new(
        "Test Drudge",
        "At the beginning of each end step, draw a card if you've cast a spell from a graveyard or activated an "
        "ability of a card in a graveyard this turn.",
    )
    other = new("Test Cat", "Embalm {W}", "Creature — Zombie")
    play(f"""
      me: {name}
      me graveyard: {other}
      activate {other}
      to end
      = me hand Wastes
    """)
    play(f"""
      me: {name}
      me graveyard: {other}
      to end
      = me hand none
    """)


# ---- Libraries ----


def test_the_named_card_is_put_on_top() -> None:
    name = new(
        "Test Tunnel",
        "Choose a card name. Target player reveals cards from the top of their library until a card with that name "
        "is revealed. If it is, that player puts the rest of the revealed cards into their graveyard and puts the "
        "card with the chosen name on top of their library. Otherwise, the player shuffles.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      opp library: Shock; Forest; Memnite
      cast {name} -> opp; Memnite
      = opp graveyard Shock; Forest
      = opp top Memnite
      = opp library 31
    """)
    play(f"""
      me hand: {name}
      opp library: Shock
      cast {name} -> opp; Memnite
      = opp graveyard none
      = opp library 31
    """)


def test_up_to_three_of_any_kind() -> None:
    """[CR 701.23d]"""
    name = new(
        "Test Sacrament",
        "Search target player's library for up to three cards, exile them, then that player shuffles.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      opp library: Shock; Forest; Memnite
      cast {name} -> opp; Shock
      = opp exile Shock
      = opp library 32
    """)


def test_kicked_it_is_still_you_who_searches() -> None:
    name = new(
        "Test Kicked Sacrament",
        "Kicker {7}\nSearch target player's library for up to three cards, exile them, then that player shuffles. If "
        "this spell was kicked, instead search that player's library for up to fifteen cards, exile them, then that "
        "player shuffles.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      opp library: Shock; Forest; Memnite; Hill Giant
      cast {name} -> kicked 2; opp; Shock; Forest; Memnite; Hill Giant
      = opp exile Shock; Forest; Memnite; Hill Giant
    """)


def test_the_top_cards_of_everybody() -> None:
    name = new(
        "Test Power",
        "Look at the top card of each player's library, then exile those cards face down. You may play them without "
        "paying their mana costs for as long as they remain exiled.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Evolving Wilds
      opp library: Hill Giant
      cast {name}
      cast Hill Giant
      = me board has Hill Giant
      play Evolving Wilds
      = me board has Evolving Wilds
    """)


def test_an_opponent_picks_two_of_four() -> None:
    name = new(
        "Test Appreciation",
        "Search your library and graveyard for up to four creature cards with different names that each have mana "
        "value X or less and reveal them. An opponent chooses two of those cards. Shuffle the chosen cards into your "
        "library and put the rest onto the battlefield.",
        "Sorcery",
        mana_cost="{X}{2}{G}",
    )
    play(f"""
      me lands: 9 Forest
      me hand: {name}
      me library: Memnite; Grizzly Bears
      me graveyard: Llanowar Elves; Hill Giant
      cast {name} -> 2; Memnite; Grizzly Bears; Llanowar Elves; opp; Llanowar Elves; Memnite
      = me board has Grizzly Bears
      = me board lacks Memnite; Llanowar Elves
      = me graveyard Hill Giant; {name}
      = me library 32
    """)


def test_as_many_lands_as_the_most() -> None:
    name = new(
        "Test Sponsor",
        "When this creature enters, each player who controls fewer lands than the player who controls the most lands "
        "searches their library for a number of basic land cards less than or equal to the difference, puts those cards "
        "onto the battlefield tapped, then shuffles.",
        mana_cost="{0}",
    )
    play(f"""
      me lands: 1 Plains
      opp lands: 3 Swamp
      me hand: {name}
      me library: Forest; Island; Mountain
      cast {name} -> Forest; Island
      = me board has Forest; Island
      = me library 31
    """)


def test_second_from_the_top_or_last() -> None:
    name = new(
        "Test Owl",
        "When this creature enters, target nonland permanent's owner puts it into their library second from the top or on "
        "the bottom.\nWhenever one or more cards are put into a library from anywhere, create a 1/1 white Spirit creature "
        "token.",
        mana_cost="{0}",
    )
    for said, top in (("yes", "Forest; Memnite"), ("no", "Forest; Shock")):
        play(f"""
          me hand: {name}
          opp: Memnite
          opp library: Forest; Shock
          cast {name} -> Memnite; {said}
          = opp top {top}
          = me board has Spirit
        """)


def test_cards_within_a_library_were_not_put_there() -> None:
    name = new(
        "Test Seeker",
        "Whenever one or more cards are put into a library from anywhere, put a +1/+1 counter on this creature.",
    )
    scry = new("Test Look", "Scry 2.", "Sorcery")
    play(f"""
      me: {name}
      me hand: {scry}
      me library: Forest; Shock
      cast {scry} -> Forest; Shock
      = {name} +1/+1 0
    """)


def test_more_types_more_cards() -> None:
    name = new(
        "Test Wizard",
        "At the beginning of your end step, if you've cast a noncreature spell this turn, reveal the top five cards of "
        "your library. For each card type among noncreature spells you've cast this turn, you may put a card of that type "
        "from among the revealed cards into your hand. Put the rest on the bottom of your library in a random order.",
    )
    play(f"""
      me: {name}
      me hand: Shock
      me library: Lightning Bolt; Giant Growth; Divination
      cast Shock -> opp
      to end -> Lightning Bolt
      = me hand Lightning Bolt
      = me library 32
    """)


# ---- Other costs, and other things ----


@pytest.mark.parametrize("cheap", [True, False])
def test_what_the_other_cost_gives_an_opponent(cheap: bool) -> None:
    name = new(
        "Test Mastery",
        "You may pay {1}{B} rather than pay this spell's mana cost.\nIf the {1}{B} cost was paid, an opponent draws a "
        "card.\nExile target creature or planeswalker.",
        "Instant",
        mana_cost="{3}{B}",
    )
    play(f"""
      me hand: {name}
      me lands: {"2" if cheap else "4"} Swamp
      opp: Memnite
      cast {name} -> Memnite
      = opp exile Memnite
      = opp hand {"Wastes" if cheap else "none"}
    """)


def test_all_of_the_above() -> None:
    name = new(
        "Test Choice",
        "If X is 1, scry 1, then draw a card.\nIf X is 2, you may choose a player. They return a creature they control to "
        "its owner's hand.\nIf X is 3, create a 4/4 blue and red Elemental creature token.\nIf X is 4 or more, do all of the "
        "above.",
        "Sorcery",
        mana_cost="{X}{U}",
    )
    play(f"""
      me lands: 9 Island
      me hand: {name}
      cast {name} -> 3
      = me board has Elemental
      = me hand none
    """)
    play(f"""
      me lands: 9 Island
      me hand: {name}
      opp: Memnite
      cast {name} -> 4; opp
      = me board has Elemental
      = me hand Wastes
      = opp hand Memnite
    """)


def test_no_land_cards_in_hand() -> None:
    name = new(
        "Test Grant",
        "If you have no land cards in hand, you may reveal your hand rather than pay this spell's mana cost.\nSearch your "
        "library for a Forest card, reveal that card, put it into your hand, then shuffle.",
        "Sorcery",
        mana_cost="{1}{G}",
    )
    play(f"""
      me lands: none
      me hand: {name}; Shock
      me library: Forest
      = me can cast {name}
      cast {name} -> Forest
      = me hand Shock; Forest
    """)
    play(f"""
      me lands: none
      me hand: {name}; Plains
      = me cant cast {name}
    """)


def test_a_creature_card_that_never_was_there() -> None:
    """[CR 700.4]"""
    name = new(
        "Test Foremost",
        "If a nontoken creature an opponent owns would die or a creature card not on the battlefield would be put into an "
        "opponent's graveyard, exile that card instead.",
    )
    play(f"""
      me: {name}
      me hand: Shock; Mind Rot
      opp: Memnite
      opp hand: Grizzly Bears; Forest
      cast Shock -> Memnite
      = opp exile Memnite
      cast Mind Rot -> opp
      = opp exile Memnite; Grizzly Bears
      = opp graveyard Forest
    """)


def test_what_stays_refused() -> None:
    # Which of several opponents, and what is said about them all.
    refused(
        "Verdant deeds: Put a land onto the battlefield tapped under an opponent's control.",
        "Sorcery",
    )
    # Red artifacts, or any?
    refused("Whenever you cast a red artifact or creature spell, draw a card.", "Enchantment")
