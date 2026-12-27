"""More cards between zones that say what hardly any other card says.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import new

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Your library ----


def test_as_big_as_what_was_exiled() -> None:
    """[CR 611.2a]: it stays like that."""
    name = new(
        "Test Gorger",
        "Trample\nWhen this creature enters, you may search your library for any number of land cards, exile them, then "
        "shuffle. If you do, this creature has base power and base toughness each equal to the number of cards exiled this way.",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      me library: Forest; Shock; Swamp; Forest
      cast {name} -> yes; Forest; Forest; Swamp
      = {name} 3/3
      = me library 31
      to my upkeep
      = {name} 3/3
    """)
    play(f"""
      me hand: {name}
      cast {name} -> no
      = {name} 2/2
      = me library 30
    """)


def test_an_opponent_takes_one_and_may_cast_it() -> None:
    name = new(
        "Test Allure",
        "Reveal the top six cards of your library. An opponent exiles a nonland card from among them, then you put the "
        "rest into your hand. That opponent may cast the exiled card without paying its mana cost.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      me library: Shock; Memnite; Forest; Hill Giant; Island; Swamp
      cast {name} -> Hill Giant; Hill Giant
      = opp board has Hill Giant
      = me hand Shock; Memnite; Forest; Island; Swamp
    """)
    play(f"""
      me hand: {name}
      me library: Shock; Memnite; Forest; Hill Giant; Island; Swamp
      cast {name} -> Hill Giant; none
      = opp board lacks Hill Giant
      = me exile Hill Giant
    """)


def test_what_was_not_cast_goes_to_the_hand() -> None:
    name = new(
        "Test Vortex",
        "Exile the top X cards of your library. You may cast an instant or sorcery spell with mana value X or less from "
        "among them without paying its mana cost. Then put the exiled instant and sorcery cards that weren't cast this "
        "way into your hand and the rest on the bottom of your library in a random order.",
        "Sorcery",
        mana_cost="{X}{R}",
    )
    play(f"""
      me hand: {name}
      me library: Shock; Lightning Bolt; Memnite
      cast {name} -> 3; Shock; opp
      = opp life 18
      = me hand Lightning Bolt
      = me library 31
      = me exile none
    """)


@pytest.mark.parametrize("power", [1, 2])
def test_as_many_as_it_is_strong(power: int) -> None:
    name = new(
        "Test Flamesage",
        "Whenever this creature attacks, look at the top X cards of your library, where X is this creature's power. You "
        "may exile an instant or sorcery card with mana value X or less from among them. Put the rest on the bottom of "
        "your library in a random order. You may cast the exiled card without paying its mana cost.",
    )
    counter = " (+1/+1 1)" if power == 2 else ""
    answers = "Shock; Shock; opp" if power == 2 else ""
    play(f"""
      me: {name}{counter}
      me library: Forest; Shock
      attack {name}{" -> " + answers if answers else ""}
      = me library {31 if power == 2 else 32}
      = me graveyard {"Shock" if power == 2 else "none"}
    """)


def test_some_of_ten_are_forgotten() -> None:
    name = new(
        "Test Knowledge",
        "When this enchantment enters, look at the top three cards of your library, then exile any number of them and "
        "put the rest back on top of your library in any order.",
        "Enchantment",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      me library: Shock; Memnite; Forest
      cast {name} -> Memnite
      = me exile Memnite
      = me library 32
    """)


def test_cards_for_power_and_life_for_toughness() -> None:
    name = new(
        "Test Revelation",
        "Reveal the top card of your library. If it's a creature card, you draw cards equal to its power and you gain "
        "life equal to its toughness.",
        "Sorcery",
        mana_cost="{G}",
    )
    play(f"""
      me hand: {name}
      me library: Balduvian Barbarians; Shock; Forest
      cast {name}
      = me hand Balduvian Barbarians; Shock; Forest
      = me life 22
    """)
    play(f"""
      me hand: {name}
      me library: Shock
      cast {name}
      = me hand none
      = me life 20
    """)


def test_it_comes_and_fights() -> None:
    name = new(
        "Test Hans",
        "Whenever this creature attacks, reveal the top card of your library. If it's a creature card, put it onto the "
        "battlefield tapped and attacking defending player or a planeswalker they control. Otherwise, put that card into "
        "your hand. When you put a creature card onto the battlefield this way, it fights this creature.",
    )
    play(f"""
      me: {name}
      me library: Hill Giant
      attack {name}
      = me graveyard {name}
      = me board has Hill Giant
      = opp life 17
    """)
    play(f"""
      me: {name}
      me library: Shock
      attack {name}
      = me hand Shock
      = opp life 18
    """)


# ---- Hands ----


def test_a_card_from_the_hand_or_the_graveyard() -> None:
    name = new(
        "Test Remorse",
        "Target opponent reveals their hand. You choose a nonland card from it or a card from their graveyard. Exile that "
        "card. You lose 1 life.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      opp hand: Shock; Forest
      opp graveyard: Island
      cast {name} -> Island
      = opp exile Island
      = opp hand Shock; Forest
      = me life 19
    """)
    # The land in the hand can't be chosen.
    play(f"""
      me hand: {name}
      opp hand: Forest
      cast {name}
      = opp exile none
      = opp hand Forest
    """)


def test_a_bomb_for_those_who_keep_their_cards() -> None:
    name = new(
        "Test Bomb",
        "Each player may discard up to three cards. ~ deals damage to each player equal to 3 minus the number of cards "
        "they discarded this way.".replace("~", "Test Bomb"),
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}; Shock; Forest; Memnite
      opp hand: Island
      cast {name} -> Shock; Forest; Memnite; none
      = me life 20
      = opp life 17
      = me hand none
      = opp hand Island
    """)


def test_a_card_with_the_name_is_revealed() -> None:
    name = new(
        "Test Inscrutable",
        "When this creature enters, choose a card name. Target opponent reveals their hand. If a card with the chosen name "
        "is revealed this way, draw a card.",
        mana_cost="{U}",
    )
    for theirs, mine in (("Shock", "Wastes"), ("Memnite", "none")):
        play(f"""
          me hand: {name}
          opp hand: {theirs}
          cast {name} -> opp; Shock
          = me hand {mine}
        """)


def test_the_milled_card_was_named() -> None:
    name = new(
        "Test Predict",
        "Choose a card name, then target player mills a card. If a card with the chosen name was milled this way, you draw "
        "two cards. Otherwise, you draw a card.",
        "Instant",
        mana_cost="{U}",
    )
    for top, mine in (("Shock", "2 Wastes"), ("Memnite", "Wastes")):
        play(f"""
          me hand: {name}
          opp library: {top}
          cast {name} -> opp; Shock
          = me hand {mine}
          = opp graveyard {top}
        """)


def test_life_for_cards_not_drawn() -> None:
    name = new(
        "Test Truce",
        "Each player may draw up to two cards. For each card less than two a player draws this way, that player gains 2 "
        "life.",
        "Sorcery",
        mana_cost="{W}",
    )
    play(f"""
      me hand: {name}
      cast {name} -> 2; 1
      = me life 20
      = opp life 22
      = me hand 2 Wastes
      = opp hand Wastes
    """)


def test_one_back_for_each_that_is_shown() -> None:
    name = new(
        "Test Gift",
        "Reveal any number of green cards in your hand. Return an enchantment card from your graveyard to your hand for "
        "each card revealed this way.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}; Llanowar Elves; Shock
      me graveyard: Oblivion Ring; Pacifism
      cast {name} -> Llanowar Elves; Pacifism
      = me hand Llanowar Elves; Shock; Pacifism
      = opp saw Llanowar Elves
      = opp unseen Shock
    """)


def test_drawn_and_discarded() -> None:
    name = new(
        "Test Stand",
        "Draw a card for each Island you control, then discard that many cards.",
        "Sorcery",
        mana_cost="{R}",
    )
    play(f"""
      me lands: 2 Island; Mountain
      me hand: {name}; Shock
      cast {name} -> Shock; Wastes
      = me hand Wastes
    """)


# ---- Graveyards ----


def test_the_same_spell_again() -> None:
    name = new(
        "Test Harness",
        "Whenever you cast an instant or sorcery spell from your hand, you may cast target card with the same name as that "
        "spell from your graveyard.",
        "Enchantment",
    )
    play(f"""
      me: {name}
      me hand: Shock
      me graveyard: Shock; Lightning Bolt
      cast Shock -> opp; Shock; Shock; opp
      = opp life 16
      = me untapped 18
    """)


def test_the_evidence_is_not_the_card_itself() -> None:
    """[CR 118.3]"""
    name = new(
        "Test Lamplight",
        "When this creature dies, you may exile it and collect evidence 4. If you do, return this card to the battlefield "
        "tapped.",
        mana_cost="{3}{R}",
    )
    play(f"""
      me: {name}
      me hand: Shock
      me graveyard: Hill Giant
      cast Shock -> {name}; yes; Hill Giant
      = me board has {name}
      = {name} tapped
      = me exile Hill Giant
    """)
    play(f"""
      me: {name}
      me hand: Shock
      cast Shock -> {name}
      = me graveyard Shock; {name}
    """)


@pytest.mark.parametrize("spells", [1, 2])
def test_it_enters_stronger(spells: int) -> None:
    name = new(
        "Test Summons",
        "Put target creature card from a graveyard onto the battlefield under your control.\nSpell mastery — If there are "
        "two or more instant and/or sorcery cards in your graveyard, that creature enters with two additional +1/+1 "
        "counters on it.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      me graveyard: {"; ".join(["Shock"] * spells)}
      opp graveyard: Hill Giant
      cast {name} -> Hill Giant
      = me board has Hill Giant
      = Hill Giant +1/+1 {2 if spells == 2 else 0}
    """)


def test_mana_and_life_for_what_is_buried() -> None:
    name = new(
        "Test Spoils",
        "For each artifact or creature card in target opponent's graveyard, add {C} and you gain 1 life.",
        "Instant",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      opp graveyard: Hill Giant; Shock; Memnite
      cast {name}
      = me life 22
    """)


def test_back_on_top_in_any_order() -> None:
    name = new(
        "Test Misinformation",
        "Put up to three target cards from an opponent's graveyard on top of their library in any order.",
        "Instant",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      opp graveyard: Hill Giant; Shock; Memnite
      cast {name} -> Shock; Memnite; none; Shock; Memnite
      = opp graveyard Hill Giant
      = opp library 32
      = opp top Memnite
    """)


def test_only_what_was_there_this_turn() -> None:
    name = new(
        "Test Salvation",
        "Choose up to three target permanent cards in graveyards that were put there from the battlefield this turn. Return "
        "them to the battlefield tapped under their owners' control. You draw a card for each opponent who controls one or "
        "more of those permanents.",
        "Instant",
        mana_cost="{W}",
    )
    play(f"""
      me hand: {name}; Shock
      opp: Memnite
      opp graveyard: Hill Giant
      cast Shock -> Memnite
      = cast {name} targets Memnite
      cast {name} -> Memnite
      = opp board has Memnite
      = Memnite tapped
      = me hand Wastes
    """)


def test_cast_from_the_graveyard_as_another_dies() -> None:
    name = new(
        "Test Syrix",
        "Whenever another creature you control dies, you may cast this card from your graveyard.",
        mana_cost="{R}",
    )
    play(f"""
      me: Memnite
      me hand: Shock
      me graveyard: {name}
      cast Shock -> Memnite; {name}
      = me board has {name}
      = me untapped 18
    """)
    # On the battlefield it does nothing.
    play(f"""
      me: Memnite; {name}
      me hand: Shock
      cast Shock -> Memnite
      = me untapped 19
    """)


# ---- Turns, and the end of the game ----


def test_a_land_rather_than_a_card() -> None:
    """[CR 614.10]"""
    name = new(
        "Test Sanctuary",
        "At the beginning of your upkeep, you may search your library for a basic land card, reveal that card, put it into "
        "your hand, then shuffle. If you do, you skip your draw step this turn.",
        "Enchantment",
    )
    play(f"""
      me: {name}
      me library: Forest
      start: opp end
      to my main -> yes; Forest
      = me hand Forest
      = me library 30
    """)
    play(f"""
      me: {name}
      me library: Forest
      start: opp end
      to my main -> no
      = me hand Forest
      = me library 30
    """)


def test_a_draw_that_shows_a_creature() -> None:
    """[CR 614.5]: the draw that is left isn't replaced again."""
    name = new(
        "Test Renewal",
        "If you would draw a card, reveal the top card of your library instead. If it's a creature card, put it into your "
        "graveyard. Otherwise, draw a card.",
        "Enchantment",
    )
    draw = new("Test Two", "Draw two cards.", "Sorcery", mana_cost="{U}")
    play(f"""
      me: {name}
      me hand: {draw}
      me library: Memnite; Shock; Hill Giant
      cast {draw}
      = me hand Shock
      = me graveyard Memnite; {draw}
      = me top Hill Giant
    """)


def test_the_best_of_three() -> None:
    name = new(
        "Test Tomorrow",
        "If you would draw a card, look at the top three cards of your library instead. Put one of those cards into your "
        "hand and the rest on the bottom of your library in any order.",
    )
    draw = new("Test One", "Draw a card.", "Sorcery", mana_cost="{U}")
    play(f"""
      me: {name}
      me hand: {draw}
      me library: Memnite; Shock; Hill Giant
      cast {draw} -> Shock
      = me hand Shock
      = me top Wastes
      = me library 32
    """)


# ---- Abilities of cards ----


def test_cards_that_have_a_word() -> None:
    name = new(
        "Test Zenith",
        "Return target card with a cycling ability from your graveyard to your hand.",
        "Sorcery",
        mana_cost="{R}",
    )
    cycler = new("Test Cycler", "Cycling {2}")
    typed = new("Test Typecycler", "Swampcycling {2}")
    play(f"""
      me hand: {name}
      me graveyard: {cycler}; Shock; {typed}
      = cast {name} targets {cycler}; {typed}
    """)
