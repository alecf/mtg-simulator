"""Cards from outside the game, costs that are worked out, and other single cards.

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


# ---- Outside the game ----


def test_one_card_from_outside() -> None:
    """Only one of them, for what it costs. [CR 400.11]"""
    play("Wish", """
    me hand: Wish; Forest
    me outside: Shivan Dragon; Hill Giant
    = me cant cast Hill Giant
    cast Wish
    cast Hill Giant
    = me board Hill Giant
    = me untapped 13
    = me cant cast Shivan Dragon
    """)  # fmt: skip


def test_a_wish_is_for_this_turn() -> None:
    play("Wish", """
    me hand: Wish
    me outside: Hill Giant
    cast Wish
    to my main
    = me cant cast Hill Giant
    """)  # fmt: skip


def test_a_land_from_outside() -> None:
    """It is the land for the turn. [CR 305.2]"""
    play("Wish", """
    me hand: Wish; Forest
    me outside: Wastes
    cast Wish
    play Wastes
    = me board Wastes
    = me cant play Forest
    """)  # fmt: skip


def test_one_of_either_place() -> None:
    """The graveyard and what is outside share the one permission of the turn."""
    play("The Holodeck", """
    me: The Holodeck
    me graveyard: Memnite; Shock
    me outside: Hill Giant; Opt
    = me cant cast Shock
    = me cant cast Opt
    cast Hill Giant
    = me board Hill Giant; The Holodeck
    = me cant cast Memnite
    to opp main
    = me cant cast Memnite
    to my main
    cast Memnite
    = me board Hill Giant; Memnite; The Holodeck
    """)  # fmt: skip


# ---- What something costs ----


def test_bending_for_an_exiled_card() -> None:
    """Artifacts and creatures help to pay for it. [CR 118.9, 701.67a]"""
    play("Hama, the Bloodbender", """
    me hand: Hama, the Bloodbender
    me: Memnite
    me lands: 5 Swamp
    opp library: Divination; Hill Giant; Forest
    cast Hama, the Bloodbender -> Divination
    = opp exile Divination
    = opp graveyard Forest; Hill Giant
    = me untapped 0
    = me cant cast Divination
    to opp main
    = me cant cast Divination
    to my main
    cast Divination
    = me hand 3 Wastes
    """)  # fmt: skip


def test_without_the_bender() -> None:
    play("Hama, the Bloodbender", """
    me hand: Hama, the Bloodbender
    opp library: Divination; Hill Giant; Forest
    opp hand: Murder
    cast Hama, the Bloodbender -> Divination
    opp cast Murder -> Hama, the Bloodbender
    = me cant cast Divination
    """)  # fmt: skip


def test_a_cheaper_disguise() -> None:
    """{2}{R} with three of them, and then the hand is new. [CR 702.168d]"""
    play("Fugitive Codebreaker", """
    me hand: Fugitive Codebreaker; Forest
    me graveyard: Shock; Divination; Opt; Memnite
    me lands: 6 Mountain
    cast Fugitive Codebreaker #2
    = me untapped 3
    activate Fugitive Codebreaker
    = me untapped 0
    = me hand 3 Wastes
    = Fugitive Codebreaker 2/1
    """)  # fmt: skip


def test_beamed_up() -> None:
    """Another creature goes back, and then the spell is exiled. [CR 702.196a]"""
    play("Scotty, Miracle Worker", """
    me: Scotty, Miracle Worker; Memnite
    me graveyard: Shock; Hill Giant
    = me cant cast Hill Giant
    cast Shock -> opp
    = opp life 18
    = me untapped 19
    = me hand Memnite
    = me exile Shock
    = me board Scotty, Miracle Worker
    """)  # fmt: skip


def test_scotty_stays() -> None:
    play("Scotty, Miracle Worker", """
    me: Scotty, Miracle Worker
    me graveyard: Shock
    = me cant cast Shock
    """)  # fmt: skip


def test_only_in_the_main_phase() -> None:
    play("Scotty, Miracle Worker", """
    start: my upkeep
    me: Scotty, Miracle Worker; Memnite
    me graveyard: Shock
    = me cant cast Shock
    to my main
    = me can cast Shock
    """)  # fmt: skip


# ---- Crafted ----


def test_two_that_share_a_type() -> None:
    """A creature and an artifact creature: only one type is shared, and
    Memnite is the only other one with it. [CR 702.167a]"""
    play("Eye of Ojer Taq", """
    me: Eye of Ojer Taq
    me graveyard: Hill Giant; Memnite; Shock
    me hand: Shivan Dragon; Serra Angel; Opt
    activate Eye of Ojer Taq #1 -> Hill Giant
    = me graveyard Shock
    = Apex Observatory tapped
    to my main
    activate Apex Observatory
    cast Opt
    = me untapped 19
    cast Shivan Dragon -> alt
    = me untapped 19
    cast Serra Angel
    = me untapped 14
    """)  # fmt: skip


def test_two_lands_share_a_type() -> None:
    """And nothing else does. A land is no spell, so nothing will be cast for it."""
    play("Eye of Ojer Taq", """
    me: Eye of Ojer Taq
    me graveyard: Hill Giant; Shock
    activate Eye of Ojer Taq #1 -> Forest; Island
    = Apex Observatory tapped
    = me graveyard Hill Giant; Shock
    = me exile Forest; Island
    """)  # fmt: skip


# ---- Untapping, blocking, and Auras ----


def test_a_land_that_goes_back() -> None:
    """In the next untap step, and only if it was tapped for mana. [CR 502.3]"""
    play("Undiscovered Paradise", """
    me: Undiscovered Paradise; Ornithopter
    me hand: Memnite; Llanowar Elves
    me lands: Wastes
    to my main
    = me board has Undiscovered Paradise
    activate Undiscovered Paradise -> green
    cast Llanowar Elves
    to opp main
    = me board has Undiscovered Paradise
    to my upkeep
    = me hand Memnite; Undiscovered Paradise; Wastes
    """)  # fmt: skip


def test_a_mirror_for_each() -> None:
    """Each token blocks what it is a copy of, and they are there at once. [CR 509.4, 707.2]"""
    play("Mirror Match", """
    start: opp main
    me: Soul Warden
    me hand: Mirror Match
    opp: Hill Giant; Serra Angel; Soul Warden (tapped)
    opp attack Hill Giant; Serra Angel ...
    to opp blocks
    cast Mirror Match
    = my Hill Giant 3/3
    = my Serra Angel 4/4
    = me life 22
    to opp main2
    = me life 22
    = opp graveyard Hill Giant; Serra Angel
    = me board Soul Warden
    """)  # fmt: skip


def test_auras_for_a_storm() -> None:
    """They leave with the end of the turn, into exile. [CR 303.4f, 614.1a]"""
    play("Storm Herald", """
    me hand: Storm Herald
    me graveyard: Holy Strength; Unholy Strength; Pacifism; Hill Giant
    cast Storm Herald -> Holy Strength; Unholy Strength; Storm Herald
    = Storm Herald 6/5
    = me graveyard Hill Giant; Pacifism
    to opp main
    = Storm Herald 3/2
    = me exile Holy Strength; Unholy Strength
    """)  # fmt: skip


def test_an_aura_that_would_die() -> None:
    play("Storm Herald", """
    me hand: Storm Herald
    me graveyard: Holy Strength
    opp hand: Disenchant
    cast Storm Herald -> Holy Strength
    opp cast Disenchant -> Holy Strength
    = me exile Holy Strength
    = Storm Herald 3/2
    """)  # fmt: skip


def test_two_piles_that_nobody_shows() -> None:
    """The other player separates them, and one is lost. [CR 700.3]"""
    play("Phyrexian Portal", """
    me: Phyrexian Portal
    me library: Shock; Opt; Hill Giant; Serra Angel; Memnite; Divination; Ornithopter; Murder; Disenchant; Pacifism
    activate Phyrexian Portal -> Shock; Opt; Hill Giant; none; Pile 1; Murder
    = me exile Hill Giant; Opt; Shock
    = me hand Murder
    = me library 36
    """)  # fmt: skip


# ---- For the rest of the turn, or of the game ----


def test_no_way_out() -> None:
    """Neither prevented nor regenerated, and then exiled. [CR 615.12, 701.19c]"""
    play("Whippoorwill", """
    me: Whippoorwill
    me hand: 2 Shock
    opp: Drudge Skeletons; White Knight
    opp hand: Holy Day
    activate Whippoorwill -> Drudge Skeletons
    opp activate Drudge Skeletons
    cast Shock -> Drudge Skeletons
    = opp exile Drudge Skeletons
    cast Shock -> White Knight
    = opp graveyard White Knight
    """)  # fmt: skip


def test_damage_that_stays_where_it_is() -> None:
    """[CR 614.9]"""
    play("Whippoorwill", """
    me: Whippoorwill
    me hand: 2 Shock
    opp: Hill Giant; Pariah (on Hill Giant); Serra Angel
    cast Shock -> opp
    = opp life 20
    = Hill Giant damage 2
    activate Whippoorwill -> Serra Angel
    cast Shock -> Serra Angel
    = Serra Angel damage 2
    """)  # fmt: skip


def test_a_sword_with_runes() -> None:
    """What the creature has hurt is exiled, and the sword goes with the creature."""
    play("Runesword", """
    me: Runesword; Hill Giant
    opp: Drudge Skeletons
    opp hand: Murder
    attack Hill Giant ...
    activate Runesword -> Hill Giant
    = Hill Giant 5/3
    to my blocks
    to my main2
    = opp life 15
    opp cast Murder -> Hill Giant
    = me graveyard Hill Giant; Runesword
    """)  # fmt: skip


def test_hurt_by_the_runes() -> None:
    """[CR 614.1a, 701.19c]"""
    play("Runesword", """
    me: Runesword; Prodigal Pyromancer; Serra's Blessing
    opp: Drudge Skeletons; Memnite
    attack Prodigal Pyromancer ...
    activate Runesword -> Prodigal Pyromancer
    opp activate Drudge Skeletons
    activate Prodigal Pyromancer -> Drudge Skeletons
    = opp exile Drudge Skeletons
    = me board has Runesword
    """)  # fmt: skip


def test_a_name_on_a_spell() -> None:
    """Each card with the name of the one that was spliced goes. [CR 702.47c]"""
    play("Minamo's Meddling", """
    start: opp main
    me hand: Minamo's Meddling
    opp hand: Lava Spike; 2 Glacial Ray; Shock
    opp cast Lava Spike -> Glacial Ray; me; me ...
    cast Minamo's Meddling -> Lava Spike
    = me life 20
    = opp hand Shock
    = opp graveyard 2 Glacial Ray; Lava Spike
    """)  # fmt: skip


def test_nothing_was_spliced() -> None:
    play("Minamo's Meddling", """
    start: opp main
    me hand: Minamo's Meddling
    opp hand: 2 Shock
    opp cast Shock -> me ...
    cast Minamo's Meddling -> Shock
    = me life 20
    = opp hand Shock
    """)  # fmt: skip


def test_in_a_coffin() -> None:
    """It comes back tapped with its counters, and its Aura with it. [CR 122.6, 303.4i]"""
    play("Tawnos's Coffin", """
    me: Tawnos's Coffin
    opp: Hill Giant (+1/+1 2) (charge 1); Unholy Strength (on Hill Giant)
    opp hand: Disenchant
    activate Tawnos's Coffin -> Hill Giant
    = opp exile Hill Giant; Unholy Strength
    opp cast Disenchant -> Tawnos's Coffin
    = opp board Hill Giant; Unholy Strength
    = Hill Giant tapped
    = Hill Giant 7/6
    = Hill Giant charge 1
    """)  # fmt: skip


def test_a_coffin_that_untaps() -> None:
    play("Tawnos's Coffin", """
    me: Tawnos's Coffin
    opp: Hill Giant
    activate Tawnos's Coffin -> Hill Giant
    to my upkeep
    = opp board Hill Giant
    to my main
    activate Tawnos's Coffin -> Hill Giant
    to my main -> Tawnos's Coffin
    = opp exile Hill Giant
    """)  # fmt: skip


def test_mire_that_drains_away() -> None:
    """A land each upkeep once the tomb is gone. [CR 305.7, 603.7a]"""
    play("Cyclopean Tomb", """
    start: my upkeep
    me: Cyclopean Tomb; Voltaic Key
    me lands: 12 Plains
    me hand: Disenchant
    opp: Tranquil Cove; Blossoming Sands
    activate Cyclopean Tomb -> Tranquil Cove
    = Tranquil Cove is Swamp
    = Tranquil Cove isnt Plains
    activate Voltaic Key -> Cyclopean Tomb
    activate Cyclopean Tomb -> Blossoming Sands
    = Blossoming Sands is Swamp
    to my main
    = me cant activate Cyclopean Tomb
    cast Disenchant -> Cyclopean Tomb
    = Tranquil Cove is Swamp
    to my upkeep -> Tranquil Cove
    = Tranquil Cove isnt Swamp
    = Blossoming Sands is Swamp
    to my main
    to my upkeep
    = Blossoming Sands isnt Swamp
    """)  # fmt: skip


# ---- Two that one object gives ----


def test_a_fish_a_shark_and_an_octopus() -> None:
    """What the second level gives applies, and then what the third gives. [CR 113.2c, 616.1]"""
    play("Fisher's Talent", """
    me: Fisher's Talent
    me library: Forest; Shock
    activate Fisher's Talent
    activate Fisher's Talent
    to my draw -> yes
    = me count Fish 0
    = me count Shark 0
    = me count Octopus 1
    """)  # fmt: skip


def test_power_up_twice() -> None:
    """[CR 602.5b]"""
    play("Wonder Man, Hollywood Hero", """
    me: Wonder Man, Hollywood Hero
    me lands: 40 Mountain
    activate Wonder Man, Hollywood Hero
    activate Wonder Man, Hollywood Hero
    = Wonder Man, Hollywood Hero +1/+1 4
    = me cant activate Wonder Man, Hollywood Hero
    """)  # fmt: skip
