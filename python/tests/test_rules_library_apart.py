"""Cards between zones that say what only one or two cards say: another round.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import new

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Hands ----


def test_one_of_so_many_cards() -> None:
    name = new(
        "Test Toll",
        "Target player reveals a number of cards from their hand equal to the number of Swamps you control. You choose one "
        "of them. That player discards that card.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me lands: 2 Swamp
      me hand: {name}
      opp hand: Shock; Memnite; Hill Giant
      cast {name} -> opp; Shock; Memnite; Memnite
      = opp graveyard Memnite
      = me unseen Hill Giant
      = me saw Shock
      = opp hand Shock; Hill Giant
    """)
    play(f"""
      me lands: 2 Swamp
      me hand: {name}
      cast {name} -> opp
      = opp graveyard none
    """)


def test_as_many_as_there_are_in_the_hand() -> None:
    name = new(
        "Test Creativity",
        "Target player draws cards equal to the number of cards in their hand, then discards that many cards.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp hand: Shock; Memnite
      cast {name} -> opp; Shock; Memnite
      = opp hand 2 Wastes
      = opp graveyard Shock; Memnite
    """)


def test_the_fullest_hand() -> None:
    name = new(
        "Test Desire",
        "Test Desire's power and toughness are each equal to the number of cards in the hand of the opponent with the most "
        "cards in hand.",
    )
    play(f"""
      me: {name}
      opp hand: Shock; Memnite; Forest
      = {name} 3/3
    """)


def test_cards_for_two_players() -> None:
    name = new(
        "Test Mastery",
        "Draw a card for each creature target player controls, then draw a card for each creature another target player "
        "controls.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me: Memnite
      opp: Memnite; Hill Giant
      me hand: {name}
      cast {name} -> me
      = me hand 3 Wastes
    """)


@pytest.mark.parametrize("paid", [True, False])
def test_unless_more_was_paid(paid: bool) -> None:
    name = new(
        f"Test Katara {paid}",
        "As an additional cost to cast this spell, you may waterbend {2}.\nWhen this creature enters, draw a card, then discard "
        "a card unless its additional cost was paid.".replace("its", "her"),
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      cast {name}{" -> kicked" if paid else ""}
      = me hand {"Wastes" if paid else "none"}
      = me untapped {17 if paid else 19}
    """)


@pytest.mark.parametrize("colors", [0, 2])
def test_drawing_for_a_price(colors: int) -> None:
    name = new(
        f"Test Archaic {colors}",
        "When this creature enters, you may draw X cards, where X is the number of colors of mana spent to cast this spell. "
        "If you draw one or more cards this way, discard two cards.",
        mana_cost="{G}{W}" if colors else "{0}",
    )
    play(f"""
      me hand: {name}; Shock; Memnite
      cast {name} -> yes{"; Shock; Memnite" if colors else ""}
      = me hand {"2 Wastes" if colors else "Shock; Memnite"}
    """)


# ---- Libraries ----


def test_damage_for_what_was_revealed() -> None:
    name = new(
        "Test Blast",
        "Reveal cards from the top of your library until you reveal a nonland card. Put the revealed cards on the bottom of "
        "your library in a random order. When you reveal a nonland card this way, Test Blast deals damage equal to that "
        "card's mana value to any target.",
        "Instant",
        mana_cost="{R}",
    )
    play(f"""
      me hand: {name}
      me library: Forest; Hill Giant
      cast {name} -> opp
      = opp life 16
      = me top Wastes
      = me library 32
    """)


@pytest.mark.parametrize(("card", "answer", "there"), [
    ("Memnite", "yes", True), ("Memnite", "no", False), ("Hill Giant", "", False),
])  # fmt: skip
def test_out_or_to_the_hand(card: str, answer: str, there: bool) -> None:
    name = new(
        "Test Break Out",
        "Look at the top six cards of your library. You may reveal a creature card from among them. If that card has mana "
        "value 2 or less, you may put it onto the battlefield and it gains haste until end of turn. If you didn't put the "
        "revealed card onto the battlefield this way, put it into your hand. Put the rest on the bottom of your library in "
        "a random order.",
        "Sorcery",
        mana_cost="{R}",
    )
    play(f"""
      me hand: {name}
      me library: Forest; {card}; Shock
      cast {name} -> {card}{"; " + answer if answer else ""}
      = me board {"has" if there else "lacks"} {card}
      = me hand {"none" if there else card}
      = me library 32
      {f"= {card} has haste" if there else ""}
    """)


@pytest.mark.parametrize("give", [True, False])
def test_the_opponent_decides(give: bool) -> None:
    name = new(
        "Test Covenant",
        "Reveal the top three cards of your library. Target opponent may choose to put those cards into your hand. If they "
        "don't, put those cards into your graveyard and draw five cards.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      me library: Forest; Hill Giant; Shock
      cast {name} -> {"yes" if give else "no"}
      = me hand {"Forest; Hill Giant; Shock" if give else "5 Wastes"}
    """)


def test_lost_after_a_forest() -> None:
    name = new(
        "Test Woods",
        "Whenever a creature attacks you or a planeswalker you control, reveal the top card of your library. If it's a "
        "Forest card, remove that creature from combat. Then put the revealed card on the bottom of your library.",
        "Enchantment",
    )
    for top, life in (("Forest", 20), ("Shock", 19)):
        play(f"""
          me: Memnite
          opp: {name}
          opp library: {top}
          attack Memnite
          = opp life {life}
          = opp top Wastes
        """)


def test_another_one_of_that_type() -> None:
    name = new(
        "Test Shapeshifter",
        "{2}, Sacrifice this creature: Choose a creature type. Reveal cards from the top of your library until you reveal a "
        "creature card of that type. Put that card onto the battlefield and shuffle the rest into your library.",
    )
    play(f"""
      me: {name}
      me library: Forest; Memnite; Hill Giant
      activate {name} -> Giant
      = me board has Hill Giant
      = me library 32
    """)


def test_kin_or_the_graveyard() -> None:
    name = new(
        "Test Shaman",
        "{T}: Choose a creature type. Reveal the top card of your library. If that card is a creature card of the chosen "
        "type, put it into your hand. Otherwise, put it into your graveyard.",
    )
    for kind, zone in (("Giant", "hand"), ("Elf", "graveyard")):
        play(f"""
          me: {name}
          me library: Hill Giant
          activate {name} -> {kind}
          = me {zone} Hill Giant
        """)


def test_born_again() -> None:
    name = new(
        "Test Reincarnation",
        "Exile target creature an opponent controls. That player reveals cards from the top of their library until a "
        "creature card is revealed. The player puts that card onto the battlefield, then shuffles the rest into their "
        "library.",
        "Instant",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp: Hill Giant
      opp library: Forest; Memnite; Shock
      cast {name}
      = opp exile Hill Giant
      = opp board has Memnite
      = opp library 32
    """)


def test_a_feud() -> None:
    name = new(
        "Test Feud",
        "Target opponent reveals the top three cards of their library, may put a creature card from among them onto the "
        "battlefield, then puts the rest into their graveyard. You do the same with the top three cards of your library. If "
        "two creatures are put onto the battlefield this way, those creatures fight each other.",
        "Sorcery",
        mana_cost="{R}",
    )
    play(f"""
      me hand: {name}
      opp library: Memnite; Forest; Shock
      me library: Hill Giant; Island; Swamp
      cast {name} -> Memnite; Hill Giant
      = opp graveyard Memnite; Forest; Shock
      = Hill Giant damage 1
      = me graveyard Island; Swamp; {name}
    """)
    play(f"""
      me hand: {name}
      opp library: Memnite; Forest; Shock
      cast {name} -> Memnite
      = opp board has Memnite
    """)


# ---- Graveyards ----


def test_only_two_are_kept() -> None:
    name = new(
        "Test Watchers",
        "Exile this creature: Each opponent chooses two cards in their graveyard and exiles the rest.",
    )
    play(f"""
      me: {name}
      me graveyard: Shock
      opp graveyard: Shock; Forest; Memnite; Island
      activate {name} -> Forest; Memnite
      = opp graveyard Forest; Memnite
      = opp exile Shock; Island
      = me graveyard Shock
    """)


def test_all_creatures_and_graveyards() -> None:
    name = new(
        "Test Nullification", "Exile all creatures and graveyards.", "Sorcery", mana_cost="{B}"
    )
    play(f"""
      me: Memnite
      opp: Hill Giant; Oblivion Ring
      me hand: {name}
      me graveyard: Forest
      opp graveyard: Shock
      cast {name}
      = me exile Memnite; Forest
      = opp exile Hill Giant; Shock
      = opp board has Oblivion Ring
    """)


@pytest.mark.parametrize("which", ["itself", "the other"])
def test_only_one_of_them_is_played(which: str) -> None:
    name = new(
        "Test Skull",
        "When this creature dies, exile it. If you do, exile the top card of your library. Until the end of your next turn, "
        "you may play one of those cards.",
        mana_cost="{R}",
    )
    first, second = (name, "Memnite") if which == "itself" else ("Memnite", name)
    play(f"""
      me: {name}
      me hand: Shock
      me library: Memnite
      cast Shock -> {name}
      = me exile {name}; Memnite
      cast {first}
      = me board has {first}
      = me cant cast {second}
    """)


# ---- Permanents ----


def test_half_go_home() -> None:
    name = new(
        "Test Split",
        "Choose target player. Return half the creatures they control to their owner's hand, rounded up.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp: Memnite; Hill Giant; Grizzly Bears
      cast {name} -> opp; Hill Giant; Memnite
      = opp hand Hill Giant; Memnite
      = opp board has Grizzly Bears
    """)


def test_exiled_rather_than_dead() -> None:
    name = new(
        "Test Aggression",
        "Target creature you control fights target creature an opponent controls. If the creature an opponent controls would "
        "die this turn, exile it instead.",
        "Instant",
        mana_cost="{G}",
    )
    play(f"""
      me hand: {name}
      me: Memnite
      opp: Memnite
      cast {name}
      = me graveyard Memnite; {name}
      = opp exile Memnite
    """)


def test_the_time_of_an_exiled_card_is_over() -> None:
    name = new(
        "Test Reaper",
        "Whenever this creature deals combat damage to a player, put target face-up card they own in exile on the bottom of "
        "their library. If you do, you gain 3 life.",
    )
    play(f"""
      me: {name}
      opp exile: Shock
      me exile: Memnite
      attack {name}
      = opp exile none
      = opp library 31
      = me life 23
    """)
    play(f"""
      me: {name}
      attack {name}
      = me life 20
    """)


# ---- When ----


def test_a_spell_that_only_then_has_flash() -> None:
    name = new(
        "Test Shift",
        "This spell has flash as long as there are five or more mana values among cards in your graveyard.\nReturn target "
        "creature card from your graveyard to the battlefield.",
        "Sorcery",
        mana_cost="{B}",
    )
    other = "Forest; Shock; Grizzly Bears; Balduvian Barbarians"
    for more_, can in ((" ; Hill Giant", "can"), ("; Memnite", "cant")):
        play(f"""
          me hand: {name}
          me graveyard: {other}{more_}
          start: opp upkeep
          = me {can} cast {name}
        """)


@pytest.mark.parametrize("spells", [1, 2])
def test_a_spell_that_only_then_is_safe(spells: int) -> None:
    """[CR 101.2]"""
    name = new(
        "Test Firecraft",
        "Test Firecraft deals 4 damage to any target.\nSpell mastery — If there are two or more instant and/or sorcery "
        "cards in your graveyard, this spell can't be countered.",
        "Sorcery",
        mana_cost="{R}",
    )
    play(f"""
      me hand: {name}
      me graveyard: {"; ".join(["Shock"] * spells)}
      opp hand: Counterspell
      cast {name} -> opp ...
      opp cast Counterspell -> {name}
      = opp life {16 if spells == 2 else 20}
    """)


def test_one_of_many_kinds() -> None:
    name = new(
        "Test Spray",
        "Target creature gets -4/-0 until end of turn. If you control a Goblin, Elf, or Giant, draw a card.",
        "Instant",
        mana_cost="{U}",
    )
    for mine, drawn in (("Hill Giant", "Wastes"), ("Memnite", "none")):
        play(f"""
          me hand: {name}
          me: {mine}
          cast {name}
          = me hand {drawn}
        """)


@pytest.mark.parametrize("black", [True, False])
def test_only_if_that_was_spent(black: bool) -> None:
    name = new(
        "Test Paranoia",
        "Counter target spell. If {B} was spent to cast this spell, that spell's controller mills X cards, where X is the "
        "spell's mana value.",
        "Instant",
        mana_cost="{1}{U}",
    )
    play(f"""
      opp lands: Island; {"Swamp" if black else "Island"}
      opp hand: {name}
      me hand: Hill Giant
      cast Hill Giant ...
      opp cast {name}
      = me library {26 if black else 30}
    """)
