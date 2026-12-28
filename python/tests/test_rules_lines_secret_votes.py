"""Votes for players, what one's own spells exile, the next combat phase, and other single cards.

Played as the texts, the rulings and the rules say, in the language of the cards' tests.
"""

from test_rules_choices import printed

from mtg_playtest import script


def run(lines: str) -> None:
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


def play(card: str, lines: str) -> None:
    printed(card)
    run(lines)


def test_votes_for_players() -> None:
    """Who got none puts a card onto the battlefield after the cards are drawn. [CR 701.38b]"""
    play("Círdan the Shipwright", """
    me hand: Círdan the Shipwright; Serra Angel; Shock
    opp hand: Hill Giant
    cast Círdan the Shipwright -> opp; opp; Serra Angel
    = opp hand Hill Giant; 2 Wastes
    = me hand Shock
    = me board Círdan the Shipwright; Serra Angel
    """)  # fmt: skip


def test_a_vote_each() -> None:
    play("Círdan the Shipwright", """
    me: Círdan the Shipwright
    me hand: Serra Angel
    attack Círdan the Shipwright -> opp; me
    = me hand Serra Angel; Wastes
    = opp hand Wastes
    = opp life 17
    """)  # fmt: skip


def test_votes_for_up_to_one_creature() -> None:
    """The saga's second chapter is a vote for nothing, its third for one of two."""
    play("Vault 11: Voter's Dilemma", """
    me hand: Vault 11: Voter's Dilemma
    opp: Hill Giant; Serra Angel
    cast Vault 11: Voter's Dilemma
    = me count Human 1
    to my main -> done; done
    = me hand 2 Wastes
    = opp hand 2 Wastes
    = opp board Hill Giant; Serra Angel
    to my main -> Serra Angel; Hill Giant
    = opp board none
    = opp graveyard Hill Giant; Serra Angel
    = me count Human 1
    = me hand 3 Wastes
    = me graveyard Vault 11: Voter's Dilemma
    """)  # fmt: skip


def test_one_vote_is_the_most() -> None:
    play("Vault 11: Voter's Dilemma", """
    me hand: Vault 11: Voter's Dilemma
    opp: Hill Giant; Serra Angel
    cast Vault 11: Voter's Dilemma
    to my main -> Serra Angel; done
    = opp board Hill Giant
    = me hand Wastes
    """)  # fmt: skip


def test_a_lion_for_the_chosen_opponent() -> None:
    """Only what attacks its controller, and only once."""
    play("Stalking Leonin", """
    me hand: Stalking Leonin
    opp: Hill Giant; Serra Angel
    cast Stalking Leonin
    = me cant activate Stalking Leonin
    to opp main
    opp attack Hill Giant; Serra Angel ...
    = me activate Stalking Leonin targets Hill Giant; Serra Angel
    activate Stalking Leonin -> Serra Angel
    = opp exile Serra Angel
    = me cant activate Stalking Leonin
    """)  # fmt: skip


def test_a_lion_that_was_there_already() -> None:
    """Nobody was chosen, so it can't be activated."""
    play("Stalking Leonin", """
    start: opp main
    me: Stalking Leonin
    opp: Hill Giant
    opp attack Hill Giant ...
    = me cant activate Stalking Leonin
    """)  # fmt: skip


def test_a_spirit_for_what_is_foretold() -> None:
    """The first one costs nothing, and each is a card exiled from hand. [CR 702.143a]"""
    play("Ranar the Ever-Watchful", """
    me: Ranar the Ever-Watchful
    me hand: 2 Behold the Multiverse
    me lands: 2 Island
    activate Behold the Multiverse
    = me untapped 2
    = me count Spirit 2
    activate Behold the Multiverse
    = me untapped 0
    = me count Spirit 3
    = me exile 2 Behold the Multiverse
    """)  # fmt: skip


def test_a_spirit_for_what_your_spell_exiles() -> None:
    play("Ranar the Ever-Watchful", """
    me: Ranar the Ever-Watchful; Memnite
    me hand: Swords to Plowshares
    opp: Hill Giant
    opp hand: Swords to Plowshares
    cast Swords to Plowshares -> Hill Giant
    = me count Spirit 2
    opp cast Swords to Plowshares -> Memnite
    = me count Spirit 2
    """)  # fmt: skip


def test_no_spirit_for_what_pays_a_cost() -> None:
    """It isn't the ability that exiles it, but the player who pays. [CR 118.1]"""
    play("Ranar the Ever-Watchful", """
    me: Ranar the Ever-Watchful; City of Shadows; Memnite
    activate City of Shadows -> Memnite
    = me exile Memnite
    = me count Spirit 1
    """)  # fmt: skip


def test_a_hero_becomes_an_angel_and_a_god() -> None:
    """As many counters as are exiled together, whatever kind they are."""
    play("Hero of Bretagard", """
    me: Hero of Bretagard (charge 3); Rest in Peace
    me hand: Swords to Plowshares; Shock; Behold the Multiverse
    opp: Hill Giant; Memnite
    cast Swords to Plowshares -> Hill Giant
    = Hero of Bretagard +1/+1 1
    = Hero of Bretagard lacks flying
    cast Shock -> Memnite
    = Hero of Bretagard +1/+1 1
    activate Behold the Multiverse
    = Hero of Bretagard +1/+1 2
    = Hero of Bretagard 3/3
    = Hero of Bretagard has flying
    = Hero of Bretagard is Angel
    = Hero of Bretagard is Human
    = Hero of Bretagard isnt God
    = Hero of Bretagard lacks indestructible
    """)  # fmt: skip


def test_a_god_with_ten_counters() -> None:
    play("Hero of Bretagard", """
    me: Hero of Bretagard (charge 10)
    = Hero of Bretagard is God
    = Hero of Bretagard is Angel
    = Hero of Bretagard has indestructible
    = Hero of Bretagard has flying
    """)  # fmt: skip


def test_colorless_mana_for_a_stolen_card() -> None:
    """{R}{R} from two lands that make only colorless mana. [CR 609.4b]"""
    play("Abstruse Appropriation", """
    me hand: Abstruse Appropriation
    me lands: Plains; Swamp; 2 Island; 5 Wastes
    opp: Shivan Dragon
    cast Abstruse Appropriation -> Shivan Dragon
    = opp exile Shivan Dragon
    = me untapped 5
    = me cant cast Shivan Dragon
    to my main
    cast Shivan Dragon
    = me board has Shivan Dragon
    """)  # fmt: skip


def test_no_other_color_for_a_stolen_card() -> None:
    play("Abstruse Appropriation", """
    me hand: Abstruse Appropriation
    me lands: Plains; Swamp; 8 Island
    opp: Hill Giant
    cast Abstruse Appropriation -> Hill Giant
    to my main
    = me cant cast Hill Giant
    """)  # fmt: skip


def test_their_next_combat_is_yours() -> None:
    """The one who controls them attacks, but only then."""
    play("Secret of Bloodbending", """
    me: Serra Angel
    me hand: Secret of Bloodbending
    opp: Hill Giant
    opp hand: Shock
    cast Secret of Bloodbending
    = me exile Secret of Bloodbending
    to opp main
    opp cast Shock -> me
    = me life 18
    """)  # fmt: skip


def test_a_kraken_and_its_lands() -> None:
    """It attacks in their next combat phase if it can. [CR 508.1d]"""
    play("Trench Behemoth", """
    me: Trench Behemoth (tapped)
    me hand: Forest
    opp: Hill Giant
    play Forest
    activate Trench Behemoth
    = Trench Behemoth untapped
    = Trench Behemoth has hexproof
    = me untapped 20
    to opp main2
    = me life 17
    """)  # fmt: skip


def test_what_was_attached_to_the_dead() -> None:
    """Its Aura comes from the graveyard and its Equipment from where it is."""
    play("Cass, Hand of Vengeance", """
    me: Cass, Hand of Vengeance; Memnite; Unholy Strength (on Memnite); Loxodon Warhammer (on Memnite)
    me hand: Shock
    me graveyard: Holy Strength
    cast Shock -> Memnite; Unholy Strength; Loxodon Warhammer
    = Cass, Hand of Vengeance 9/4
    = me graveyard Holy Strength; Memnite; Shock
    """)  # fmt: skip


def test_nothing_was_attached() -> None:
    play("Cass, Hand of Vengeance", """
    me: Cass, Hand of Vengeance; Memnite
    me hand: Shock
    me graveyard: Holy Strength
    cast Shock -> Memnite
    = Cass, Hand of Vengeance 4/3
    = me graveyard Holy Strength; Memnite; Shock
    """)  # fmt: skip


def test_an_aura_that_cannot_enchant_it() -> None:
    """An Aura that the creature can't have stays where it is."""
    play("Cass, Hand of Vengeance", """
    me: Cass, Hand of Vengeance; Memnite; White Knight; Unholy Strength (on Memnite)
    me hand: Shock
    cast Shock -> Memnite; White Knight
    = White Knight 2/2
    = me graveyard Memnite; Shock; Unholy Strength
    """)  # fmt: skip


def test_life_for_what_was_surveilled() -> None:
    """Not for a card that was there before, nor in another turn."""
    play("Eye of Duskmantle", """
    me: Eye of Duskmantle
    me hand: Notion Rain
    me graveyard: Hill Giant
    me library: Serra Angel; Forest; 2 Island
    cast Notion Rain -> Serra Angel; Forest
    = me life 18
    = me cant cast Hill Giant
    play Forest
    cast Serra Angel
    = me life 13
    = me untapped 18
    = me board Eye of Duskmantle; Serra Angel
    """)  # fmt: skip


def test_a_library_for_an_upkeep() -> None:
    """The second time it is the top two cards, and then none are paid. [CR 702.24a]"""
    play("Thought Lash", """
    start: opp main
    me: Thought Lash
    to my main -> yes
    = me exile Wastes
    = me library 28
    activate Thought Lash
    = me library 27
    to my upkeep -> yes
    = me library 25
    to my upkeep -> no
    = me graveyard Thought Lash
    = me library 0
    """)  # fmt: skip


def test_one_damage_less() -> None:
    """[CR 615.7]"""
    play("Thought Lash", """
    me: Thought Lash
    opp hand: Shock
    activate Thought Lash
    opp cast Shock -> me
    = me life 19
    = me exile Wastes
    """)  # fmt: skip
