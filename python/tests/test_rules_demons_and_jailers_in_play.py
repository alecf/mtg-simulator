"""The rest of the cards that are played a great deal (`mtg_cards.rules.lines_doubling_and_copying`).

Played as the texts and the rules say. What takes three players is in `most_played_rest.rs`.
"""

from test_rules_lines_doubling_and_copying import play

# ---- Attacking ----


def test_a_demon_attacks() -> None:
    """[CR 119.5, 510.1a]"""
    play("Master of Cruelties", """
    me: Master of Cruelties
    attack Master of Cruelties
    to main2
    = opp life 1
    """)  # fmt: skip


def test_a_demon_that_is_blocked() -> None:
    play("Master of Cruelties", """
    me: Master of Cruelties
    opp: Hill Giant
    attack Master of Cruelties | Hill Giant blocks Master of Cruelties
    to main2
    = opp life 20
    = opp graveyard Hill Giant
    = me board Master of Cruelties
    """)  # fmt: skip


def test_after_being_attacked() -> None:
    """[CR 508.6, 609.4]"""
    play("Weathered Sentinels", """
    me: Weathered Sentinels
    opp: Hill Giant
    = me cant attack Weathered Sentinels
    to opp combat
    opp attack Hill Giant
    to my main
    attack Weathered Sentinels
    = Weathered Sentinels 5/8
    = Weathered Sentinels has indestructible
    """)  # fmt: skip


# ---- What is destroyed, exiled or countered ----


def test_justice() -> None:
    """[CR 701.8b]"""
    play("Karmic Justice", """
    me: Karmic Justice; Sol Ring
    opp: Hill Giant
    opp hand: Disenchant
    start: opp main
    opp cast Disenchant -> Sol Ring ...
    resolve -> Hill Giant; yes
    = opp graveyard has Hill Giant
    """)  # fmt: skip


def test_no_justice_for_creatures() -> None:
    play("Karmic Justice", """
    me: Karmic Justice; Memnite
    opp: Hill Giant
    opp hand: Murder
    start: opp main
    opp cast Murder -> Memnite
    = opp board Hill Giant
    """)  # fmt: skip


def test_a_jailer() -> None:
    """[CR 610.3, 726.2]"""
    play("Palace Jailer", """
    opp: Hill Giant (sick); Memnite
    me hand: Palace Jailer
    cast Palace Jailer -> Hill Giant
    = opp exile Hill Giant
    = opp board Memnite
    to opp combat
    opp attack Memnite
    to opp main2
    = opp board Hill Giant; Memnite
    """)  # fmt: skip


def test_a_tidebinder() -> None:
    """[CR 113.7a, 611.2b]"""
    play("Tishana's Tidebinder", """
    opp: Prodigal Sorcerer
    me hand: Tishana's Tidebinder; Murder
    start: opp main
    opp activate Prodigal Sorcerer -> me ...
    cast Tishana's Tidebinder -> Ability
    = me life 20
    to my main
    to opp main
    = opp cant activate Prodigal Sorcerer
    cast Murder -> Tishana's Tidebinder
    = opp can activate Prodigal Sorcerer
    """)  # fmt: skip


def test_the_last_one_exiled() -> None:
    """[CR 607.2a, 613.4b]"""
    play("Duplicant", """
    opp: Shivan Dragon
    me hand: Duplicant
    cast Duplicant -> Shivan Dragon; yes
    = opp exile Shivan Dragon
    = Duplicant 5/5
    = Duplicant is Dragon
    = Duplicant is Shapeshifter
    = Duplicant is artifact
    = Duplicant lacks flying
    """)  # fmt: skip


def test_nothing_exiled() -> None:
    play("Duplicant", """
    opp: Shivan Dragon
    me hand: Duplicant
    cast Duplicant -> Shivan Dragon; no
    = opp board Shivan Dragon
    = Duplicant 2/4
    """)  # fmt: skip


# ---- What stays ----


def test_tokens_stay() -> None:
    """[CR 101.2]"""
    play("The Master, Multiplied", """
    me: The Master, Multiplied
    me hand: Heat Shimmer
    opp: Hill Giant
    cast Heat Shimmer -> Hill Giant
    to my end
    = me count Hill Giant 1
    to opp main
    = me count Hill Giant 1
    """)  # fmt: skip


def test_stunned_for_good() -> None:
    """[CR 122.1d]"""
    play("Fear of Sleep Paralysis", """
    me hand: Fear of Sleep Paralysis
    opp: Hill Giant
    cast Fear of Sleep Paralysis -> Hill Giant
    = Hill Giant tapped
    = Hill Giant stun 1
    to opp main
    = Hill Giant tapped
    = Hill Giant stun 1
    """)  # fmt: skip


def test_auras_return() -> None:
    """[CR 303.4f, 303.4g]"""
    play("Retether", """
    me: Memnite
    me graveyard: Holy Strength; Wild Growth; Shock
    me hand: Retether
    cast Retether
    = Memnite 2/3
    = me graveyard Retether; Wild Growth; Shock
    """)  # fmt: skip


# ---- Abilities ----


def test_it_adapts_again() -> None:
    """[CR 601.2f, 701.46a]"""
    play("Biomancer's Familiar", """
    me: Biomancer's Familiar; Aeromunculus (+1/+1 1)
    activate Aeromunculus
    = Aeromunculus +1/+1 1
    = me untapped 18
    activate Biomancer's Familiar -> Aeromunculus
    activate Aeromunculus
    = Aeromunculus +1/+1 2
    activate Aeromunculus
    = Aeromunculus +1/+1 2
    """)  # fmt: skip


def test_two_less() -> None:
    """[CR 601.2f]"""
    play("Zirda, the Dawnwaker", """
    me: Zirda, the Dawnwaker; Azure Mage
    opp: Hill Giant
    activate Azure Mage
    = me untapped 18
    activate Zirda, the Dawnwaker -> Hill Giant
    = me untapped 17
    attack Azure Mage | Hill Giant cant block Azure Mage
    """)  # fmt: skip


def test_for_colors() -> None:
    """[CR 107.4b]"""
    play("Jegantha, the Wellspring", """
    me: Jegantha, the Wellspring
    me lands: none
    me hand: Hill Giant; Memnite; Shock; Mind Stone
    = me can cast Shock
    = me cant cast Mind Stone
    = me cant cast Hill Giant
    """)  # fmt: skip


def test_a_dragon_stays_home() -> None:
    """[CR 706.2]"""
    play("Chaos Dragon", """
    me: Chaos Dragon
    to combat
    = Chaos Dragon 4/4
    """)  # fmt: skip
