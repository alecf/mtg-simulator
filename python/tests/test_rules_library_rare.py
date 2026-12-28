"""What was put into a graveyard this way, and what few cards say about several players at once.

What is expected here was written from the text and the rules, not from the definitions.
"""

from combat_texts import meaning, new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Put into a graveyard this way ----


def test_for_each_that_fell_its_controller() -> None:
    """[CR 608.2h, 701.8a] An indestructible one stays, and who controlled the others counts."""
    name = new(
        "Test Terastodon",
        "When ~ enters, you may destroy up to three target noncreature permanents. For each "
        "permanent put into a graveyard this way, its controller creates a 3/3 green Giant "
        "creature token.",
    )
    play(f"""
      me hand: {name}
      opp: Sol Ring; Darksteel Ingot
      cast {name} -> Sol Ring; Darksteel Ingot; Forest
      = opp graveyard Sol Ring
      = opp count Giant 1
      = me count Giant 1
    """)


def test_one_of_those_that_fell() -> None:
    name = new(
        "Test Selection",
        "Destroy all creatures, then return a creature card put into a graveyard this way to the "
        "battlefield under your control. It's a black Zombie in addition to its other colors and "
        "types.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me: Runeclaw Bear
      me graveyard: Hill Giant
      opp: Grizzly Bears; Darksteel Myr
      cast {name} -> Grizzly Bears
      = me board has Grizzly Bears
      = Grizzly Bears is Zombie
      = Grizzly Bears is black
      = Grizzly Bears is green
      = me graveyard Runeclaw Bear; Hill Giant; {name}
      = opp board has Darksteel Myr
    """)


def test_only_a_card_comes_back() -> None:
    """[CR 111.1] A token is no creature card."""
    name = new(
        "Test Wrong Way",
        "Destroy target creature. If a creature card is put into a graveyard this way, return it to "
        "the battlefield under your control. Sacrifice it at the beginning of your next end step.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      opp: Grizzly Bears
      cast {name} -> Grizzly Bears
      = me board has Grizzly Bears
      to my end
      = me board lacks Grizzly Bears
      = opp graveyard Grizzly Bears
    """)
    play(f"""
      me hand: {name}; Raise the Alarm
      cast Raise the Alarm
      cast {name} -> Soldier
      = me count Soldier 1
    """)


def test_milled_as_a_creature() -> None:
    name = new(
        "Test Dread",
        "Each player mills X cards. For each creature card put into a graveyard this way, you "
        "create a tapped 2/2 black Zombie creature token.",
        "Sorcery",
        mana_cost="{X}{B}",
    )
    play(f"""
      me hand: {name}
      me graveyard: Hill Giant
      me library: Runeclaw Bear; Shock
      opp library: Grizzly Bears; Memnite; Memnite
      cast {name} -> 2
      = me count Zombie 3
      = Zombie tapped
    """)


def test_as_many_as_there_were_then() -> None:
    """[CR 603.7c, 608.2h] What is counted is settled as the spell resolves."""
    name = new(
        "Test Song",
        "Mill two cards. Whenever a creature attacks this turn, it gets +1/+0 until end of turn for "
        "each creature card put into your graveyard this way.",
        "Sorcery",
    )
    play(f"""
      me: Hill Giant; Tormod's Crypt
      me hand: {name}
      me library: Runeclaw Bear; Memnite
      cast {name}
      activate Tormod's Crypt -> me
      attack Hill Giant
      = opp life 15
    """)


def test_another_than_the_one_given_up() -> None:
    name = new(
        "Test Rise",
        "Each player sacrifices a creature of their choice. If you sacrificed a creature this way, "
        "you may return another permanent card from your graveyard to the battlefield.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me: Runeclaw Bear
      opp: Grizzly Bears
      me graveyard: Hill Giant; Shock
      cast {name} -> Hill Giant
      = me board has Hill Giant
      = me graveyard Runeclaw Bear; Shock; {name}
    """)
    play(f"""
      me hand: {name}
      opp: Grizzly Bears
      me graveyard: Hill Giant
      cast {name}
      = opp graveyard Grizzly Bears
      = me graveyard Hill Giant; {name}
    """)


def test_those_that_were_there_before() -> None:
    name = new(
        "Test Bringer",
        "Each player sacrifices all creatures they control. Then each player returns all creature "
        "cards from their graveyard that weren't put there this way to the battlefield.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me: Runeclaw Bear
      me graveyard: Hill Giant
      opp: Grizzly Bears
      opp graveyard: Memnite
      cast {name}
      = me board has Hill Giant
      = me board lacks Runeclaw Bear
      = opp board has Memnite
      = opp board lacks Grizzly Bears
      = me graveyard Runeclaw Bear; {name}
      = opp graveyard Grizzly Bears
    """)


# ---- Several players ----


def test_each_of_the_targets_for_itself() -> None:
    name = new(
        "Test Monument",
        "Any number of target players each mill cards equal to the number of cards in their "
        "graveyard and lose 1 life.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock
      opp graveyard: Shock; Memnite
      cast {name} -> me; opp
      = me library 29
      = opp library 28
      = me life 19
      = opp life 19
    """)
    play(f"""
      me hand: {name}
      opp graveyard: Shock; Memnite
      cast {name} -> opp
      = opp library 28
      = me life 20
    """)


def test_they_may_have_a_new_hand() -> None:
    """[CR 101.4]"""
    name = new(
        "Test Snort",
        "Each player may discard their hand and draw two cards. Then ~ deals 5 damage to each "
        "opponent who discarded their hand this way.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}; Shock
      opp hand: Memnite; Shock; Forest
      cast {name} -> yes; yes
      = opp life 15
      = me life 20
      = me hand 2 Wastes
      = opp hand 2 Wastes
    """)
    play(f"""
      me hand: {name}; Shock
      opp hand: Memnite; Shock; Forest
      cast {name} -> yes; no
      = opp life 20
      = opp hand Memnite; Shock; Forest
    """)


def test_who_drew_so_many() -> None:
    name = new(
        "Test Share",
        "At the beginning of each end step, draw a card for each opponent who drew two or more "
        "cards this turn.",
    )
    play(f"""
      me: {name}
      opp hand: Quick Study
      opp cast Quick Study
      to my end
      = me library 29
    """)
    play(f"""
      me: {name}
      opp hand: Opt
      opp cast Opt
      to my end
      = me library 30
    """)


def test_more_than_everybody_else() -> None:
    name = new(
        "Test Angels",
        "Flying\nWhenever ~ deals combat damage to a player, draw a card if that player has more "
        "cards in hand than each other player.",
    )
    for mine, drawn in ((1, 29), (2, 30)):
        play(f"""
          me: {name}
          me hand: {mine} Wastes
          opp hand: 2 Wastes
          attack {name}
          = me library {drawn}
        """)


def test_one_from_each_graveyard() -> None:
    name = new(
        "Test Esper",
        "Exile an instant or sorcery card from each graveyard. You may cast any number of spells "
        "from among cards exiled this way without paying their mana costs. Then each player who "
        "owns a spell you cast this way loses life equal to its mana value.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me graveyard: Shock; Memnite
      opp graveyard: Murder; Memnite
      opp: Grizzly Bears
      cast {name} -> Shock; Murder; Murder; Grizzly Bears
      = opp life 17
      = me life 20
      = me exile Shock
      = opp graveyard Murder; Memnite; Grizzly Bears
    """)


# ---- What can't be cast ----


def test_not_one_of_that_name() -> None:
    """[CR 101.2, 400.7] The creature is in a hand by then, and its name is still known."""
    name = new(
        "Test Mage",
        "When ~ enters, return target creature an opponent controls to its owner's hand. That "
        "creature's owner can't cast spells with the same name as that creature until your next "
        "turn.",
    )
    play(f"""
      me hand: {name}
      opp: Memnite
      opp hand: Grizzly Bears
      cast {name} -> Memnite
      to opp main
      = opp cant cast Memnite
      = opp can cast Grizzly Bears
      to my main
      to opp main
      = opp can cast Memnite
    """)


def test_nothing_more_this_turn() -> None:
    name = new("Test Chant", "Target player can't cast creature spells this turn.", "Instant")
    play(f"""
      me hand: {name}; Memnite; Shock
      cast {name} -> me
      = me cant cast Memnite
      = me can cast Shock
    """)


# ---- What the event was about ----


def test_a_lesser_one() -> None:
    """[CR 202.3, 608.2h]"""
    name = new(
        "Test Savior",
        "Whenever ~ or another creature you control dies, return another target creature card with "
        "lesser mana value from your graveyard to the battlefield.",
    )
    play(f"""
      me: {name}; Hill Giant
      me graveyard: Runeclaw Bear; Air Elemental
      me hand: Murder
      cast Murder -> Hill Giant; Runeclaw Bear
      = me board has Runeclaw Bear
      = me graveyard Murder; Hill Giant; Air Elemental
    """)


def test_what_was_put_there_this_turn() -> None:
    name = new(
        "Test Captain",
        "At the beginning of your end step, choose target artifact or creature card in an "
        "opponent's graveyard that was put there from their library this turn. Put it onto the "
        "battlefield under your control.",
    )
    mill = new("Test Mill", "Target player mills a card.", "Sorcery")
    play(f"""
      me: {name}
      me hand: {mill}
      opp library: Memnite
      opp graveyard: Hill Giant
      cast {mill} -> opp
      to my end
      = me board has Memnite
      = opp graveyard Hill Giant
    """)


def test_many_until_it_leaves() -> None:
    """[CR 610.3]"""
    name = new(
        "Test Ward",
        "When ~ enters, exile any number of other nonland permanents you control until ~ leaves the "
        "battlefield. Create a 1/1 white Soldier creature token for each permanent exiled this way.",
    )
    play(f"""
      me: Memnite; Hill Giant; Runeclaw Bear
      me hand: {name}; Murder
      cast {name} -> Memnite; Hill Giant
      = me exile Memnite; Hill Giant
      = me count Soldier 2
      cast Murder -> {name}
      = me exile none
      = me board has Hill Giant
    """)


# ---- One card, there or elsewhere ----


def test_cast_or_put_elsewhere() -> None:
    name = new(
        "Test Path",
        "At the beginning of your upkeep, reveal the top card of your library. If it's a creature "
        "card that shares a creature type with a creature you control, you may cast it without "
        "paying its mana cost. If you don't cast it, put it on the bottom of your library.",
        "Enchantment",
    )
    play(f"""
      start: opp main
      me: {name}; Runeclaw Bear
      me library: Grizzly Bears
      to my main -> Grizzly Bears
      = me board has Grizzly Bears
    """)
    play(f"""
      start: opp main
      me: {name}; Hill Giant
      me library: Grizzly Bears; Shock
      to my main
      = me board lacks Grizzly Bears
      = me hand Shock
    """)


def test_exiled_and_the_rest_away() -> None:
    name = new(
        "Test Technique",
        "Shuffle your library, then reveal cards from the top of it until you reveal a nonland "
        "card. Exile that card and put the rest on the bottom of your library in a random order. "
        "You may cast the exiled card without paying its mana cost.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Memnite
      cast {name} -> Memnite
      = me board has Memnite
      = me library 30
    """)


def test_still_exiled_at_the_end() -> None:
    name = new(
        "Test Glimpse",
        "Exile the top two cards of your library. You may play those cards this turn. At the "
        "beginning of the next end step, if any of those cards remain exiled, put them into your "
        "graveyard, then create a 0/1 colorless Spirit creature token for each card put into "
        'your graveyard this way. Those tokens have "Sacrifice this token: Add {C}."',
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Memnite; Shock
      cast {name}
      cast Memnite
      to my end
      = me exile none
      = me graveyard Shock; {name}
      = me count Spirit 1
    """)


def test_put_onto_the_battlefield_from_the_library() -> None:
    """A card that was milled is followed from there. [CR 400.7]"""
    name = new(
        "Test Disa",
        "Whenever a Bear permanent card is put into your graveyard from anywhere other than the "
        "battlefield, put it onto the battlefield.",
    )
    mill = new("Test Mill Two", "Mill two cards.", "Sorcery")
    play(f"""
      me: {name}
      me hand: {mill}
      me library: Runeclaw Bear; Hill Giant
      cast {mill}
      = me board has Runeclaw Bear
      = me graveyard Hill Giant; {mill}
    """)


# ---- What stays refused ----


def test_what_is_not_clear() -> None:
    # Which of them is another one?
    refused(
        "Return another target creature card with lesser mana value from your graveyard to the "
        "battlefield.",
        "Sorcery",
    )
    # "It" is a creature, not the card.
    refused("Mill a card. For each creature card put into a graveyard this way, tap it.", "Sorcery")
    ron = meaning(
        "{T}: Any number of target players each lose 2 life and sacrifice a creature of their choice."
    )
    assert "Sacrifice(who: You" not in ron


def test_you_draw_for_what_was_dealt_to_them() -> None:
    """[CR 121.1] The opponent is only named to say how many cards."""
    name = new(
        "Test Knoll",
        "When ~ enters, you may discard your hand and draw cards equal to the damage dealt to "
        "target opponent this turn.",
    )
    play(f"""
      me hand: {name}; Lightning Bolt; Memnite
      me library: Hill Giant; Grizzly Bears; Runeclaw Bear; Sol Ring
      cast Lightning Bolt -> opp
      cast {name} -> opp; yes
      = me hand Hill Giant; Grizzly Bears; Runeclaw Bear
      = me graveyard has Memnite
      = opp hand none
    """)
