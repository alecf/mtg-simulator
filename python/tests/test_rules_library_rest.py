"""Cards between zones: what is left over, each said by one or two cards.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Hands ----


@pytest.mark.parametrize(
    ("hand", "drawn"), [("Shock; Memnite; Hill Giant", 0), ("Shock", 1), ("none", 2)]
)
def test_drawing_the_difference(hand: str, drawn: int) -> None:
    name = new(
        f"Test Raid {drawn}",
        "Target opponent discards two cards. If fewer than two cards were discarded this way, you draw cards equal to the "
        "difference.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      {"" if hand == "none" else "opp hand: " + hand}
      cast {name} -> opp{"; Shock; Memnite" if drawn == 0 else ""}
      = me hand {f"{drawn} Wastes" if drawn else "none"}
    """)


def test_all_but_one_card() -> None:
    name = new(
        "Test Monomania",
        "Target player chooses a card in their hand and discards the rest.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      opp hand: Shock; Memnite; Hill Giant
      cast {name} -> opp; Memnite
      = opp hand Memnite
      = opp graveyard Shock; Hill Giant
    """)


def test_all_of_a_color() -> None:
    name = new(
        "Test Persecution",
        "Choose a color. Target player reveals their hand and discards all cards of that color.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      opp hand: Shock; Memnite; Hill Giant
      cast {name} -> opp; red
      = opp hand Memnite
      = me saw Memnite
      = opp graveyard Shock; Hill Giant
    """)


def test_all_of_a_type() -> None:
    name = new(
        "Test Decree",
        "Choose a creature type. Target player reveals their hand and discards all creature cards of that type. Then destroy "
        "all creatures of that type that player controls. They can't be regenerated.",
        "Instant",
        mana_cost="{B}",
    )
    play(f"""
      me: Hill Giant
      me hand: {name}
      opp: Hill Giant; Llanowar Elves
      opp hand: Shock; Hill Giant; Llanowar Elves
      cast {name} -> opp; Giant
      = opp hand Shock; Llanowar Elves
      = opp graveyard 2 Hill Giant
      = opp board Llanowar Elves
      = me board Hill Giant
    """)


def test_a_name_among_random_cards() -> None:
    name = new(
        "Test King",
        "{X}, {T}: Choose a card name. Target opponent reveals X cards at random from their hand. Then that player discards all "
        "cards with that name revealed this way. Activate only during your turn.",
    )
    play(f"""
      me: {name}
      opp hand: 2 Shock; Memnite
      activate {name} -> 3; opp; Shock
      = opp hand Memnite
      = opp graveyard 2 Shock
    """)


@pytest.mark.parametrize(("card", "mine"), [("Shock", False), ("Memnite", True)])
def test_a_trap_or_not(card: str, mine: bool) -> None:
    name = new(
        f"Test Check {mine}",
        "Target opponent reveals their hand. You choose a nonland card from it. Exile that card. If an instant card or a card "
        "with flash is exiled this way, they lose 1 life. Otherwise, you lose 1 life.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      opp hand: Shock; Memnite
      cast {name} -> opp; {card}
      = opp exile {card}
      = me life {19 if mine else 20}
      = opp life {20 if mine else 19}
    """)


def test_the_smallest_creatures_enter() -> None:
    name = new(
        "Test Gambit",
        "Each player chooses a card in their hand. Then each player reveals their chosen card. The owner of each creature card "
        "revealed this way with the lowest mana value puts it onto the battlefield.",
        "Sorcery",
        mana_cost="{R}",
    )
    play(f"""
      me hand: {name}; Hill Giant; Shock
      opp hand: Memnite; Shock
      cast {name} -> Hill Giant; Memnite
      = me board none
      = opp board Memnite
      = me hand Hill Giant; Shock
    """)
    # The least of the creature cards: what isn't one doesn't count.
    play(f"""
      me hand: {name}; Hill Giant; Shock
      opp hand: Memnite; Forest
      cast {name} -> Hill Giant; Forest
      = me board Hill Giant
      = opp hand Memnite; Forest
    """)


def test_permanents_or_cards_of_a_hand() -> None:
    name = new(
        "Test Madness",
        "At the beginning of your upkeep, put a despair counter on this enchantment, then each player exiles X permanents they "
        "control and/or cards from their hand, where X is the number of despair counters on this enchantment.",
        "Enchantment",
    )
    play(f"""
      me: {name}; Memnite
      me hand: Shock
      opp: Hill Giant
      opp hand: Shock
      to my upkeep -> Shock; Hill Giant
      = me exile Shock
      = opp exile Hill Giant
      = me board {name}; Memnite
    """)


def test_as_many_as_the_damage() -> None:
    name = new(
        "Test Poppet",
        "Whenever this creature deals combat damage to a player, if you have no cards in hand, that player discards cards equal "
        "to the damage.",
    )
    for hand, left in (("", "Hill Giant"), ("me hand: Forest", "Shock; Memnite; Hill Giant")):
        play(f"""
          me: {name}
          {hand}
          opp hand: Shock; Memnite; Hill Giant
          attack {name}{"" if hand else " -> Shock; Memnite"}
          = opp hand {left}
        """)


MISCHIEF = (
    "{U}: Target opponent reveals a card at random from their hand. If it's an instant or sorcery card, exile it. You may cast "
    "it without paying its mana cost for as long as it remains exiled. At the beginning of the next end step, if you haven't "
    "cast it, return it to its owner's hand. Activate only as a sorcery."
)


def test_borrowing_a_card() -> None:
    name = new("Test Mischief", MISCHIEF, "Enchantment")
    play(f"""
      me: {name}
      opp hand: Shock
      activate {name} -> opp
      = opp exile Shock
      cast Shock -> opp
      = opp life 18
      to end
      = opp graveyard Shock
    """)
    play(f"""
      me: {name}
      opp hand: Shock
      activate {name} -> opp
      to end
      = opp hand Shock
    """)
    play(f"""
      me: {name}
      opp hand: Memnite
      activate {name} -> opp
      = opp hand Memnite
      = me saw Memnite
    """)


# ---- Libraries ----


def test_until_there_is_that_card() -> None:
    name = new(
        "Test Spoils",
        "Choose a card name. Reveal cards from the top of your library until you reveal a card with that name, then put that "
        "card into your hand. Exile all other cards revealed this way, and you lose 1 life for each of the exiled cards.",
        "Instant",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      me library: Shock; Memnite; Hill Giant; Forest
      cast {name} -> Hill Giant
      = me hand Hill Giant
      = me exile Shock; Memnite
      = me life 18
    """)


@pytest.mark.parametrize("more", [True, False])
def test_one_or_two_of_five(more: bool) -> None:
    name = new(
        f"Test Advice {more}",
        "Look at the top five cards of your library. If you control more creatures than each other player, put two of those cards "
        "into your hand. Otherwise, put one of them into your hand. Then put the rest on the bottom of your library in any order.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me: Memnite
      {"" if more else "opp: Memnite"}
      me hand: {name}
      me library: Shock; Memnite; Hill Giant; Forest; Island
      cast {name} -> Shock; {"Forest; Memnite; Hill Giant; Island" if more else "Memnite; Hill Giant; Forest; Island"}
      = me hand {"Shock; Forest" if more else "Shock"}
    """)


SCRAPS = (
    "{2}: Surveil 2, then you may reveal the top card of your library. If an artifact card is revealed this way, draw a card. If "
    "you don't draw a card this way, put two +1/+1 counters on this creature."
)


@pytest.mark.parametrize(
    ("top", "answer", "drawn"),
    [("Memnite", "yes", True), ("Memnite", "no", False), ("Shock", "yes", False)],
)
def test_an_artifact_or_counters(top: str, answer: str, drawn: bool) -> None:
    name = new(f"Test Scrapper {top} {answer}", SCRAPS)
    play(f"""
      me: {name}
      me library: Forest; Island; {top}
      activate {name} -> Forest; Island; {answer}
      = me hand {top if drawn else "none"}
      = {name} {"2/2" if drawn else "4/4"}
    """)


@pytest.mark.parametrize(("top", "countered"), [("Hill Giant", False), ("Shock", True)])
def test_a_card_for_a_spell(top: str, countered: bool) -> None:
    name = new(
        f"Test Scheme {countered}",
        "Whenever an opponent casts a spell from their hand, you may reveal the top card of your library. If it shares a card "
        "type with that spell, counter that spell and that opponent may cast the revealed card without paying its mana cost.",
        "Enchantment",
    )
    play(f"""
      opp: {name}
      opp library: {top}
      me hand: Lightning Bolt
      cast Lightning Bolt -> opp; yes{"; Shock; opp" if countered else ""}
      = opp life {18 if countered else 17}
      = me graveyard Lightning Bolt
    """)


def test_a_card_for_each_symbol() -> None:
    name = new(
        "Test Grinding",
        "Chroma — Reveal the top ten cards of your library. For each blue mana symbol in the mana costs of the revealed cards, "
        "target opponent mills a card. Then put the cards you revealed this way on the bottom of your library in any order.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      me library: Counterspell; Shock
      cast {name} -> opp; Counterspell; Shock
      = opp graveyard 2 Wastes
    """)


def test_each_of_those_chosen_may_search() -> None:
    name = new(
        "Test Tracks",
        "Any number of target players may each search their library for a basic land card, put it onto the battlefield under their "
        "control, then shuffle.",
        "Sorcery",
        mana_cost="{G}",
    )
    play(f"""
      me hand: {name}
      me library: Forest
      opp library: Island
      cast {name} -> opp; yes; Island
      = opp count Island 5
      = me count Island 4
    """)


def test_what_shares_the_name_of_a_spell() -> None:
    name = new(
        "Test Surgery",
        "Counter target sorcery spell.\nDelirium — If there are four or more card types among cards in your graveyard, search the "
        "graveyard, hand, and library of that spell's controller for any number of cards with the same name as that spell, exile "
        "those cards, then that player shuffles.",
        "Instant",
        mana_cost="{U}",
    )
    for grave, gone in (("Memnite; Shock; Forest", True), ("Shock", False)):
        play(f"""
          opp hand: {name}
          opp graveyard: {grave}
          me hand: 2 Divination
          cast Divination ...
          opp cast {name} -> Divination{"; Divination; Divination" if gone else ""}
          = me hand {"none" if gone else "Divination"}
          = me exile {"2 Divination" if gone else "none"}
        """)


# ---- Graveyards ----


def test_the_top_of_the_graveyard() -> None:
    name = new(
        "Test Digger",
        "{2}: Put the top card of your graveyard on the bottom of your library.",
        "Artifact",
    )
    play(f"""
      me: {name}
      me graveyard: Shock; Memnite
      activate {name}
      = me graveyard Shock
    """)


def test_one_card_of_each_type() -> None:
    name = new(
        "Test Gorger",
        "Whenever this creature attacks, exile up to one card of each card type from defending player's graveyard. Put a +1/+1 "
        "counter on this creature for each card exiled this way.",
    )
    play(f"""
      me: {name}
      opp graveyard: Shock; Lightning Bolt; Hill Giant; Forest
      attack {name} -> Shock; Hill Giant; Forest
      = opp graveyard Lightning Bolt
      = {name} 5/5
      = opp life 15
    """)
    play(f"""
      me: {name}
      opp graveyard: Shock
      attack {name} -> none
      = {name} 2/2
    """)


def test_dancing_with_bones() -> None:
    name = new(
        "Test Dancer",
        "Whenever this creature attacks and isn't blocked, you may put the top creature card of defending player's graveyard onto "
        "the battlefield under your control. If you do, this creature assigns no combat damage this turn.",
    )
    play(f"""
      me: {name}
      opp graveyard: Memnite; Hill Giant; Shock
      attack {name} -> yes
      = me board {name}; Hill Giant
      = opp life 20
    """)
    play(f"""
      me: {name}
      opp graveyard: Shock
      attack {name} -> yes
      = opp life 18
    """)


def test_all_others_of_two_kinds() -> None:
    name = new(
        "Test Promise",
        "You may sacrifice a Goblin or Warrior. If you do, return all other Goblin and Warrior creature cards from your graveyard to "
        "the battlefield.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me: Raging Goblin
      me hand: {name}
      me graveyard: Goblin Piker; Hill Giant
      cast {name} -> yes
      = me board Goblin Piker
      = me graveyard Raging Goblin; Hill Giant; {name}
    """)


@pytest.mark.parametrize(("card", "back"), [("Lightning Bolt", True), ("Forest", False)])
def test_if_it_shares_a_type(card: str, back: bool) -> None:
    name = new(
        f"Test Wisdom {back}",
        "{2}, Exile a card from your hand: Return target card from your graveyard to your hand if it shares a card type with the "
        "card exiled this way.",
        "Enchantment",
    )
    play(f"""
      me: {name}
      me hand: {card}
      me graveyard: Shock
      activate {name} -> Shock
      = me hand {"Shock" if back else "none"}
      = me exile {card}
    """)


def test_an_aura_that_travels() -> None:
    name = new(
        "Test Plague",
        "Enchant creature\nWhen enchanted creature leaves the battlefield, that creature's controller returns this Aura from its "
        "owner's graveyard to the battlefield.",
        "Enchantment — Aura",
        mana_cost="{B}",
    )
    play(f"""
      me: Hill Giant
      me hand: {name}; Shock
      opp: Memnite
      cast {name} -> Memnite
      cast Shock -> Memnite
      = opp board {name}
    """)


def test_as_many_permanents_as_cards_below() -> None:
    name = new(
        "Test Stagnation",
        "Permanents don't untap during their controllers' untap steps.\nAt the beginning of each player's upkeep, that player "
        "chooses a permanent for each card in their graveyard, then untaps those permanents.",
        "Enchantment",
    )
    play(f"""
      me: {name}; Memnite (tapped); Hill Giant (tapped)
      me graveyard: Shock
      to my upkeep -> Hill Giant
      = Hill Giant isnt tapped
      = Memnite tapped
    """)


def test_a_card_of_the_defender() -> None:
    name = new(
        "Test Abomination",
        "Whenever this creature attacks, exile target card from defending player's graveyard.",
    )
    play(f"""
      me: {name}
      me graveyard: Memnite
      opp graveyard: Shock; Forest
      attack {name} -> Shock
      = opp exile Shock
      = opp graveyard Forest
    """)


# ---- Exile ----


def test_worlds_change() -> None:
    name = new(
        "Test Worlds",
        "Exile all creatures. Each player may put any number of creature cards from their hand onto the battlefield. Then put all "
        "cards exiled this way into their owners' hands. Exile Test Worlds.",
        "Sorcery",
        mana_cost="{G}",
    )
    play(f"""
      me: Memnite
      me hand: {name}; Hill Giant
      opp: Memnite
      cast {name} -> Hill Giant
      = me board Hill Giant
      = me hand Memnite
      = opp hand Memnite
      = me exile {name}
    """)


def test_hands_change_places() -> None:
    name = new(
        "Test Mirror",
        "Whenever you draw a card, exile the top card of your library face down.\nAt the beginning of your upkeep, you may exile all "
        "cards from your hand face down. If you do, put all other cards you own exiled with this artifact into your hand.",
        "Artifact",
    )
    draw = new("Test One More", "Draw a card.", "Sorcery", mana_cost="{U}")
    play(f"""
      me: {name}
      me hand: {draw}; Shock
      me library: Forest; Memnite
      cast {draw}
      = me hand Shock; Forest
      to my upkeep -> yes
      = me hand Memnite
    """)


# ---- Permanents ----


@pytest.mark.parametrize("paid", [True, False])
def test_the_second_one_unless(paid: bool) -> None:
    name = new(
        f"Test Withdrawal {paid}",
        "Return target creature to its owner's hand. Then return another target creature to its owner's hand unless its controller "
        "pays {1}.",
        "Instant",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp: Memnite; Hill Giant
      cast {name} -> Memnite; Hill Giant; {"yes" if paid else "no"}
      = opp hand Memnite{"" if paid else "; Hill Giant"}
    """)


@pytest.mark.parametrize("top", [True, False])
def test_on_top_for_two_damage(top: bool) -> None:
    name = new(
        f"Test Clash {top}",
        "Choose target nonland permanent. Its owner may put it on top of their library. If they do, Test Clash "
        f"{top} deals 2 damage to them. If they didn't put the card on top of their library, they put it on the bottom.",
        "Instant",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp: Memnite
      cast {name} -> Memnite; {"yes" if top else "no"}
      = opp life {18 if top else 20}
      = opp board none
      = opp top {"Memnite" if top else "Wastes"}
    """)


@pytest.mark.parametrize("full", [True, False])
def test_one_or_both(full: bool) -> None:
    name = new(
        f"Test Slaughter {full}",
        "Target player sacrifices a creature or planeswalker of their choice.\nDelirium — If there are four or more card types among "
        "cards in your graveyard, instead that player sacrifices a creature and a planeswalker of their choice.",
        "Instant",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock; Forest{"; Memnite" if full else ""}
      opp: Memnite; Hill Giant; Jace Beleren
      cast {name} -> opp; Memnite
      = opp board Hill Giant{"" if full else "; Jace Beleren"}
    """)


def test_another_red_spell() -> None:
    name = new(
        "Test Hothead",
        "This creature enters with two -1/-1 counters on it unless you've cast another red spell this turn.",
        mana_cost="{R}",
        power="4",
        toughness="4",
    )
    play(f"""
      me hand: {name}; Shock
      cast {name}
      = {name} 2/2
    """)
    play(f"""
      me hand: {name}; Shock
      cast Shock -> opp
      cast {name}
      = {name} 4/4
    """)
    # Not cast itself, so that every such spell is another one.
    play(f"""
      me: Memnite
      me hand: {name}; Cloudshift
      cast {name}
      = {name} 2/2
      cast Cloudshift -> {name}
      = {name} 4/4
    """)


def test_cheaper_after_another() -> None:
    name = new(
        "Test Duel",
        "This spell costs {2} less to cast if you've cast another instant or sorcery spell this turn.\nYou gain 1 life.",
        "Sorcery",
        mana_cost="{2}{G}",
    )
    play(f"""
      me hand: {name}; Shock; Memnite
      cast Memnite
      cast {name}
      = me untapped 17
    """)
    play(f"""
      me hand: {name}; Shock
      cast Shock -> opp
      cast {name}
      = me untapped 18
    """)


# ---- What stays refused ----


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        (
            "Choose a color. Target player reveals their hand and discards all cards of that type.",
            "Sorcery",
        ),
        (
            "When this creature dies, exile target card from defending player's graveyard.",
            "Creature",
        ),
        ("Put all cards exiled this way into their owners' hands.", "Sorcery"),
        ("When this creature enters, that player discards cards equal to the damage.", "Creature"),
    ],
)
def test_refused(text: str, kind: str) -> None:
    refused(text, kind)
