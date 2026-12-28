"""More cards that are played a great deal and that nothing else is like (`lines_copies_and_loyalty`).

Played as the texts and the rules say, in the language of the cards' tests.
"""

from test_rules_choices import printed

from mtg_playtest import script


def play(card: str, lines: str) -> None:
    printed(card)
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Casting ----


def test_one_spell_of_each_type() -> None:
    """[CR 118.9]"""
    play("Aminatou's Augury", """
    me hand: Aminatou's Augury
    me lands: 8 Island
    me library: Hill Giant; Serra Angel; Memnite; Shock; Lightning Bolt; Divination; Glorious Anthem; Darksteel Citadel
    cast Aminatou's Augury -> Darksteel Citadel
    = me board Darksteel Citadel
    cast Hill Giant
    = me cant cast Serra Angel
    cast Shock -> opp
    = me cant cast Lightning Bolt
    cast Divination
    cast Glorious Anthem
    cast Memnite
    = me board Darksteel Citadel; Hill Giant; Glorious Anthem; Memnite
    = me exile Serra Angel; Lightning Bolt
    = me hand 2 Wastes
    """)  # fmt: skip


def test_the_next_ones_are_all_angels() -> None:
    """All that enter at once, and then no more. [CR 614.1c]"""
    play("Mystic Reflection", """
    me: Serra Angel
    me hand: Mystic Reflection; Raise the Alarm; Memnite
    cast Mystic Reflection -> Serra Angel
    cast Raise the Alarm
    = me count Serra Angel 3
    cast Memnite
    = me board has Memnite
    """)  # fmt: skip


def test_eldrazi_twice_over() -> None:
    """[CR 707.10f]"""
    play("Ulalek, Fused Atrocity", """
    me: Ulalek, Fused Atrocity
    me hand: Eldrazi Mimic
    me lands: 4 Wastes
    cast Eldrazi Mimic -> yes
    = me count Eldrazi Mimic 2
    = me untapped 0
    """)  # fmt: skip


def test_new_blood() -> None:
    """[CR 612.1]"""
    play("New Blood", """
    me: Vampire Nighthawk
    me hand: New Blood
    opp: Hill Giant
    cast New Blood -> Hill Giant; Giant
    = Vampire Nighthawk tapped
    = me board has Hill Giant
    = Hill Giant is Vampire
    = Hill Giant isnt Giant
    """)  # fmt: skip


def test_a_command_of_squirrels() -> None:
    play("Verdant Command", """
    me hand: Verdant Command
    cast Verdant Command -> mode 1; me; me
    = me count Squirrel 2
    = Squirrel tapped
    = me life 23
    """)  # fmt: skip


def test_no_loyalty() -> None:
    """[CR 606.2, 701.6a]"""
    play("Verdant Command", """
    start: opp main
    me hand: Verdant Command
    opp: Jace Beleren
    opp activate Jace Beleren ...
    cast Verdant Command -> mode 2; mode 4; Ability; me
    = me hand none
    = opp hand none
    = me life 23
    """)  # fmt: skip


# ---- Mana ----


def test_the_last_mana_noted() -> None:
    play("Jeweled Amulet", """
    me: Jeweled Amulet
    me hand: Lord of Atlantis
    me lands: Island
    activate Jeweled Amulet
    = Jeweled Amulet charge 1
    = me untapped 0
    to my main
    activate Jeweled Amulet
    = Jeweled Amulet charge 0
    cast Lord of Atlantis
    = me board has Lord of Atlantis
    """)  # fmt: skip


def test_a_portal_takes_its_toll() -> None:
    """[CR 118.8, 305.7]"""
    play("Thran Portal", """
    me hand: Thran Portal; Llanowar Elves
    me lands: Wastes
    play Thran Portal -> Forest
    = Thran Portal is Forest
    = Thran Portal is Gate
    = Thran Portal untapped
    activate Thran Portal
    = me life 19
    cast Llanowar Elves
    = me board has Llanowar Elves
    """)  # fmt: skip


def test_a_dragon_of_jade() -> None:
    """[CR 106.6, 614.1c]"""
    play("Jade Orb of Dragonkind", """
    me: Jade Orb of Dragonkind
    me hand: Shivan Dragon
    me lands: 5 Mountain
    activate Jade Orb of Dragonkind
    cast Shivan Dragon
    = Shivan Dragon +1/+1 1
    = Shivan Dragon has hexproof
    to opp main
    = Shivan Dragon has hexproof
    to my main
    = Shivan Dragon lacks hexproof
    = Shivan Dragon +1/+1 1
    """)  # fmt: skip


def test_mana_that_copies() -> None:
    """[CR 106.6, 707.10]"""
    play("Sunken Palace", """
    me: Sunken Palace
    me graveyard: 7 Wastes
    me hand: Divination
    me lands: 4 Island
    activate Sunken Palace #2
    = me exile 7 Wastes
    cast Divination
    = me hand 4 Wastes
    """)  # fmt: skip


def test_energy_that_was_spent() -> None:
    """[CR 107.14]"""
    play("Izzet Generatorium", """
    me: Izzet Generatorium
    me hand: Harnessed Lightning
    opp: Serra Angel
    = me cant activate Izzet Generatorium
    cast Harnessed Lightning -> Serra Angel; 4
    = opp graveyard Serra Angel
    activate Izzet Generatorium
    = me hand Wastes
    """)  # fmt: skip


# ---- Abilities ----


def test_the_first_is_cheaper() -> None:
    """[CR 601.2f, 602.2b]"""
    play("Professor Hojo", """
    me: Professor Hojo; Loxodon Warhammer
    me lands: 3 Wastes
    activate Loxodon Warhammer -> Professor Hojo
    = me untapped 2
    = me hand Wastes
    = me cant activate Loxodon Warhammer
    """)  # fmt: skip


def test_a_thrown_hammer() -> None:
    """[CR 301.5, 602.1]"""
    play("Toralf, God of Fury", """
    me: Isamaru, Hound of Konda
    me hand: Toralf, God of Fury
    me lands: 6 Mountain
    cast Toralf's Hammer
    activate Toralf's Hammer -> Isamaru, Hound of Konda
    = Isamaru, Hound of Konda 5/2
    activate Isamaru, Hound of Konda -> opp
    = opp life 17
    = Isamaru, Hound of Konda 2/2
    = me hand Toralf, God of Fury
    """)  # fmt: skip


def test_dead_but_relentless() -> None:
    play("Relentless Dead", """
    me: Relentless Dead
    me hand: Shock
    me graveyard: Walking Corpse
    cast Shock -> Relentless Dead; Walking Corpse; yes; yes
    = me hand Relentless Dead
    = me board Walking Corpse
    = me untapped 16
    """)  # fmt: skip


def test_a_dialogue_instead_of_damage() -> None:
    """[CR 615.5]"""
    play("Sokrates, Athenian Teacher", """
    me: Sokrates, Athenian Teacher; Shivan Dragon
    = Sokrates, Athenian Teacher has hexproof
    activate Sokrates, Athenian Teacher -> Shivan Dragon
    = Sokrates, Athenian Teacher lacks hexproof
    attack Shivan Dragon
    = opp life 20
    = me hand 2 Wastes
    = opp hand 2 Wastes
    """)  # fmt: skip


def test_an_elemental_that_comes_again() -> None:
    """[CR 702.74a, 603.7]"""
    play("Ashling, the Limitless", """
    me: Ashling, the Limitless
    me hand: Air Elemental
    me lands: 5 Plains; Island; Swamp; Mountain; Forest
    cast Air Elemental
    = me untapped 5
    = me graveyard Air Elemental
    = Air Elemental is token
    = Air Elemental has haste
    to opp upkeep -> no
    = me board Ashling, the Limitless
    """)  # fmt: skip


def test_an_elemental_that_stays() -> None:
    play("Ashling, the Limitless", """
    me: Ashling, the Limitless
    me hand: Air Elemental
    me lands: 5 Plains; Island; Swamp; Mountain; Forest
    cast Air Elemental
    to opp upkeep -> yes
    = me board Ashling, the Limitless; Air Elemental
    = Air Elemental lacks haste
    """)  # fmt: skip


# ---- Entering ----


def test_the_words_of_another() -> None:
    """[CR 612.5]"""
    play("Deadpool, Trading Card", """
    me hand: Deadpool, Trading Card
    opp: Serra Angel
    cast Deadpool, Trading Card -> Serra Angel
    = Deadpool, Trading Card has flying
    = Deadpool, Trading Card has vigilance
    = Deadpool, Trading Card 5/3
    = Serra Angel lacks flying
    to opp draw
    = opp life 17
    = me life 20
    """)  # fmt: skip


def test_words_of_his_own() -> None:
    play("Deadpool, Trading Card", """
    me hand: Deadpool, Trading Card
    opp: Serra Angel
    cast Deadpool, Trading Card
    = Serra Angel has flying
    to my draw
    = me life 17
    activate Deadpool, Trading Card
    = opp hand 2 Wastes
    """)  # fmt: skip


def test_many_faces() -> None:
    play("Vizier of Many Faces", """
    me hand: Vizier of Many Faces
    opp: Serra Angel
    cast Vizier of Many Faces -> Serra Angel
    = my Serra Angel 4/4
    = my Serra Angel isnt Zombie
    """)  # fmt: skip


def test_an_embalmed_face() -> None:
    """[CR 702.128b, 707.9b]"""
    play("Vizier of Many Faces", """
    me graveyard: Vizier of Many Faces
    opp: Shivan Dragon
    activate Vizier of Many Faces -> Shivan Dragon
    = my Shivan Dragon 5/5
    = my Shivan Dragon is Zombie
    = my Shivan Dragon is Dragon
    = my Shivan Dragon is white
    = my Shivan Dragon isnt red
    = me exile Vizier of Many Faces
    """)  # fmt: skip


def test_dancers_bring_back_an_enchantment() -> None:
    play("Ghostly Dancers", """
    me hand: Ghostly Dancers
    me graveyard: Glorious Anthem
    cast Ghostly Dancers
    = me hand Glorious Anthem
    """)  # fmt: skip


def test_dancers_open_a_door() -> None:
    """[CR 709.5g]"""
    play("Ghostly Dancers", """
    me hand: Ghostly Dancers; Dazzling Theater
    me lands: 8 Plains
    cast Prop Room
    cast Ghostly Dancers
    = me board Dazzling Theater; Ghostly Dancers; Spirit
    """)  # fmt: skip


def test_one_of_their_creatures() -> None:
    """[CR 707.9b]"""
    play("Benthic Anomaly", """
    me hand: Benthic Anomaly
    opp: Hill Giant; Serra Angel
    cast Benthic Anomaly -> Hill Giant
    = me board Benthic Anomaly; Hill Giant
    = my Hill Giant 3/3
    = my Hill Giant is Eldrazi
    = my Hill Giant isnt Giant
    = my Hill Giant isnt red
    """)  # fmt: skip


def test_all_come_back() -> None:
    """[CR 603.7]"""
    play("Yorion, Sky Nomad", """
    me: Memnite; Elvish Visionary; Hill Giant
    me hand: Yorion, Sky Nomad
    cast Yorion, Sky Nomad -> Memnite; Elvish Visionary
    = me board Yorion, Sky Nomad; Hill Giant
    = me exile Memnite; Elvish Visionary
    to opp upkeep
    = me board Yorion, Sky Nomad; Hill Giant; Memnite; Elvish Visionary
    = me hand Wastes
    """)  # fmt: skip


# ---- Combat ----


def test_a_gambit() -> None:
    """[CR 500.8, 506.4]"""
    play("Illusionist's Gambit", """
    start: opp main
    me hand: Illusionist's Gambit
    opp: Hill Giant
    = me cant cast Illusionist's Gambit
    opp attack Hill Giant ...
    to blocks
    cast Illusionist's Gambit
    = Hill Giant untapped
    to main2
    = me life 20
    = Hill Giant untapped
    """)  # fmt: skip


def test_all_of_them_or_none() -> None:
    """[CR 509.1b]"""
    play("Tromokratis", """
    me: Tromokratis
    opp: Memnite; Hill Giant
    = Tromokratis has hexproof
    attack Tromokratis | Memnite blocks Tromokratis; Hill Giant blocks Tromokratis -> 5 to Memnite
    = opp life 20
    = opp board none
    """)  # fmt: skip


def test_not_only_one_of_them() -> None:
    """[CR 509.1b]"""
    play("Tromokratis", """
    me: Tromokratis
    opp: Memnite; Hill Giant
    attack Tromokratis | Memnite cant block Tromokratis
    = opp life 12
    """)  # fmt: skip


def test_strong_enough_to_turn_one() -> None:
    """[CR 508.3d, 708.8]"""
    play("Ugin's Mastery", """
    me: Ugin's Mastery; Colossal Dreadmaw
    me hand: Memnite
    me library: Hill Giant
    cast Memnite
    = Hill Giant 2/2
    attack Colossal Dreadmaw -> yes
    = Hill Giant 3/3
    """)  # fmt: skip


def test_not_strong_enough() -> None:
    play("Ugin's Mastery", """
    me: Ugin's Mastery; Shivan Dragon
    me hand: Memnite
    me library: Hill Giant
    cast Memnite
    attack Shivan Dragon
    = Hill Giant 2/2
    """)  # fmt: skip


# ---- Counters ----


def test_a_planeswalker_fights() -> None:
    """[CR 205.1b, 306.5b]"""
    play("Luxior, Giada's Gift", """
    me: Luxior, Giada's Gift; Jace Beleren
    activate Luxior, Giada's Gift -> Jace Beleren
    = Jace Beleren isnt planeswalker
    = Jace Beleren is creature
    = Jace Beleren 3/3
    activate Jace Beleren
    = Jace Beleren 5/5
    """)  # fmt: skip


def test_counters_down_the_river() -> None:
    """[CR 122.5]"""
    play("Goldberry, River-Daughter", """
    me: Goldberry, River-Daughter; Hill Giant (+1/+1 2) (charge 1); Memnite
    activate Goldberry, River-Daughter -> Hill Giant
    = Goldberry, River-Daughter +1/+1 1
    = Goldberry, River-Daughter charge 1
    = Hill Giant +1/+1 1
    = Hill Giant charge 0
    to my main
    activate Goldberry, River-Daughter #2 -> Memnite; 2
    = Goldberry, River-Daughter +1/+1 0
    = Memnite +1/+1 1
    = Memnite charge 1
    = me hand 2 Wastes
    """)  # fmt: skip


def test_not_the_kind_it_has() -> None:
    play("Goldberry, River-Daughter", """
    me: Goldberry, River-Daughter (+1/+1 1); Hill Giant (+1/+1 2) (charge 1)
    activate Goldberry, River-Daughter -> Hill Giant
    = Goldberry, River-Daughter +1/+1 1
    = Goldberry, River-Daughter charge 1
    = Hill Giant +1/+1 2
    """)  # fmt: skip


# ---- Everybody at the same time, and one of several cards ----


def test_from_the_ashes() -> None:
    """[CR 608.2e, 701.23h, 701.23i]"""
    play("From the Ashes", """
    me hand: From the Ashes
    opp: 2 Wasteland
    opp library: 2 Forest; Shock
    cast From the Ashes -> yes; Forest; Forest
    = opp graveyard 2 Wasteland
    = opp library 31
    """)  # fmt: skip


def test_no_search_for_ashes() -> None:
    play("From the Ashes", """
    me hand: From the Ashes
    opp: Wasteland; Darksteel Citadel
    opp library: Forest; Shock
    cast From the Ashes -> no
    = opp board Darksteel Citadel
    = opp library 32
    """)  # fmt: skip


def test_a_spell_out_of_exile() -> None:
    """[CR 701.17c]"""
    play("Locke, Treasure Hunter", """
    me: Locke, Treasure Hunter; Leyline of the Void
    me library: Shock
    opp library: Lightning Bolt
    attack Locke, Treasure Hunter
    = opp exile Lightning Bolt
    = me can cast Shock
    cast Lightning Bolt -> opp
    = opp life 15
    = me cant cast Shock
    """)  # fmt: skip


def test_a_spell_out_of_a_graveyard() -> None:
    play("Locke, Treasure Hunter", """
    me: Locke, Treasure Hunter; Leyline of the Void
    me library: Forest
    opp library: Lightning Bolt
    attack Locke, Treasure Hunter
    = me board has Treasure
    to my main
    = me cant cast Lightning Bolt
    """)  # fmt: skip
