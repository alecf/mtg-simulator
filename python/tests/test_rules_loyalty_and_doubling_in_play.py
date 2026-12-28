"""More cards that are played a great deal (`mtg_cards.rules.lines_doubling_and_copying`), one play for each.

Played as the texts and the rules say. What takes three players is in `most_played_more.rs`.
"""

from test_rules_choices import new
from test_rules_lines_doubling_and_copying import play

# ---- Counters ----


def test_one_more_loyalty_counter() -> None:
    play("Ichormoon Gauntlet", """
    me: Ichormoon Gauntlet; Hill Giant (+1/+1 1)
    me hand: Shock
    cast Shock -> opp; Hill Giant
    = Hill Giant +1/+1 2
    = opp life 18
    """)  # fmt: skip


def test_planeswalkers_proliferate() -> None:
    """[CR 606.3, 701.34a]"""
    play("Ichormoon Gauntlet", """
    me: Ichormoon Gauntlet; Hill Giant (+1/+1 1); Jace Beleren (loyalty 3)
    activate Jace Beleren #3 -> Hill Giant; Jace Beleren
    = Hill Giant +1/+1 2
    = Jace Beleren loyalty 4
    """)  # fmt: skip


def test_a_module() -> None:
    play("Animation Module", """
    me: Animation Module; Hill Giant (+1/+1 1)
    activate Animation Module -> Hill Giant
    = Hill Giant +1/+1 2
    = me count Servo 1
    """)  # fmt: skip


def test_the_clock_goes_both_ways() -> None:
    for way, n in (("remove", 1), ("put", 3)):
        play("Clockspinning", f"""
        me: Hill Giant (+1/+1 2)
        me hand: Clockspinning
        cast Clockspinning -> Hill Giant; {way}
        = Hill Giant +1/+1 {n}
        """)  # fmt: skip


def test_zack_leaves_everything() -> None:
    """[CR 608.2h]"""
    play("Zack Fair", """
    me: Zack Fair (+1/+1 2); Hill Giant; Loxodon Warhammer (on Zack Fair)
    activate Zack Fair -> Hill Giant; Loxodon Warhammer
    = me graveyard Zack Fair
    = Hill Giant +1/+1 2
    = Hill Giant 8/5
    = Hill Giant has indestructible
    = Hill Giant has lifelink
    """)  # fmt: skip


def test_cards_for_the_auras() -> None:
    """Two of mine and one of theirs. [CR 603.10a, 608.2h]"""
    play("Hateful Eidolon", """
    me: Hateful Eidolon
    opp: Hill Giant; Pacifism (on Hill Giant)
    me hand: Pacifism; Arrest; Murder
    cast Pacifism -> Hill Giant
    cast Arrest -> Hill Giant
    cast Murder -> Hill Giant
    = me hand 2 Wastes
    = opp graveyard Hill Giant; Pacifism
    """)  # fmt: skip


def test_as_strong_again() -> None:
    """[CR 208.4b]"""
    play("Sovereign Okinec Ahau", """
    me: Sovereign Okinec Ahau; Hill Giant (+1/+1 2); Memnite
    attack Sovereign Okinec Ahau
    = Hill Giant +1/+1 4
    = Memnite 1/1
    = Sovereign Okinec Ahau 3/4
    """)  # fmt: skip


def test_life_becomes_counters() -> None:
    """[CR 601.2d]"""
    play("Lathiel, the Bounteous Dawn", """
    me: Lathiel, the Bounteous Dawn; Hill Giant; Memnite
    me hand: Healing Salve
    cast Healing Salve -> mode 1; me
    = me life 23
    to end -> Hill Giant; 2
    = Hill Giant +1/+1 2
    = Memnite 1/1
    """)  # fmt: skip


# ---- Lands ----


def test_a_land_that_was_not_played() -> None:
    """[CR 305.4]"""
    play("Deep Gnome Terramancer", """
    me: Deep Gnome Terramancer
    me lands: none
    me library: Plains
    opp hand: Forest; Rampant Growth
    opp library: Island
    start: opp main
    opp play Forest
    = me untapped 0
    opp cast Rampant Growth ...
    resolve -> Island; yes; Plains
    = me hand none
    = me library 30
    """)  # fmt: skip


# ---- X ----


def test_twice_as_many() -> None:
    """[CR 107.3m]"""
    play("Unbound Flourishing", """
    me: Unbound Flourishing
    me hand: Mistcutter Hydra
    cast Mistcutter Hydra -> 3
    = Mistcutter Hydra 6/6
    """)  # fmt: skip


def test_twice_the_fire() -> None:
    play("Unbound Flourishing", """
    me: Unbound Flourishing
    me hand: Blaze; Shock
    cast Blaze -> 3; opp; opp
    = opp life 14
    cast Shock -> opp
    = opp life 12
    """)  # fmt: skip


def test_as_it_was_cast() -> None:
    play("Lifestream's Blessing", """
    me: Hill Giant
    me hand: Lifestream's Blessing; Fling
    cast Lifestream's Blessing ...
    cast Fling -> opp
    = me hand 3 Wastes
    = me life 20
    """)  # fmt: skip


# ---- What can't be done, and what is done anyway ----


def test_the_drake_and_the_angel() -> None:
    """[CR 701.12b]"""
    play("Gilded Drake", """
    me hand: Gilded Drake
    opp: Serra Angel
    cast Gilded Drake -> Serra Angel
    = me board Serra Angel
    = opp board Gilded Drake
    """)  # fmt: skip


def test_the_drake_alone() -> None:
    """[CR 608.2b]"""
    play("Gilded Drake", """
    me hand: Gilded Drake
    cast Gilded Drake
    = me graveyard Gilded Drake
    """)  # fmt: skip


def test_no_place_to_hide() -> None:
    """[CR 603.2f, 702.11e]"""
    play("Nowhere to Run", """
    me: Nowhere to Run
    me lands: Swamp; Plains; 2 Mountain
    me hand: Shock; Lightning Bolt
    opp: Slippery Bogle; Tomakul Honor Guard
    cast Shock -> Slippery Bogle
    cast Lightning Bolt -> Tomakul Honor Guard
    = opp board none
    """)  # fmt: skip


def test_spells_behind_a_veil() -> None:
    play("Autumn's Veil", """
    me hand: Autumn's Veil; Hill Giant; Shock
    opp hand: Counterspell; Memory Lapse
    cast Autumn's Veil
    cast Hill Giant ...
    opp cast Counterspell -> Hill Giant
    = me board Hill Giant
    = opp graveyard Counterspell
    """)  # fmt: skip


def test_creature_spells_are_no_creatures() -> None:
    """Creatures can't be the targets of spells, but a creature spell can. [CR 109.2, 109.2a]"""
    name = new("Test Foliage", "Creatures can't be the targets of spells.", "Enchantment")
    play(name, """
    me: Test Foliage; Memnite
    me hand: Hill Giant
    opp hand: Counterspell; Shock
    cast Hill Giant ...
    = opp cast Shock targets me; opp
    opp cast Counterspell -> Hill Giant
    = me board Test Foliage; Memnite
    """)  # fmt: skip


def test_a_stone_for_mages() -> None:
    """[CR 107.5]"""
    play("Magewright's Stone", """
    me: Magewright's Stone; Llanowar Elves (tapped); Hill Giant (tapped)
    = activate Magewright's Stone targets Llanowar Elves
    activate Magewright's Stone -> Llanowar Elves
    = Llanowar Elves untapped
    """)  # fmt: skip


# ---- Several ----


def test_two_of_three_or_none() -> None:
    """[CR 603.3c, 700.2b]"""
    play("Shadrix Silverquill", """
    me: Shadrix Silverquill
    to combat -> mode 1; mode 3; me; opp
    = me count Inkling 1
    """)  # fmt: skip


def test_abilities_twice_more() -> None:
    play("Gogo, Master of Mimicry", """
    me: Gogo, Master of Mimicry; Prodigal Pyromancer
    activate Prodigal Pyromancer -> opp ...
    activate Gogo, Master of Mimicry -> 2; opp; opp
    = opp life 17
    """)  # fmt: skip


def test_treasure_for_pirates() -> None:
    """Once for all of them. [CR 603.2c]"""
    play("Malcolm, Keen-Eyed Navigator", """
    me: Malcolm, Keen-Eyed Navigator; Goblin Trailblazer
    attack Malcolm, Keen-Eyed Navigator; Goblin Trailblazer
    = me count Treasure 1
    """)  # fmt: skip


def test_what_pirates_find() -> None:
    play("Breeches, Brazen Plunderer", """
    me: Breeches, Brazen Plunderer
    me lands: Forest
    opp library: Shock
    attack Breeches, Brazen Plunderer
    = opp exile Shock
    = opp life 17
    cast Shock -> opp
    = opp life 15
    """)  # fmt: skip
