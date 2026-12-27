"""Cards between zones: what only a few cards say.

What is expected here was written from the text and the rules, not from the definitions.
"""

from combat_texts import new, refused

from mtg_playtest import script


def play(lines: str) -> None:
    """One game in the language of the cards' tests."""
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


def test_a_spell_or_a_creature() -> None:
    """[CR 115.1, 601.2c] A noncreature permanent is neither."""
    name = new("Test Away", "Return target spell or creature to its owner's hand.", "Instant")
    play(f"""
      me hand: {name}
      opp: Hill Giant; Sol Ring
      = cast {name} targets Hill Giant
      cast {name} -> Hill Giant
      = opp hand Hill Giant
    """)
    play(f"""
      start: opp main
      me hand: {name}
      opp hand: Sol Ring
      opp cast Sol Ring ...
      cast {name} -> Sol Ring
      = opp hand Sol Ring
      = opp board none
    """)


def test_its_owner_puts_it() -> None:
    """[CR 701.24]"""
    name = new(
        "Test Swat",
        "The owner of target spell or creature puts it on their choice of the top or bottom of their "
        "library.",
        "Instant",
    )
    for said, top in (("yes", "Hill Giant"), ("no", "Wastes")):
        play(f"""
          me hand: {name}
          opp: Hill Giant
          cast {name} -> Hill Giant; {said}
          = opp library 31
          = opp top {top}
        """)


def test_what_was_exiled() -> None:
    """[CR 608.2h]"""
    name = new(
        "Test Ruse",
        "Exile target creature you control, then return that card to the battlefield under its owner's "
        "control. If a Bear was exiled this way, draw a card.",
        "Instant",
    )
    for creature, left in (("Runeclaw Bear", 29), ("Hill Giant", 30)):
        play(f"""
          me hand: {name}
          me: {creature}
          cast {name} -> {creature}
          = me board has {creature}
          = me library {left}
        """)


def test_the_old_hand_can_be_played() -> None:
    name = new(
        "Test Hex",
        "Exile all the cards from your hand, then draw that many cards. Until the end of your next "
        "turn, you may play cards exiled this way.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}; Memnite; Shock
      cast {name}
      = me hand 2 Wastes
      = me exile Memnite; Shock
      cast Memnite
      = me board has Memnite
      to opp main
      to my main
      cast Shock -> opp
      = opp life 18
    """)


def test_from_the_hand_onto_the_battlefield() -> None:
    name = new(
        "Test Retreat",
        "{1}{G}, Return a tapped creature you control to its owner's hand: Put this card from your "
        "hand onto the battlefield. Activate only as a sorcery.",
    )
    play(f"""
      me hand: {name}
      me: Hill Giant (tapped)
      activate {name}
      = me board has {name}
      = me hand Hill Giant
    """)
    play(f"""
      me hand: {name}
      me: Hill Giant
      = me cant activate {name}
    """)


def test_one_of_the_discarded() -> None:
    name = new(
        "Test Theorist",
        "Whenever you discard one or more nonland cards, you may exile one of them from your "
        "graveyard. If you do, you may cast it this turn.\n{T}: Discard two cards.",
    )
    play(f"""
      me: {name}
      me hand: Shock; Memnite
      activate {name} -> Shock
      = me exile Shock
      = me graveyard Memnite
      = me cant cast Memnite
      cast Shock -> opp
      = opp life 18
    """)


def test_for_each_that_was_discarded() -> None:
    name = new(
        "Test Howler",
        "Whenever you discard one or more cards, target creature gets +2/+0 until end of turn for each "
        "card discarded this way.\n{T}: Discard two cards.",
    )
    play(f"""
      me: {name}
      me hand: Shock; Memnite; Island
      activate {name} -> Shock; Memnite; {name}
      = {name} 6/2
    """)


def test_a_basic_land_or_another() -> None:
    name = new(
        "Test Wanderings",
        "Search your library for a basic land card or Bear card, put it onto the battlefield tapped, "
        "then shuffle.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Runeclaw Bear; Hill Giant
      cast {name} -> Runeclaw Bear
      = Runeclaw Bear tapped
    """)
    play(f"""
      me hand: {name}
      me library: Runeclaw Bear; Island; Hill Giant
      cast {name} -> Island
      = me library 32
    """)


def test_until_there_are_two() -> None:
    """[CR 701.20a]"""
    name = new(
        "Test Seeker",
        "{T}: Reveal cards from the top of your library until you reveal two land cards. Put those land "
        "cards onto the battlefield tapped and the rest on the bottom of your library in a random order.",
    )
    play(f"""
      me: {name}
      me library: Memnite; Island; Shock; Swamp; Forest
      activate {name}
      = me count Swamp 5
      = me count Island 5
      = me top Forest
      = me library 33
    """)


def test_as_many_as_were_exiled() -> None:
    """Tokens count as well, and with none nothing is revealed."""
    name = new(
        "Test Polymorph",
        "Exile all creatures you control, then reveal cards from the top of your library until you reveal "
        "that many creature cards. Put all creature cards revealed this way onto the battlefield, then "
        "shuffle the rest of the revealed cards into your library.",
        "Sorcery",
    )
    maker = new("Test Maker", "{T}: Create a 1/1 white Soldier creature token.", "Artifact")
    play(f"""
      me hand: {name}
      me: {maker}; Hill Giant
      me library: Shock; Memnite; Island; Grizzly Bears; Colossal Dreadmaw
      activate {maker}
      cast {name}
      = me exile Hill Giant
      = me board has Memnite; Grizzly Bears
      = me library 33
    """)
    play(f"""
      me hand: {name}
      me library: Memnite
      cast {name}
      = me library 31
    """)


def test_each_reveals_so_many() -> None:
    name = new(
        "Test Grind",
        "Each opponent reveals cards from the top of their library until they reveal X land cards, then "
        "puts all cards revealed this way into their graveyard. X can't be 0.",
        "Sorcery",
        mana_cost="{X}",
    )
    play(f"""
      me hand: {name}
      opp library: Shock; Island; Memnite; Swamp; Forest
      cast {name} -> 2
      = opp graveyard Shock; Island; Memnite; Swamp
      = opp top Forest
    """)


def test_any_number_of_those() -> None:
    """What wasn't chosen goes with the others."""
    name = new(
        "Test Awakener",
        "{T}: Reveal cards from the top of your library until you reveal two creature cards. Put any number "
        "of those creature cards onto the battlefield, then put the rest of the revealed cards on the "
        "bottom of your library in a random order.",
        "Artifact",
    )
    play(f"""
      me: {name}
      me library: Shock; Memnite; Hill Giant; Forest
      activate {name} -> Memnite
      = me board has Memnite
      = me top Forest
      = me library 33
    """)


def test_out_of_the_graveyard() -> None:
    """[CR 113.6m] It works only there."""
    name = new(
        "Test Counsel",
        "Draw a card.\nWhenever you scry, if you control an Island, you may exile this card from your "
        "graveyard. If you do, draw a card.",
        "Instant",
    )
    eye = new("Test Eye", "{T}: Scry 1.", "Artifact")
    play(f"""
      me: {eye}; Island
      me graveyard: {name}
      activate {eye}
      = me exile {name}
      = me library 29
    """)
    play(f"""
      me: {eye}
      me lands: 9 Plains
      me graveyard: {name}
      activate {eye}
      = me graveyard {name}
      = me library 30
    """)


def test_as_it_is_milled() -> None:
    name = new(
        "Test Blessing",
        "Draw a card.\nWhen this card is put into your graveyard from your library, shuffle your graveyard "
        "into your library.",
        "Instant",
    )
    mill = new("Test Mill", "{T}: Mill a card.", "Artifact")
    play(f"""
      me: {mill}
      me graveyard: Shock
      me library: {name}
      activate {mill}
      = me graveyard none
      = me library 32
    """)
    play(f"""
      me hand: {name}
      me graveyard: Shock
      cast {name}
      = me graveyard Shock; {name}
    """)


def test_cast_what_was_milled() -> None:
    """[CR 601.3]"""
    name = new(
        "Test Shooter",
        "Once during each of your turns, you may cast a spell from among cards in your graveyard that were "
        "milled this turn.\n{T}: Each player mills a card.",
        "Artifact",
    )
    play(f"""
      me: {name}
      me graveyard: Shock
      me library: Memnite
      = me cant cast Shock
      activate {name}
      = me cant cast Shock
      cast Memnite
      = me board has Memnite
    """)


def test_what_went_there_this_turn() -> None:
    name = new(
        "Test Reward",
        "Return to the battlefield all permanent cards in your graveyard that were put there from the "
        "battlefield this turn.",
        "Instant",
    )
    play(f"""
      me: Memnite; Hill Giant
      me hand: {name}; Shock
      me graveyard: Grizzly Bears
      cast Shock -> Memnite
      cast {name}
      = me board has Memnite
      = me graveyard Grizzly Bears; Shock; {name}
    """)


def test_if_comes_last() -> None:
    """[CR 608.2c]"""
    name = new(
        "Test Aria",
        "{T}: Draw a card if you control an Island. Then you gain 3 life if your life total is 5 or less.",
        "Artifact",
    )
    play(f"""
      me: {name}; Island
      activate {name}
      = me library 29
      = me life 20
    """)
    play(f"""
      me: {name}
      me lands: 9 Plains
      me life: 5
      activate {name}
      = me library 30
      = me life 8
    """)
    refused("{T}: ~ gains trample if it's red, and gains vigilance if it's white.")


def test_may_or_otherwise() -> None:
    """Whoever could and doesn't is in the other case as well."""
    name = new(
        "Test Reshaper",
        "{T}: Reveal the top card of your library. You may put that card onto the battlefield if it's a "
        "permanent card with mana value 3 or less. Otherwise, put that card into your hand.",
        "Artifact",
    )
    for top, said, where in (
        ("Memnite", "yes", "board has"),
        ("Memnite", "no", "hand"),
        ("Hill Giant", "", "hand"),
    ):
        play(f"""
          me: {name}
          me library: {top}
          activate {name} {"-> " + said if said else ""}
          = me {where} {top}
          = me library 30
        """)


def test_each_player_may_search() -> None:
    """[CR 101.4] Only those who searched shuffle, and what they found enters at once."""
    name = new(
        "Test Benefactor",
        "Each player may search their library for a creature card and put it onto the battlefield. Then "
        "each player who searched their library this way shuffles.",
        "Sorcery",
    )
    play(f"""
      me hand: {name}
      me library: Hill Giant
      opp library: Memnite; Shock
      cast {name} -> yes; no; Hill Giant
      = me board has Hill Giant
      = opp board none
      = opp top Memnite
    """)
    play(f"""
      me hand: {name}
      me library: Hill Giant
      opp library: Memnite; Shock
      cast {name} -> no; yes; Memnite
      = me library 31
      = opp board Memnite
    """)


def test_two_piles_one_hidden() -> None:
    """[CR 700.3] The other player sees only the pile that is face up."""
    name = new(
        "Test Riddles",
        "Look at the top four cards of your library and separate them into a face-down pile and a face-up "
        "pile. An opponent chooses one of the piles. Put that pile into your hand and the other into your "
        "graveyard.",
        "Sorcery",
    )
    for said, hand, graveyard in (
        ("mode 1", "Shock; Memnite", f"Island; Hill Giant; {name}"),
        ("mode 2", "Island; Hill Giant", f"Shock; Memnite; {name}"),
    ):
        play(f"""
          me hand: {name}
          me library: Shock; Island; Memnite; Hill Giant
          cast {name} -> Shock; Memnite; {said}
          = me hand {hand}
          = me graveyard {graveyard}
        """)


def test_for_each_its_controller() -> None:
    """[CR 608.2h] Not for one that wasn't destroyed."""
    name = new(
        "Test Rampage",
        "Destroy all artifacts. For each permanent destroyed this way, its controller creates a 3/3 green "
        "Bear creature token.",
        "Sorcery",
    )
    keeps = new("Test Keeper", "Indestructible", "Artifact")
    play(f"""
      me hand: {name}
      me: Sol Ring; {keeps}
      opp: Memnite; Ornithopter
      cast {name}
      = me count Bear 1
      = opp count Bear 2
      = me board has {keeps}
    """)


def test_out_of_that_players_graveyard() -> None:
    name = new(
        "Test Snatcher",
        "Whenever this creature deals combat damage to a player, exile up to two target cards from that "
        "player's graveyard.",
    )
    play(f"""
      me: {name}
      me graveyard: Island
      opp graveyard: Shock; Memnite; Forest
      attack {name} -> Shock; Forest
      = opp graveyard Memnite
      = opp exile Shock; Forest
      = me graveyard Island
    """)
