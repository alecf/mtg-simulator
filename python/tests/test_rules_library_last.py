"""Cards between zones: other words for the same, and what one or two cards say.

What is expected here was written from the text and the rules, not from the definitions.
"""

from combat_texts import new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


def test_revealed_until_a_mountain() -> None:
    name = new(
        "Test Belcher",
        "{3}, {T}: Reveal cards from the top of your library until you reveal a land card. This artifact deals "
        "damage equal to the number of nonland cards revealed this way to any target. If the revealed land card "
        "was a Mountain, this artifact deals double that damage instead. Put the revealed cards on the bottom of "
        "your library in any order.",
        "Artifact",
    )
    for land, life in (("Forest", 18), ("Mountain", 16)):
        play(f"""
          me: {name}
          me library: Shock; Memnite; {land}
          activate {name} -> opp
          = opp life {life}
          = me library 33
          = me top Wastes
        """)


def test_the_defending_players_top_card() -> None:
    name = new(
        "Test Guide",
        "Haste\nWhenever this creature attacks, defending player reveals the top card of their library. If "
        "it's a land card, that player puts it into their hand.",
    )
    for top, hand in (("Forest", "Forest"), ("Shock", "none")):
        play(f"""
          me: {name}
          opp library: {top}
          attack {name}
          = opp hand {hand}
          = me hand none
        """)


def test_if_defending_player_has_more() -> None:
    """Only on a turn in which a creature like that attacked, whatever it is by then."""
    name = new(
        "Test Robber",
        "Haste\nWhenever this creature attacks, if defending player has more cards in hand than you, exile the "
        "top card of their library. During any turn you attacked with a Goblin, you may cast that card and you "
        "may spend mana as though it were mana of any color to cast that spell.",
    )
    goblin = new("Test Goblin", "Haste", "Creature — Goblin")
    play(f"""
      me: {name}; {goblin}
      opp hand: Forest
      opp library: Memnite
      attack {name}
      = opp exile Memnite
      = me cant cast Memnite
    """)
    play(f"""
      me: {name}; {goblin}
      opp hand: Forest
      opp library: Memnite
      attack {name}; {goblin}
      cast Memnite
      = me board has Memnite
    """)
    play(f"""
      me: {name}
      opp library: Memnite
      attack {name}
      = opp exile none
    """)


def test_the_first_spell_of_the_game() -> None:
    name = new(
        "Test Tale",
        "If this spell is the first spell you've cast this game, you may cast it without paying its mana "
        "cost.\nLook at the top five cards of your library. You may reveal a creature or land card from among "
        "them and put it into your hand. Put the rest on the bottom of your library in a random order.",
        "Instant",
        mana_cost="{1}{G}",
    )
    play(f"""
      me lands: none
      me hand: {name}; Memnite
      me library: Shock; Hill Giant
      = me can cast {name}
      cast {name} -> Hill Giant
      = me hand Memnite; Hill Giant
    """)
    play(f"""
      me lands: none
      me hand: {name}; Memnite
      cast Memnite
      = me cant cast {name}
    """)
    play(f"""
      me lands: none
      me hand: {name}
      opp hand: Memnite
      start: opp main
      opp cast Memnite
      = me can cast {name}
    """)


def test_all_but_some_and_both_there() -> None:
    name = new(
        "Test Breakthrough",
        "Draw four cards, then choose X cards in your hand and discard the rest.",
        "Sorcery",
        mana_cost="{X}{U}",
    )
    play(f"""
      me hand: {name}; Shock
      me library: Forest; Island; Memnite; Hill Giant
      cast {name} -> 1; Memnite
      = me hand Memnite
      = me graveyard Shock; Forest; Island; Hill Giant; {name}
    """)
    name = new(
        "Test Cache",
        "Draw three cards, then put two cards from your hand both on top of your library or both on the bottom "
        "of your library.",
        "Sorcery",
    )
    for said, top, size in (("mode 1", "Forest", 32), ("mode 2", "Wastes", 32)):
        play(f"""
          me hand: {name}
          me library: Forest; Shock; Memnite
          cast {name} -> Shock; Forest; {said}
          = me hand Memnite
          = me top {top}
          = me library {size}
        """)


def test_the_countered_spell_goes_under() -> None:
    """[CR 614.15, 701.6a]"""
    name = new(
        "Test Hinder",
        "Counter target spell. If that spell is countered this way, put that card on your choice of the top or "
        "bottom of its owner's library instead of into that player's graveyard.",
        "Instant",
    )
    for said, top in (("yes", "Memnite"), ("no", "Wastes")):
        play(f"""
          start: opp main
          me hand: {name}
          opp hand: Memnite
          opp cast Memnite ...
          cast {name} -> Memnite; {said}
          = opp top {top}
          = opp library 31
          = opp graveyard none
          = opp board none
        """)


def test_out_of_an_opponents_graveyard() -> None:
    name = new(
        "Test Lord",
        "{X}{B}: Put target artifact or creature card with mana value X from an opponent's graveyard onto the "
        "battlefield tapped under your control. Then that player mills X cards.",
    )
    play(f"""
      me: {name}
      me graveyard: Hill Giant
      opp graveyard: Hill Giant; Shock; Memnite
      = activate {name} targets Memnite
      activate {name} -> 4; Hill Giant
      = me board Hill Giant; {name}
      = me graveyard Hill Giant
      = opp library 26
      = me library 30
    """)


def test_this_card_and_another() -> None:
    """[CR 113.6m]"""
    name = new(
        "Test Slime",
        "{1}{B}: Return this card and up to one other target creature card from your graveyard to the "
        "battlefield. Activate only as a sorcery.",
    )
    play(f"""
      me graveyard: {name}; Memnite; Shock
      = activate {name} targets Memnite
      activate {name} -> Memnite
      = me board {name}; Memnite
      = me graveyard Shock
    """)
    play(f"""
      me graveyard: {name}
      activate {name}
      = me board {name}
    """)
    play(f"""
      me: {name}
      me graveyard: Memnite
      = me cant activate {name}
    """)


def test_becomes_plotted() -> None:
    """[CR 702.170c, 702.170d] Not on the turn in which it did."""
    name = new(
        "Test Joins",
        "When this creature enters, you may exile a nonland card with mana value 3 or less from your hand. If "
        "you do, it becomes plotted.",
        mana_cost="{1}",
    )
    play(f"""
      me lands: 4 Wastes
      me hand: {name}; Memnite; Hill Giant
      cast {name} -> yes; Memnite
      = me exile Memnite
      = me cant cast Memnite
      to opp main
      to my main
      cast Memnite
      = me board has Memnite
    """)


def test_if_they_cannot_and_again() -> None:
    name = new(
        "Test Despair",
        "Target opponent sacrifices a creature of their choice. If they can't, they lose 2 life and you draw a "
        "card. Then repeat this process for an enchantment and a planeswalker.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      opp: Memnite; Sol Ring
      cast {name} -> opp
      = opp board Sol Ring
      = opp life 16
      = me hand 2 Wastes
    """)


def test_a_lesser_one() -> None:
    name = new(
        "Test Crucible",
        "At the beginning of your end step, you may sacrifice another creature. If you do, reveal cards from the "
        "top of your library until you reveal a nonlegendary creature card with lesser mana value, put it onto "
        "the battlefield, then put the rest on the bottom of your library in a random order.",
    )
    play(f"""
      me: {name}; Hill Giant
      me library: Shock; Hill Giant; Memnite
      to end -> yes
      = me board {name}; Memnite
      = me library 32
    """)
    play(f"""
      me: {name}; Hill Giant
      me library: Shock; Hill Giant; Memnite
      to end -> no
      = me board {name}; Hill Giant
      = me top Shock
    """)


def test_the_whole_hand() -> None:
    name = new(
        "Test Bond",
        "At the beginning of your end step, you may reveal your hand and put all land cards from it onto the "
        "battlefield. If you do, discard your hand.",
        "Enchantment",
    )
    for said, lands, hand in (("yes", 2, "none"), ("no", 0, "2 Wastes; Shock")):
        play(f"""
          me: {name}
          me hand: 2 Wastes; Shock
          to end -> {said}
          = me count Wastes {lands}
          = me hand {hand}
        """)


def test_as_many_as_were_discarded() -> None:
    """[CR 603.12]"""
    name = new(
        "Test Faun",
        "When this creature enters, you may discard one or more land cards. When you do, return up to that many "
        "target nonland permanent cards from your graveyard to your hand.",
    )
    play(f"""
      me hand: {name}; 2 Wastes; Shock
      me graveyard: Memnite; Hill Giant; Sol Ring; Shock
      cast {name} -> Wastes; Wastes; Memnite; Sol Ring
      = me hand Shock; Memnite; Sol Ring
      = me graveyard 2 Wastes; Hill Giant; Shock
    """)
    play(f"""
      me hand: {name}; Shock
      me graveyard: Memnite
      cast {name}
      = me hand Shock
      = me graveyard Memnite
    """)


def test_entered_from_the_library() -> None:
    name = new(
        "Test Lost",
        "When this creature enters, draw a card. If it entered from your library or was cast from your library, "
        "draw two cards instead.",
        mana_cost="{1}",
    )
    finds = new(
        "Test Finder",
        "Search your library for a creature card, put it onto the battlefield, then shuffle.",
        "Sorcery",
    )
    play(f"""
      me hand: {finds}
      me library: {name}
      cast {finds} -> {name}
      = me hand 2 Wastes
    """)
    play(f"""
      me hand: {name}
      cast {name}
      = me hand Wastes
    """)


def test_up_to_the_player_with_most() -> None:
    name = new(
        "Test Tales",
        "Each player with fewer cards in hand than the player with the most cards in hand draws cards equal to "
        "the difference.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}; Shock
      opp hand: 4 Forest
      cast {name}
      = me hand Shock; 3 Wastes
      = opp hand 4 Forest
    """)


def test_now_or_at_the_end() -> None:
    name = new(
        "Test Protector",
        "{T}: Exile another target creature you control. You may return that card to the battlefield under its "
        "owner's control. If you don't, at the beginning of the next end step, return that card to the "
        "battlefield under its owner's control with a vigilance counter and a lifelink counter on it.",
    )
    play(f"""
      me: {name}; Memnite
      activate {name} -> Memnite; yes
      = me board {name}; Memnite
      to end
      = Memnite lacks lifelink
    """)
    play(f"""
      me: {name}; Memnite
      activate {name} -> Memnite; no
      = me exile Memnite
      to end
      = Memnite has vigilance
      = Memnite has lifelink
    """)


def test_as_many_as_were_shuffled_in() -> None:
    name = new(
        "Test Spiral",
        "Shuffle all cards from your graveyard into your library. Target player mills that many cards.",
        "Instant",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock; Memnite; Forest
      cast {name} -> opp
      = me library 33
      = me graveyard {name}
      = opp library 27
    """)


def test_an_aura_with_another_name() -> None:
    name = new(
        "Test Misfortunes",
        "Enchant player\nAt the beginning of your upkeep, you may search your library for an Aura card that "
        "doesn't have the same name as an Aura attached to enchanted player, put it onto the battlefield "
        "attached to that player, then shuffle.",
        "Enchantment — Aura",
    )
    other = new("Test Hex", "Enchant player", "Enchantment — Aura")
    play(f"""
      start: opp main
      me: {name} (on opp)
      me library: {name}; {other}
      to my upkeep -> yes; {other}
      = me board {name}; {other}
      = me library 31
    """)


def test_one_kind_after_the_other() -> None:
    name = new(
        "Test Seeker",
        "Look at the top four cards of your library. You may reveal a Goblin card, an artifact card, and/or a "
        "Giant card from among them and put them into your hand. Put the rest on the bottom of your library in a "
        "random order.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Hill Giant; Hill Giant; Memnite; Shock
      cast {name} -> Memnite; Hill Giant
      = me hand Memnite; Hill Giant
      = me library 32
      = me top Wastes
    """)


def test_what_stays_refused() -> None:
    for text in (
        # Not how many spells there were by the time it resolves.
        "If this spell is the first spell you've cast this game, you gain 2 life.",
        # Which graveyard, if it wasn't an opponent's.
        "Exile target card from a graveyard. That player mills X cards.",
        "Create a token that's a copy of target creature. It becomes plotted.",
    ):
        refused(text, "Sorcery")


def test_who_draws_for_what_was_taken_off() -> None:
    """ "If you do, draw a card" is about who did it, not about whose card it was."""
    name = new(
        "Marked Bear",
        "Whenever this creature deals combat damage to a player, you may remove a hit counter from a card that player "
        "owns in exile. If you do, draw a card.\n{1}: Exile target card from a graveyard. Put a hit counter on it.",
        "Creature — Bear",
    )
    play(f"""
      me: {name}
      opp graveyard: Shock
      activate {name} -> Shock
      attack {name} -> Shock
      = me hand Wastes
      = opp library 30
      = opp exile Shock
    """)


def test_what_is_about_both() -> None:
    refused("{1}: You gain 2 life and draw a card if you control an artifact.", "Artifact")
    refused("{1}: Draw a card if you control an artifact and you gain 2 life.", "Artifact")
    refused("Exile target creature. Create a token that's a copy of it.", "Sorcery")


def test_only_you_draw_for_what_you_discarded() -> None:
    """Fanatic of the Harrowing."""
    name = new(
        "Test Fanatic",
        "When this creature enters, each player discards a card. If you discarded a card this way, draw a "
        "card.",
        mana_cost="{1}",
    )
    play(f"""
      me lands: 1 Wastes
      me hand: {name}; Shock
      me library: Opt
      opp hand: Shock
      cast {name}
      = me hand Opt
      = opp graveyard Shock
      = opp hand none
    """)


def test_attached_to_what_was_just_put_there() -> None:
    """Deathrender and Shifting Shadow: the creature is another object by then. [CR 400.7]"""
    name = new(
        "Test Render",
        "Equipped creature gets +2/+2.\nWhenever equipped creature dies, you may put a creature card from your "
        "hand onto the battlefield and attach this Equipment to it.\nEquip {2}",
        "Artifact — Equipment",
    )
    play(f"""
      me: {name}; Memnite
      me hand: Hill Giant; Lightning Bolt
      activate {name} -> Memnite
      = Memnite 3/3
      cast Lightning Bolt -> Memnite; yes
      = Hill Giant 5/5
    """)
    name = new(
        "Test Shadow",
        'Enchant creature\nEnchanted creature has haste and "At the beginning of your upkeep, destroy this '
        "creature. Reveal cards from the top of your library until you reveal a creature card. Put that card "
        "onto the battlefield and attach Test Shadow to it, then put all other cards revealed this way on the "
        'bottom of your library in a random order."',
        "Enchantment — Aura",
        mana_cost="{R}",
    )
    play(f"""
      me: Memnite
      me hand: {name}
      me library: Wastes; Shock; Grizzly Bears; Opt
      cast {name} -> Memnite
      to my upkeep
      = me graveyard Memnite
      = me board has Grizzly Bears; {name}
      = me top Opt
    """)
