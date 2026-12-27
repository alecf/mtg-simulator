"""Single cards between zones, with the engine's newer words.

What is expected here was written from the text and the rules, not from the definitions.
"""

import pytest
from combat_texts import new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- What is exiled or revealed, and how big it is ----


def test_as_big_as_the_top_card() -> None:
    name = new(
        "Left Plasm",
        "Whenever this creature attacks, exile the top card of your library. If it's a creature card, this creature gets +X/+Y until "
        "end of turn, where X is the exiled creature card's power and Y is its toughness.",
        power="4",
        toughness="4",
    )
    play(f"""
      me: {name}
      me library: Hill Giant
      attack {name}
      = opp life 13
      = me exile Hill Giant
    """)
    play(f"""
      me: {name}
      me library: Shock
      attack {name}
      = opp life 16
    """)


def test_a_card_at_random_hurts_both() -> None:
    name = new(
        "Left Fire",
        "Target creature's controller reveals a card at random from their hand. ~ deals damage to that creature and that player equal "
        "to the revealed card's mana value.",
        "Instant",
        mana_cost="{R}",
    )
    play(f"""
      opp: Craw Wurm (+1/+1 2)
      opp hand: Hill Giant
      me hand: {name}
      cast {name} -> Craw Wurm
      = opp life 16
      = Craw Wurm damage 4
      = opp hand Hill Giant
    """)
    play(f"""
      opp: Craw Wurm (+1/+1 2)
      me hand: {name}
      cast {name} -> Craw Wurm
      = opp life 20
      = Craw Wurm damage 0
    """)


def test_unless_they_pay_life() -> None:
    name = new(
        "Left Wand",
        "{3}, {T}: Target player reveals a card at random from their hand. If it's a land card, that player discards it unless they pay "
        "1 life. If it isn't a land card, the player discards it unless they pay life equal to its mana value. Activate only during "
        "your turn.",
        "Artifact",
    )
    for card, paid in (("Hill Giant", 4), ("Forest", 1)):
        play(f"""
          me: {name}
          opp hand: {card}
          activate {name} -> opp; yes
          = opp life {20 - paid}
          = opp hand {card}
        """)
        play(f"""
          me: {name}
          opp hand: {card}
          activate {name} -> opp; no
          = opp life 20
          = opp graveyard {card}
        """)
    play(f"""
      me: {name}
      activate {name} -> opp
      = opp life 20
    """)


def test_so_many_white_cards() -> None:
    name = new(
        "Left Inquisition",
        "Target player reveals their hand. ~ deals damage to that player equal to the number of white cards in their hand.",
        "Sorcery",
        mana_cost="{R}",
    )
    play(f"""
      me hand: {name}
      opp hand: Savannah Lions; Savannah Lions; Shock
      cast {name} -> opp
      = opp life 18
    """)


# ---- Discarding ----


def test_that_player_discards_anyway() -> None:
    name = new(
        "Left Delusion",
        "Counter target spell unless its controller pays {1}. That player discards a card.",
        "Instant",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp hand: Hill Giant; Shock
      start: opp main
      opp cast Hill Giant ...
      cast {name} -> Hill Giant; no
      = opp graveyard Hill Giant; Shock
      = opp hand none
    """)
    play(f"""
      me hand: {name}
      opp hand: Hill Giant; Shock
      start: opp main
      opp cast Hill Giant ...
      cast {name} -> Hill Giant; yes
      resolve
      = opp board has Hill Giant
      = opp hand none
    """)


def test_draws_as_many_as_were_discarded() -> None:
    name = new(
        "Left Forget",
        "Target player discards two cards, then draws as many cards as they discarded this way.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp hand: Shock
      opp library: Hill Giant; Island
      cast {name} -> opp
      = opp hand Hill Giant
      = opp graveyard Shock
    """)


def test_one_for_each_discarded() -> None:
    name = new(
        "Left Rites",
        "Discard any number of cards. Target player reveals their hand, then you choose a nonland card from it for each card discarded "
        "this way. That player discards those cards.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}; Island; Island
      opp hand: Shock; Hill Giant; Forest
      cast {name} -> opp; Island; Hill Giant
      = me hand Island
      = opp hand Shock; Forest
    """)
    # Three are discarded for only two that aren't lands.
    play(f"""
      me hand: {name}; 3 Island
      opp hand: Shock; Hill Giant; Forest
      cast {name} -> opp; Island; Island; Island
      = opp hand Forest
    """)


def test_one_of_each_others_choice() -> None:
    name = new(
        "Left Augermage",
        "{T}: Reveal your hand and discard a card of target opponent's choice. Then that player reveals their hand and discards a card "
        "of your choice. Activate only as a sorcery.",
    )
    play(f"""
      me: {name}
      me hand: Shock; Hill Giant
      opp hand: Island; Swamp
      activate {name} -> opp; Hill Giant; Swamp
      = me hand Shock
      = opp hand Island
    """)


def test_all_of_its_colors() -> None:
    name = new(
        "Left Extraction",
        "As an additional cost to cast this spell, sacrifice a creature.\nTarget player reveals their hand and discards all cards of "
        "each of the sacrificed creature's colors.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me: Hill Giant
      me hand: {name}
      opp hand: Shock; Craw Wurm; Memnite
      cast {name} -> opp
      = opp hand Craw Wurm; Memnite
    """)


def test_all_but_the_single_ones() -> None:
    name = new(
        "Left Hint",
        "Target player reveals their hand. That player discards all nonland cards with the same name as another card in their hand.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      opp hand: 2 Shock; Hill Giant; 2 Island
      cast {name} -> opp
      = opp hand Hill Giant; 2 Island
      = opp graveyard 2 Shock
    """)


def test_another_unless_they_pay() -> None:
    name = new(
        "Left Flay",
        "Target player discards a card at random. Then that player discards another card at random unless they pay {1}.",
        "Sorcery",
        mana_cost="{B}",
    )
    for answer, left in (("yes", "Shock"), ("no", "none")):
        play(f"""
          me hand: {name}
          opp hand: 2 Shock
          cast {name} -> opp; {answer}
          = opp hand {left}
        """)


def test_on_top_instead_of_into_the_graveyard() -> None:
    """Only if an effect does it: not in the cleanup step, nor to pay. [CR 701.9a]"""
    name = new(
        "Left Library",
        "If an effect causes you to discard a card, discard it, but you may put it on top of your library instead of into your "
        "graveyard.",
        "Artifact",
    )
    rot = new("Left Rot", "Target player discards a card.", "Sorcery", mana_cost="{B}")
    pay = new("Left Payment", "Discard a card: You gain 1 life.")
    play(f"""
      me: {name}
      me hand: {rot}; Hill Giant
      cast {rot} -> me; yes
      = me top Hill Giant
      = me graveyard {rot}
    """)
    play(f"""
      me: {name}
      me hand: {rot}; Hill Giant
      cast {rot} -> me; no
      = me graveyard Hill Giant; {rot}
    """)
    play(f"""
      me: {name}; {pay}
      me hand: Hill Giant
      activate {pay}
      = me life 21
      = me graveyard Hill Giant
    """)


# ---- Names ----


def test_hand_and_graveyard() -> None:
    name = new(
        "Left Crisis",
        "Exile all cards from target player's hand and graveyard.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}; Shock
      opp hand: Shock; Island
      opp graveyard: Hill Giant
      cast {name} -> opp
      = opp hand none
      = opp graveyard none
      = opp exile Shock; Island; Hill Giant
      = me hand Shock
    """)


def test_their_likes_in_the_library() -> None:
    name = new(
        "Left Echoes",
        "Exile all cards from target player's graveyard other than basic land cards. For each card exiled this way, search that player's "
        "library for all cards with the same name as that card and exile them. Then that player shuffles.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      opp graveyard: Shock; Forest; Hill Giant
      opp library: Shock; Forest; Shock; Craw Wurm
      cast {name} -> opp; Shock; Shock
      = opp exile 3 Shock; Hill Giant
      = opp graveyard Forest
      = opp library 32
    """)


def test_the_name_everywhere() -> None:
    name = new(
        "Left Stone",
        "{2}, {T}: Exile target nonland card from a graveyard, all other cards from graveyards with the same name as that card, and all "
        "permanents with that name.",
        "Artifact",
    )
    play(f"""
      me: {name}; Hill Giant; Memnite
      me graveyard: Hill Giant; Shock
      opp graveyard: Hill Giant
      activate {name} -> Hill Giant
      = me board {name}; Memnite
      = me graveyard Shock
      = opp graveyard none
      = me exile 2 Hill Giant
    """)


def test_who_cast_the_same() -> None:
    name = new(
        "Left Reminder",
        "Search your library for a nonland card and reveal it. Each opponent who cast a spell this turn with the same name as that card "
        "loses 6 life. Then shuffle.",
        "Instant",
        mana_cost="{B}",
    )
    for found, life in (("Shock", 14), ("Hill Giant", 20)):
        play(f"""
          me hand: {name}
          me library: Shock; Hill Giant
          opp hand: Shock
          opp cast Shock -> me
          cast {name} -> {found}
          = opp life {life}
          = me library 32
        """)


def test_countered_if_there_is_one_already() -> None:
    name = new(
        "Left Bazaar",
        "Whenever a player casts a spell, counter it if a card with the same name is in a graveyard or a nontoken permanent with the same "
        "name is on the battlefield.",
        "Enchantment",
    )
    play(f"""
      me: {name}; Hill Giant
      me hand: Hill Giant; Shock; Memnite
      opp graveyard: Shock
      cast Hill Giant
      = me graveyard Hill Giant
      cast Shock -> opp
      = opp life 20
      cast Memnite
      = me board has Memnite
    """)


def test_what_a_card_exiled_with_it_is_called() -> None:
    name = new(
        "Left Reaver",
        "{T}: Exile the top three cards of target player's library.\n"
        "{U}{U}, Sacrifice this creature: Counter target spell with the same name as a card exiled with this creature.",
    )
    play(f"""
      me: {name}
      opp hand: Shock; Memnite
      opp library: Shock; Island; Forest
      activate {name} -> opp
      to opp main
      opp cast Memnite ...
      = me cant activate {name}
      resolve
      opp cast Shock -> me ...
      activate {name} -> Shock
      = me life 20
    """)


def test_the_like_from_their_library() -> None:
    name = new(
        "Left Facture",
        "Choose target permanent an opponent controls. Search that player's library for a card with the same name and put it onto the "
        "battlefield under your control. Then that player shuffles.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp: Hill Giant
      opp library: Hill Giant; Shock
      cast {name} -> Hill Giant; Hill Giant
      = me board Hill Giant
      = opp board Hill Giant
      = opp library 31
    """)


def test_the_same_name_as_one_you_have() -> None:
    name = new(
        "Left Matcher",
        "When this creature enters, you may search your library for a card with the same name as another creature you control, reveal it, "
        "put it into your hand, then shuffle.",
        mana_cost="{1}",
    )
    play(f"""
      me: Hill Giant
      me hand: {name}
      me library: Shock; {name}; Hill Giant
      cast {name} -> yes; Hill Giant
      = me hand Hill Giant
    """)


# ---- Libraries ----


def test_under_and_on_top_of_theirs() -> None:
    name = new(
        "Left Ransack",
        "Look at the top three cards of target player's library. Put any number of them on the bottom of that library in any order and "
        "the rest on top of the library in any order.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp library: Shock; Island; Hill Giant
      cast {name} -> opp; Shock
      = opp library 33
    """)


def test_all_are_creatures() -> None:
    name = new(
        "Left Preserve",
        "At the beginning of your upkeep, each player reveals the top card of their library. If all cards revealed this way are creature "
        "cards, put those cards onto the battlefield under their owners' control.",
        "Enchantment",
    )
    play(f"""
      start: opp end
      me: {name}
      me library: Hill Giant
      opp library: Memnite
      to my upkeep
      = me board {name}; Hill Giant
      = opp board Memnite
    """)
    play(f"""
      start: opp end
      me: {name}
      me library: Hill Giant
      opp library: Shock
      to my upkeep
      = me board {name}
      = me top Hill Giant
    """)


def test_one_of_each_basic_land_type() -> None:
    name = new(
        "Left Balance",
        "Search your library for a land card of each basic land type, put those cards onto the battlefield, then shuffle.",
        "Sorcery",
        mana_cost="{G}",
    )
    play(f"""
      me hand: {name}
      me library: Island; Forest; Forest; Mountain
      cast {name} -> Island; Forest; Mountain
      = me count Island 5
      = me count Forest 5
      = me count Mountain 5
      = me library 31
    """)


def test_two_if_kicked() -> None:
    name = new(
        "Left Journey",
        "Kicker {2}\nSearch your library for a basic land card. If this spell was kicked, instead search your library for a basic land "
        "card and a Vehicle card. Reveal those cards, put them into your hand, then shuffle.",
        "Sorcery",
        mana_cost="{G}",
    )
    shrine = new("Left Vehicle", "", "Artifact — Vehicle", mana_cost="{G}")
    play(f"""
      me hand: {name}
      me library: Island; {shrine}
      cast {name} -> kicked 2; Island; {shrine}
      = me hand Island; {shrine}
    """)
    play(f"""
      me hand: {name}
      me library: Island; {shrine}
      cast {name} -> Island
      = me hand Island
    """)


def test_when_you_search_this_way() -> None:
    """[CR 603.12]"""
    name = new(
        "Left Wanderings",
        "Search your library for a basic land card, put it onto the battlefield tapped, then shuffle. When you search your library this "
        "way, put a +1/+1 counter on target creature you control.",
        "Sorcery",
        mana_cost="{G}",
    )
    play(f"""
      me: Hill Giant
      me hand: {name}
      me library: Island
      cast {name} -> Island; Hill Giant
      = Hill Giant 4/4
      = me count Island 5
    """)


def test_another_aura_attached_to_it() -> None:
    name = new(
        "Left Paws",
        "Whenever an Aura you control enters, if you cast it, you may search your library for an Aura card with mana value less than or "
        "equal to that Aura and with a different name than each Aura you control, put that card onto the battlefield attached to "
        "~, then shuffle.",
        power="2",
        toughness="2",
    )
    one, two, three = (
        new(
            f"Left Aura {n}",
            "Enchant creature\nEnchanted creature gets +1/+1.",
            "Enchantment — Aura",
            mana_cost=c,
        )
        for n, c in (("One", "{1}"), ("Two", "{1}"), ("Three", "{3}"))
    )
    play(f"""
      me: {name}; Hill Giant
      me hand: {one}
      me library: {one}; {two}; {three}
      cast {one} -> Hill Giant; yes; {two}
      = {name} 3/3
      = Hill Giant 4/4
      = me library 32
    """)


def test_three_cards_instead_of_a_draw() -> None:
    """[CR 614.5]"""
    name = new(
        "Left Sages",
        "If you would draw a card, instead reveal the top three cards of your library. Put all creature cards revealed this way into "
        "your hand and the rest on the bottom of your library in any order.",
    )
    play(f"""
      start: opp end
      me: {name}
      me library: Hill Giant; Shock; Memnite; Island
      to my upkeep
      to my main
      = me hand Hill Giant; Memnite
      = me top Island
    """)


def test_their_next_draw_is_exiled() -> None:
    """Only the first one of that turn, and it may be played in that turn."""
    name = new(
        "Left Praetor",
        "At the beginning of each opponent's upkeep, the next time they would draw a card this turn, instead they exile the top card of "
        "their library. They may play it this turn.",
    )
    draw = new("Left Ponder", "Draw a card.", "Instant", mana_cost="{U}")
    play(f"""
      me: {name}
      opp hand: {draw}
      opp library: Memnite; Shock
      start: opp upkeep
      to opp main
      = opp exile Memnite
      = opp can cast Memnite
      opp cast {draw}
      = opp hand Shock
      opp cast Memnite
      = opp board Memnite
    """)


# ---- Graveyards ----


def test_the_top_card_of_a_graveyard() -> None:
    """The last one that was put there. [CR 404.2]"""
    name = new(
        "Left Spirit",
        "{T}: If the top card of target player's graveyard is a creature card, put that card on top of that player's library.",
    )
    play(f"""
      me: {name}
      opp graveyard: Shock; Hill Giant
      activate {name} -> opp
      = opp top Hill Giant
      = opp graveyard Shock
    """)
    play(f"""
      me: {name}
      opp graveyard: Hill Giant; Shock
      activate {name} -> opp
      = opp graveyard Hill Giant; Shock
    """)


def test_one_of_the_top_two() -> None:
    name = new(
        "Left Grimoire",
        "{4}, {T}: Target opponent chooses one of the top two cards of your graveyard. Exile that card and put the other one into your "
        "hand.",
        "Artifact",
    )
    play(f"""
      me: {name}
      me graveyard: Island; Shock; Hill Giant
      activate {name} -> opp; Shock
      = me exile Shock
      = me hand Hill Giant
      = me graveyard Island
    """)


def test_the_strongest_one() -> None:
    name = new(
        "Left Hag",
        "When this creature enters, return to your hand the creature card in your graveyard with the greatest power. If two or more cards "
        "are tied for greatest power, you choose one of them.",
        mana_cost="{B}",
    )
    play(f"""
      me hand: {name}
      me graveyard: Hill Giant; Craw Wurm; Memnite
      cast {name}
      = me hand Craw Wurm
    """)


def test_fed_from_the_graveyard() -> None:
    name = new(
        "Left Gost",
        "At the beginning of your upkeep, sacrifice this creature unless you put two cards from your graveyard on the bottom of your "
        "library.",
    )
    play(f"""
      start: opp end
      me: {name}
      me graveyard: Shock; Island; Forest
      to my upkeep -> yes; Shock; Island
      = me graveyard Forest
      = me board {name}
    """)
    play(f"""
      start: opp end
      me: {name}
      me graveyard: Shock
      to my upkeep
      = me graveyard Shock; {name}
    """)


def test_back_for_a_wall() -> None:
    name = new(
        "Left Wall",
        "Whenever you discard a card, you may sacrifice this creature. If you do, return the discarded card from your graveyard to your "
        "hand.",
    )
    rot = new("Left Rot Two", "Target player discards a card.", "Sorcery", mana_cost="{B}")
    play(f"""
      me: {name}
      me hand: {rot}; Hill Giant
      cast {rot} -> me; yes
      = me hand Hill Giant
      = me board none
    """)


def test_both_come_back() -> None:
    name = new(
        "Left Master",
        "Enchant creature\nWhen enchanted creature dies, return that card to its owner's hand. If that card is returned to its owner's "
        "hand this way, you may pay {U}{U}{U}. If you do, return this card to its owner's hand.",
        "Enchantment — Aura",
    )
    play(f"""
      me: Hill Giant; {name} (on Hill Giant)
      me hand: Murder
      cast Murder -> Hill Giant; yes
      = me hand Hill Giant; {name}
    """)
    play(f"""
      me: Hill Giant; {name} (on Hill Giant)
      me hand: Murder
      cast Murder -> Hill Giant; no
      = me hand Hill Giant
    """)


def test_third_from_the_top() -> None:
    name = new(
        "Left Ego",
        "Enchant creature\n{3}{U}{U}: Put enchanted creature into its owner's library third from the top.",
        "Enchantment — Aura",
    )
    draw = new("Left Divination", "Target player draws two cards.", "Sorcery", mana_cost="{U}")
    play(f"""
      me: Hill Giant; {name} (on Hill Giant)
      me hand: {draw}
      me library: Shock; Island; Forest
      activate {name}
      cast {draw} -> me
      = me hand Shock; Island
      = me top Hill Giant
    """)


# ---- Exile ----


def test_in_its_place_until_the_end() -> None:
    name = new(
        "Left Doppelganger",
        "{3}{U}, Exile this creature: You may put a creature card from your hand onto the battlefield. If you do, that creature gains "
        "haste until end of turn. At the beginning of the next end step, sacrifice that creature. If you do, return this card to the "
        "battlefield.",
    )
    play(f"""
      me: {name}
      me hand: Hill Giant
      activate {name} -> yes; Hill Giant
      = me board Hill Giant
      = Hill Giant has haste
      = me exile {name}
      to end
      resolve
      = me board {name}
      = me graveyard Hill Giant
    """)
    # What is gone by then isn't sacrificed.
    play(f"""
      me: {name}
      me hand: Hill Giant; Murder
      activate {name} -> yes; Hill Giant
      cast Murder -> Hill Giant
      to end
      = me board none
      = me exile {name}
    """)


def test_borrowed_until_the_end_of_turn() -> None:
    name = new(
        "Left Theft",
        "Target player reveals their hand. You choose an instant or sorcery card from it and exile that card. You may cast that card for "
        "as long as it remains exiled. At the beginning of the next end step, if you haven't cast the card, return it to its owner's hand.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      opp hand: Shock; Hill Giant
      cast {name} -> opp; Shock
      = opp exile Shock
      cast Shock -> opp
      = opp life 18
      to end
      = opp graveyard Shock
    """)
    play(f"""
      me hand: {name}
      opp hand: Shock; Hill Giant
      cast {name} -> opp; Shock
      to end
      = opp hand Shock; Hill Giant
    """)


def test_whoever_controls_it_looks() -> None:
    name = new(
        "Left Minister",
        "Whenever a creature deals combat damage to one of your opponents, its controller looks at the top card of that opponent's library "
        "and exiles it face down. They may play that card for as long as it remains exiled. Mana of any type can be spent to cast a spell "
        "this way.",
    )
    play(f"""
      me: {name}; Hill Giant
      opp library: Memnite
      attack Hill Giant
      = opp life 17
      = me can cast Memnite
      cast Memnite
      = me board has Memnite
    """)


def test_one_of_those_for_nothing() -> None:
    name = new(
        "Left Court",
        "When this enchantment enters, you become the monarch.\n"
        "At the beginning of your upkeep, exile the top card of target opponent's library. You may play that card for as long as it "
        "remains exiled, and mana of any type can be spent to cast it. If you're the monarch, until end of turn, you may cast a spell "
        "from among cards exiled with this enchantment without paying its mana cost.",
        "Enchantment",
        mana_cost="{W}",
    )
    play(f"""
      me hand: {name}
      me lands: Plains
      opp library: Island; Craw Wurm; Hill Giant
      cast {name}
      to my upkeep -> opp
      to my main
      cast Craw Wurm
      = me board has Craw Wurm
      = me cant cast Hill Giant
    """)
    play(f"""
      start: opp end
      me: {name}
      opp library: Craw Wurm
      to my upkeep -> opp
      to my main
      = me can cast Craw Wurm
      cast Craw Wurm
      = me untapped 14
      = me board has Craw Wurm
    """)


def test_a_card_that_was_exiled_with_it() -> None:
    name = new(
        "Left Vessel",
        "{3}, {T}: Target player exiles a card from their hand. Activate only as a sorcery.\n"
        "{1}: Choose a card exiled with this artifact. You may play that card this turn.",
        "Artifact",
    )
    play(f"""
      me: {name}
      opp hand: Memnite
      activate {name} -> opp
      = me cant cast Memnite
      activate {name} -> Memnite
      cast Memnite
      = me board has Memnite
    """)


def test_up_to_two_for_nothing() -> None:
    name = new(
        "Left Calamity",
        "You may cast up to two instant and/or sorcery spells with total mana value 4 or less from your graveyard and/or hand without "
        "paying their mana costs. If those spells would be put into your graveyard, exile them instead. Exile ~.",
        "Instant",
        mana_cost="{R}",
    )
    play(f"""
      me hand: {name}; Shock
      me graveyard: Shock
      cast {name} -> Shock; Shock; Shock; opp; Shock; opp
      = opp life 16
      = me exile 2 Shock; {name}
      = me graveyard none
    """)


def test_from_the_command_zone() -> None:
    name = new(
        "Left Golem",
        "Whenever this creature deals combat damage to a player, you may cast your commander from the command zone without paying its mana "
        "cost.",
        power="1",
        toughness="1",
    )
    assert name


def test_exiled_and_back_at_the_end() -> None:
    name = new(
        "Left Intervention",
        "If a permanent you control would be put into a graveyard from the battlefield this turn, exile it instead. Return it to the "
        "battlefield under its owner's control at the beginning of the next end step.",
        "Instant",
        mana_cost="{W}",
    )
    play(f"""
      me: Hill Giant; Memnite
      opp: Craw Wurm
      me hand: {name}; 3 Murder
      cast {name}
      cast Murder -> Hill Giant
      = me exile Hill Giant
      cast Murder -> Craw Wurm
      = opp graveyard Craw Wurm
      to end
      = me board Hill Giant; Memnite
    """)


def test_any_color_for_those() -> None:
    name = new(
        "Left Dragon",
        "At the beginning of your end step, exile the top card of each opponent's library. You may play those cards for as long as they "
        "remain exiled. If you cast a spell this way, you may spend mana as though it were mana of any color to cast it.\nWhenever a "
        "nonland permanent an opponent owns enters the battlefield under your control, they lose life equal to its mana value.",
    )
    play(f"""
      me: {name}
      me lands: 6 Island
      opp library: Hill Giant
      to end
      = opp exile Hill Giant
      to my main
      cast Hill Giant
      = me board has Hill Giant
      = opp life 16
    """)


# ---- Several players ----


def test_a_villainous_choice() -> None:
    """[CR 701.55a]"""
    name = new(
        "Left Mara",
        "Each opponent faces a villainous choice — They exile cards from the top of their library until they exile a nonland card, then "
        "you may cast that card without paying its mana cost, or that player exiles the top four cards of their library and ~ deals "
        "damage equal to the total mana value of those exiled cards to that player.",
        "Sorcery",
        mana_cost="{R}",
    )
    play(f"""
      me hand: {name}
      opp library: Island; Hill Giant; Shock; Memnite
      cast {name} -> 1; Hill Giant
      = me board has Hill Giant
      = opp life 20
    """)
    play(f"""
      me hand: {name}
      opp library: Island; Hill Giant; Shock; Memnite
      cast {name} -> 2
      = opp life 15
      = opp library 30
    """)


def test_for_what_they_drew() -> None:
    name = new(
        "Left Psyche",
        "Each player shuffles the cards from their hand into their library, then draws that many cards.\nMetalcraft — If you control "
        "three or more artifacts, ~ deals damage to each opponent equal to the number of cards that player has drawn this turn.",
        "Sorcery",
        mana_cost="{R}",
    )
    play(f"""
      me: 3 Memnite
      me hand: {name}
      opp hand: 2 Shock
      cast {name}
      = opp life 18
    """)
    play(f"""
      me hand: {name}
      opp hand: 2 Shock
      cast {name}
      = opp life 20
    """)


def test_starting_again() -> None:
    name = new(
        "Left Purge",
        "Return all permanents to their owners' hands. Each player chooses up to seven cards in their hand, then shuffles the rest into "
        "their library. Each player loses all unspent mana.",
        "Sorcery",
        mana_cost="{W}",
    )
    play(f"""
      me hand: {name}
      opp: Hill Giant
      opp lands: Island
      cast {name} -> Forest; Hill Giant
      = me hand Forest
      = opp hand Hill Giant
      = opp count Island 0
      = opp library 31
    """)


def test_who_has_the_most() -> None:
    name = new(
        "Left Renegade",
        "At the beginning of your upkeep, if a player has more cards in hand than each other player, the player who has the most cards in "
        "hand gains control of ~.",
    )
    play(f"""
      start: opp end
      me: {name}
      opp hand: Shock
      to my upkeep
      = opp board {name}
    """)
    play(f"""
      start: opp end
      me: {name}
      me hand: Shock
      opp hand: Shock
      to my upkeep
      = me board {name}
    """)


def test_unless_another_player_pays() -> None:
    name = new(
        "Left Weirding",
        "If a player would draw a card, they reveal it instead. Then any other player may pay 2 life. If a player does, put that card into "
        "its owner's graveyard. Otherwise, that player draws a card.",
        "Enchantment",
    )
    draw = new("Left Draw", "Draw a card.", "Instant", mana_cost="{U}")
    play(f"""
      me: {name}
      me hand: {draw}
      me library: Shock; Island
      cast {draw} -> yes
      = opp life 18
      = me hand none
      = me graveyard Shock; {draw}
      = me top Island
    """)
    play(f"""
      me: {name}
      me hand: {draw}
      me library: Shock; Island
      cast {draw} -> no
      = opp life 20
      = me hand Shock
      = opp saw Shock
    """)


def test_if_any_player_pays() -> None:
    name = new(
        "Left Scrying",
        "Draw three cards. Then if any player pays {2}, discard three cards.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {name}
      me library: 3 Shock
      cast {name} -> no; yes
      = me hand none
    """)
    play(f"""
      me hand: {name}
      me library: 3 Shock
      cast {name} -> no; no
      = me hand 3 Shock
    """)


# ---- Others ----


def test_all_four_places() -> None:
    name = new(
        "Left Alignment",
        "At the beginning of your upkeep, you may reveal your hand. If you do, you win the game if you own a card named ~ in exile, in "
        "your hand, in your graveyard, and on the battlefield.",
        "Enchantment",
    )
    assert name


def test_no_card_from_exile_was_played() -> None:
    name = new(
        "Left Visions",
        "At the beginning of your upkeep, exile the top card of your library. You may play that card this turn.\n"
        "At the beginning of your end step, if you didn't play a card from exile this turn, create a tapped Powerstone token.",
        "Enchantment",
    )
    for card, does, n in (
        ("Memnite", "cast Memnite", 0),
        ("Island", "play Island", 0),
        ("Shock", "= me life 20", 1),
    ):
        play(f"""
          start: opp end
          me: {name}
          me library: {card}
          to my upkeep
          to my main
          {does}
          to end
          resolve
          = me count Powerstone {n}
        """)


def test_a_card_that_shares_a_color() -> None:
    """[CR 118.9]"""
    name = new(
        "Left Halls",
        "Rather than pay the mana cost for a spell, its controller may discard a card that shares a color with that spell.",
        "Enchantment",
    )
    play(f"""
      me: {name}
      me hand: Hill Giant; Shock; Craw Wurm
      cast Hill Giant -> alt
      = me untapped 20
      = me hand Craw Wurm
      = me cant cast Shock
    """)


def test_by_how_many_they_have() -> None:
    name = new(
        "Left Descendant",
        "At the beginning of your upkeep, put a +1/+1 counter on this creature for each card in your hand, then remove a +1/+1 counter "
        "from this creature for each card in target opponent's hand.",
        power="1",
        toughness="1",
    )
    play(f"""
      start: opp end
      me: {name}
      me hand: 3 Shock
      opp hand: Shock
      to my upkeep -> opp
      = {name} 3/3
    """)


def test_what_was_theirs() -> None:
    """Only what is in a graveyard now, and for whom controlled it. [CR 608.2h]"""
    name = new(
        "Left Bane",
        "Destroy X target artifacts. ~ deals damage to each player equal to the number of artifacts they controlled that were put into a "
        "graveyard this way.",
        "Sorcery",
        mana_cost="{X}{R}",
    )
    play(f"""
      me hand: {name}
      me: Memnite
      opp: 2 Ornithopter; Darksteel Ingot
      cast {name} -> 3; Memnite; Ornithopter; Darksteel Ingot
      = me life 19
      = opp life 19
      = opp board has Darksteel Ingot
    """)


def test_an_enchantment_goes_back() -> None:
    name = new(
        "Left Familiar",
        "When this creature enters, sacrifice it unless you return an enchantment to its owner's hand.",
        mana_cost="{1}",
    )
    aura = new("Left Glory", "", "Enchantment", mana_cost="{1}")
    play(f"""
      me hand: {name}
      opp: {aura}
      cast {name} -> {aura}
      = me board {name}
      = opp hand {aura}
    """)
    play(f"""
      me hand: {name}
      cast {name}
      = me graveyard {name}
    """)


def test_named_like_one_in_your_graveyard() -> None:
    name = new(
        "Left Candles",
        "{4}, {T}: Reveal the top card of your library. If it has the same name as a card in your graveyard, put it into your graveyard. "
        "Otherwise, draw a card.",
        "Artifact",
    )
    play(f"""
      me: {name}
      me graveyard: Shock
      me library: Shock
      activate {name}
      = me graveyard 2 Shock
    """)
    play(f"""
      me: {name}
      opp graveyard: Shock
      me library: Shock
      activate {name}
      = me hand Shock
    """)


def test_once_it_is_countered() -> None:
    name = new(
        "Left Aether",
        "Counter target spell. If that spell is countered this way, its controller may put a creature card from their hand onto the "
        "battlefield.",
        "Instant",
        mana_cost="{U}",
    )
    sure = new(
        "Left Sure", "This spell can't be countered.\nYou gain 1 life.", "Instant", mana_cost="{W}"
    )
    play(f"""
      me hand: {name}
      opp hand: Shock; Hill Giant
      opp cast Shock -> me ...
      cast {name} -> Shock; Hill Giant
      = me life 20
      = opp board Hill Giant
    """)
    play(f"""
      me hand: {name}
      opp hand: {sure}; Hill Giant
      opp cast {sure} ...
      cast {name} -> {sure}
      resolve
      = opp life 21
      = opp hand Hill Giant
    """)


def test_from_the_graveyard_to_the_bottom() -> None:
    name = new(
        "Left Agent",
        "{2}, Put this card from your graveyard on the bottom of your library: You gain 2 life.",
    )
    play(f"""
      me graveyard: {name}
      activate {name}
      = me life 22
      = me graveyard none
      = me library 31
    """)


def test_only_twice_each_turn() -> None:
    """[CR 603.2h]"""
    name = new(
        "Left Winged",
        'Creatures you control have "Whenever this creature becomes the target of a spell or ability, reveal the top card of your '
        "library. If it's a land card, put it onto the battlefield. Otherwise, put it into your hand. This ability triggers only twice "
        'each turn."',
    )
    aim = new("Left Aim", "{0}: Target creature gains flying until end of turn.", "Artifact")
    play(f"""
      me: {name}; {aim}
      me library: Island; Shock; Hill Giant
      activate {aim} -> {name}
      activate {aim} -> {name}
      activate {aim} -> {name}
      = me count Island 5
      = me hand Shock
      = me top Hill Giant
    """)


def test_exiled_if_it_dies() -> None:
    name = new(
        "Left Annihilation",
        "~ deals 5 damage to target creature. Exile up to one target Equipment attached to that creature. If that creature would die this "
        "turn, exile it instead.",
        "Sorcery",
        mana_cost="{R}",
    )
    gear = new("Left Gear", "Equipped creature gets +1/+0.\nEquip {1}", "Artifact — Equipment")
    play(f"""
      me hand: {name}
      opp: Hill Giant; {gear} (on Hill Giant)
      cast {name} -> Hill Giant; {gear}
      = opp exile Hill Giant; {gear}
    """)


def test_any_that_came_from_a_graveyard() -> None:
    name = new(
        "Left Knight",
        "Whenever one or more other creatures you control enter, if one or more of them entered from a graveyard or was cast from a "
        "graveyard, put a +1/+1 counter on each creature you control.",
        power="1",
        toughness="1",
    )
    back = new(
        "Left Rise",
        "Return target creature card from your graveyard to the battlefield.",
        "Sorcery",
        mana_cost="{B}",
    )
    play(f"""
      me: {name}
      me hand: {back}; Memnite
      me graveyard: Hill Giant
      cast Memnite
      = {name} 1/1
      cast {back} -> Hill Giant
      = {name} 2/2
      = Hill Giant 4/4
    """)


def test_one_of_three_kinds() -> None:
    name = new(
        "Left Glories",
        "Search your library for a snow permanent card, a legendary card, or an Aura card, reveal it, put it into your hand, then shuffle. "
        "You gain 1 life for each {S} spent to cast this spell.",
        "Sorcery",
        mana_cost="{2}",
    )
    play(f"""
      me lands: Snow-Covered Island; Island
      me hand: {name}
      me library: Shock; Snow-Covered Forest
      cast {name} -> Snow-Covered Forest
      = me hand Snow-Covered Forest
      = me life 21
    """)


def test_for_each_player_who_mills() -> None:
    name = new(
        "Left Flayer",
        "Whenever a player mills one or more creature cards, you create a 1/1 black Goblin creature token.",
    )
    mill = new("Left Mill", "Each player mills two cards.", "Sorcery", mana_cost="{U}")
    play(f"""
      me: {name}
      me hand: {mill}
      me library: Hill Giant; Memnite
      opp library: Hill Giant; Island
      cast {mill}
      = me count Goblin 2
    """)


def test_from_your_hand_or_the_top() -> None:
    text = (
        "{0}: Reveal a card from your hand or the top card of your library. If you reveal a creature card this way, put it onto the "
        "battlefield."
    )
    name = new("Left Korvecdal", "You may look at the top card of your library any time.\n" + text)
    for card in ("Hill Giant", "Memnite"):
        play(f"""
          me: {name}
          me hand: Hill Giant
          me library: Memnite
          activate {name} -> {card}
          = me board {name}; {card}
        """)
    refused(text, "Artifact")


def test_not_cast_from_your_hand() -> None:
    name = new(
        "Left Adept",
        "Discard a card: You may cast a creature spell from your graveyard this turn. Activate only once each turn.\n"
        "Whenever a nontoken creature you control enters, if you didn't cast it from your hand, it gains haste until your next turn.",
    )
    play(f"""
      me: {name}
      me hand: Shock; Memnite; Island
      me graveyard: Hill Giant; Craw Wurm
      cast Memnite
      = Memnite lacks haste
      = me cant cast Hill Giant
      activate {name} -> Shock
      cast Hill Giant
      = Hill Giant has haste
      = me cant cast Craw Wurm
    """)


def test_with_a_mana_ability() -> None:
    name = new(
        "Left Key",
        "{1}, {T}, Sacrifice this artifact: Search your library for an artifact card with a mana ability or a basic land card, reveal it, "
        "put it into your hand, then shuffle.",
        "Artifact",
    )
    play(f"""
      me: {name}
      me library: Memnite; Sol Ring; Shock
      activate {name} -> Sol Ring
      = me hand Sol Ring
    """)


def test_fast_from_the_top() -> None:
    name = new(
        "Left Thunder",
        "You may look at the top card of your library any time.\nYou may cast creature spells with power 4 or greater from the top of your "
        "library. If you cast a creature spell this way, it gains haste until end of turn.",
    )
    play(f"""
      me: {name}
      me library: Craw Wurm; Hill Giant
      cast Craw Wurm
      = Craw Wurm has haste
      = me cant cast Hill Giant
    """)


def test_what_is_in_all_graveyards() -> None:
    name = new(
        "Left Call",
        'Create a 1/1 green Goblin creature token. It has "This token gets +1/+1 for each card named Shock in each graveyard."',
        "Sorcery",
        mana_cost="{G}",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock
      opp graveyard: 2 Shock
      cast {name}
      = Goblin 4/4
    """)


def test_all_that_were_revealed() -> None:
    name = new(
        "Left Mind",
        "{T}: Target player gains 1 life. Then that player reveals cards from the top of their library until they reveal two land cards, "
        "then puts those cards into their graveyard.",
    )
    play(f"""
      me: {name}
      opp library: Shock; Island; Hill Giant; Forest; Shock
      activate {name} -> opp
      = opp graveyard Shock; Island; Hill Giant; Forest
    """)
    find = new(
        "Left Trawl",
        "Reveal cards from the top of your library until you reveal two nonland cards. Put the nonland cards revealed this way into your "
        "hand, then put the rest of the revealed cards on the bottom of your library in any order.",
        "Sorcery",
        mana_cost="{U}",
    )
    play(f"""
      me hand: {find}
      me library: Island; Shock; Forest; Hill Giant; Memnite
      cast {find}
      = me hand Shock; Hill Giant
      = me top Memnite
    """)


@pytest.mark.parametrize(
    "text",
    [
        "Counter target spell unless its controller pays {1}. That player gains control of it.",
        "The player who has the most cards in hand gains control of ~.",
        "When you search your library this way, draw a card.",
        "Counter target spell. If that spell is countered this way, draw it.",
    ],
)
def test_what_stays_refused(text: str) -> None:
    refused(text, "Sorcery")
