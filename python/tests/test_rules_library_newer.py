"""Cards that are played from other places, kicked spells, forced discards, and single lines of cards.

What is expected here was written from the texts, the rulings and the rules, not from the definitions.
"""

import pytest
from combat_texts import new, refused
from test_rules_choices import printed

from mtg_playtest import script


def play(lines: str, *names: str) -> None:
    """One game in the language of the cards' tests, with these printed cards."""
    for name in names:
        printed(name)
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


KAVU, MIND = "Kavu Titan", "Mind Rot"


# ---- Kicked spells ----


def test_a_kicked_spell() -> None:
    """[CR 702.33d]"""
    for said, life in (" -> kicked 2", 22), ("", 20):
        play(
            f"""
          me: Lullmage's Familiar
          me hand: {KAVU}
          cast {KAVU}{said}
          = me life {life}
        """,
            "Lullmage's Familiar",
        )


def test_if_that_spell_was_kicked() -> None:
    for said, life, size in (" -> kicked 2", 19, "4/4"), ("", 20, "3/3"):
        play(
            f"""
          me: Hallar, the Firefletcher
          me hand: {KAVU}
          cast {KAVU}{said}
          = opp life {life}
          = Hallar, the Firefletcher {size}
        """,
            "Hallar, the Firefletcher",
        )


def test_the_first_kicked_spell_costs_less() -> None:
    """[CR 601.2b, 601.2f] It was announced as kicked before its cost is worked out."""
    play(
        f"""
      me lands: 20 Forest
      me: Vine Gecko
      me hand: {KAVU}; {KAVU}; {KAVU}
      cast {KAVU}
      = me untapped 18
      cast {KAVU} -> kicked 2
      = me untapped 14
      cast {KAVU} -> kicked 2
      = me untapped 9
      = Vine Gecko 4/4
    """,
        "Vine Gecko",
    )


# ---- Discarded because of an opponent ----


def test_forced_out_of_the_hand() -> None:
    name = "Guerrilla Tactics"
    play(
        f"""
      me hand: {name}; Shock
      opp hand: {MIND}
      start: opp main
      opp cast {MIND} -> me; opp
      = opp life 16
      = me graveyard {name}; Shock
    """,
        name,
    )
    play(
        f"""
      me hand: {name}; Shock; {MIND}
      cast {MIND} -> me
      = opp life 20
      = me graveyard {name}; {MIND}; Shock
    """,
        name,
    )
    play(f"me hand: {name}\ncast {name} -> opp\n= opp life 18", name)


def test_who_made_them_discard_is_unknown() -> None:
    refused(
        "Draw a card.\nWhen a spell or ability an opponent controls causes you to discard this card, that "
        "player loses 5 life.",
        "Sorcery",
    )


# ---- The Keepers ----


def test_only_as_it_is_activated() -> None:
    """[CR 601.2c, 608.2b]"""
    play(
        """
      me: Keeper of the Light
      opp life: 21
      opp: Keeper of the Light
      opp hand: Shock
      activate Keeper of the Light ...
      opp cast Shock -> opp
      = opp life 19
      = me life 23
    """,
        "Keeper of the Light",
    )
    play("me: Keeper of the Light\n= me cant activate Keeper of the Light", "Keeper of the Light")


def test_the_other_keepers() -> None:
    play(
        """
      me: Keeper of the Mind; Keeper of the Flame; Keeper of the Beasts
      me hand: Shock
      opp hand: Shock; Shock; Shock
      opp life: 21
      opp: Memnite; Memnite; Memnite; Memnite
      activate Keeper of the Mind
      = me hand Shock; Wastes
      = me cant activate Keeper of the Mind
      activate Keeper of the Flame
      = opp life 19
      activate Keeper of the Beasts
      = me count Beast 1
    """,
        "Keeper of the Mind",
        "Keeper of the Flame",
        "Keeper of the Beasts",
    )
    play(
        """
      me: Keeper of the Mind; Keeper of the Beasts
      opp hand: Shock
      opp: Memnite; Memnite
      = me cant activate Keeper of the Mind
      = me cant activate Keeper of the Beasts
    """,
        "Keeper of the Mind",
        "Keeper of the Beasts",
    )


# ---- Played from elsewhere ----


def test_one_creature_spell_of_theirs() -> None:
    play(
        """
      me: Memnite; Whispersteel Dagger (on Memnite)
      me lands: 3 Forest
      opp graveyard: Hill Giant; Ornithopter; Shock; Dryad Arbor
      = me cant cast Ornithopter
      attack Memnite
      = me cant cast Hill Giant
      = me cant cast Shock
      = me cant cast Dryad Arbor
      cast Ornithopter
      = me board has Ornithopter
    """,
        "Whispersteel Dagger",
    )
    play(
        """
      me: Memnite; Whispersteel Dagger (on Memnite)
      me lands: 4 Forest
      opp graveyard: Hill Giant; Ornithopter
      attack Memnite
      cast Hill Giant
      = me board has Hill Giant
      = me cant cast Ornithopter
    """,
        "Whispersteel Dagger",
    )


def test_one_spell_each_turn_from_the_trove() -> None:
    trove = "Hedonist's Trove"
    play(
        f"""
      me hand: {trove}
      opp graveyard: Shock; Ornithopter; Forest
      cast {trove} -> opp
      = opp exile Forest; Ornithopter; Shock
      cast Ornithopter
      = me board has Ornithopter
      = me cant cast Shock
      play Forest
    """,
        trove,
    )


def test_with_the_ability_it_was_given() -> None:
    """[CR 702.190a] Only for that cost, so only when a blocker isn't there for one that attacks."""
    name = new(
        "Lending Class",
        "Creature cards in your graveyard have sneak {3}{B}.\nYou may cast creature spells from your "
        "graveyard using their sneak abilities.",
        "Enchantment",
    )
    play(f"""
      me: {name}; Memnite
      me graveyard: Hill Giant; Shock
      = me cant cast Hill Giant
      attack Memnite ...
      to blocks
      = me cant cast Shock
      cast Hill Giant
      = me board has Hill Giant
      = Hill Giant tapped
      = me hand Memnite
    """)


def test_only_what_was_cast_enters() -> None:
    raise_ = new(
        "Test Rise",
        "Return target creature card from your graveyard to the battlefield.",
        "Sorcery",
    )
    make = new("Test Make", "Create a 1/1 white Soldier creature token.", "Sorcery")
    play(
        f"""
      me: Containment Priest
      me hand: Memnite; {raise_}; {make}
      me graveyard: Hill Giant
      cast Memnite
      = me board has Memnite
      cast {raise_} -> Hill Giant
      = me exile Hill Giant
      cast {make}
      = me count Soldier 1
    """,
        "Containment Priest",
    )


def test_saddled_for_the_first_time() -> None:
    name = "Stubborn Burrowfiend"
    play(
        f"""
      me: {name}; Hill Giant; Grizzly Bears
      me library: Memnite; Shock; Ornithopter; Ornithopter
      activate {name} -> Hill Giant
      = {name} 3/3
      = me graveyard Memnite; Shock
      activate {name} -> Grizzly Bears
      = {name} 3/3
      = me graveyard Memnite; Shock
    """,
        name,
    )


# ---- What was spent ----


def test_snow_that_was_spent() -> None:
    for lands, tapped in ("5 Snow-Covered Island", True), ("5 Island", False):
        play(
            f"""
          me lands: {lands}
          me hand: Berg Strider
          opp: Memnite
          cast Berg Strider -> Memnite
          to opp main
          = Memnite {"tapped" if tapped else "untapped"}
        """,
            "Berg Strider",
        )


def test_snow_mana_back() -> None:
    play(
        """
      me lands: 2 Snow-Covered Mountain; Mountain
      me hand: Tundra Fumarole; Mind Stone
      opp: Hill Giant
      cast Tundra Fumarole -> Hill Giant
      = opp graveyard Hill Giant
      cast Mind Stone
      = me board has Mind Stone
    """,
        "Tundra Fumarole",
    )


def test_without_colored_mana() -> None:
    play(
        """
      me: Void Mirror
      me hand: Memnite; Llanowar Elves
      cast Memnite
      = me graveyard Memnite
      cast Llanowar Elves
      = me board has Llanowar Elves
    """,
        "Void Mirror",
    )


def test_colors_of_mana_spent() -> None:
    play(
        """
      me: Wildgrowth Archaic (+1/+1 2); Magmablood Archaic (+1/+1 2)
      me hand: Bear Cub; Memnite; Lightning Helix
      cast Memnite
      = Memnite 1/1
      cast Lightning Helix -> opp
      = Memnite 3/1
      = me life 23
    """,
        "Wildgrowth Archaic",
        "Magmablood Archaic",
    )
    play(
        """
      me: Wildgrowth Archaic (+1/+1 2)
      me hand: Watchwolf
      cast Watchwolf
      = Watchwolf 5/5
      = Watchwolf +1/+1 2
    """,
        "Wildgrowth Archaic",
    )


def test_white_or_blue_instants() -> None:
    play(
        """
      me: Mindsparker
      opp hand: Opt; Shock; Memnite; Raise the Alarm
      start: opp main
      opp cast Opt
      = opp life 18
      opp cast Shock -> opp
      = opp life 16
      opp cast Raise the Alarm
      = opp life 14
    """,
        "Mindsparker",
    )


# ---- Lines of single cards ----


def test_their_hand_is_yours() -> None:
    """Sen Triplets."""
    play(
        """
      start: my upkeep
      me: Sen Triplets
      opp: Llanowar Elves
      opp hand: Shock; Forest; Memnite
      resolve
      = opp cant cast Shock
      = opp cant activate Llanowar Elves
      cast Shock -> opp
      = opp life 18
      to main
      play Forest
      cast Memnite
      = me board has Memnite
      = opp hand none
    """,
        "Sen Triplets",
    )


def test_the_top_of_their_library() -> None:
    """Xanathar: any color, and also lands."""
    play(
        """
      start: my upkeep
      me: Xanathar, Guild Kingpin
      me lands: 4 Forest
      opp library: Hill Giant; Island
      opp hand: Shock
      resolve
      = opp cant cast Shock
      to main
      cast Hill Giant
      = me board has Hill Giant
      play Island
    """,
        "Xanathar, Guild Kingpin",
    )


def test_counters_that_become_elementals() -> None:
    for counters, made in (5, 5), (4, 0):
        play(
            f"""
          start: my upkeep
          me: Lightning Coils (charge {counters})
          resolve
          = me count Elemental {made}
          to end
          = me count Elemental 0
        """,
            "Lightning Coils",
        )


def test_two_cards_of_one_graveyard() -> None:
    """[CR 702.24a] Jötun Grunt: one of each isn't enough."""
    name = "Jötun Grunt"
    for theirs, kept in ("Shock; Opt", True), ("Shock", False):
        play(
            f"""
          start: my upkeep
          me: {name}
          me graveyard: Memnite
          opp graveyard: {theirs}
          resolve
          = me board {name if kept else "none"}
          = opp graveyard {"none" if kept else "Shock"}
        """,
            name,
        )


def test_all_but_the_first_they_draw() -> None:
    """Notion Thief."""
    play(
        """
      me: Notion Thief
      start: opp upkeep
      opp hand: Divination
      to opp main
      = opp hand Divination; Wastes
      = me hand none
      opp cast Divination
      = opp hand Wastes
      = me hand Wastes; Wastes
    """,
        "Notion Thief",
    )


def test_only_the_top_four() -> None:
    """Aven Mindcensor."""
    for library, found in (
        ("Shock; Shock; Shock; Hill Giant", True),
        ("Shock; Shock; Shock; Shock; Hill Giant", False),
    ):
        name = new(
            "Test Fetch",
            "Search your library for a creature card, put it onto the battlefield, then shuffle.",
            "Sorcery",
        )
        play(
            f"""
          me: Aven Mindcensor
          start: opp main
          opp hand: {name}
          opp library: {library}
          opp cast {name}{" -> Hill Giant" if found else ""}
          = opp board {"Hill Giant" if found else "none"}
        """,
            "Aven Mindcensor",
        )


def test_your_own_main_phase() -> None:
    """Code of Constraint."""
    play(
        """
      me hand: Code of Constraint
      opp: Hill Giant
      cast Code of Constraint -> Hill Giant
      = Hill Giant -1/3
      = Hill Giant tapped
      = me hand Wastes
      to opp main
      = Hill Giant tapped
    """,
        "Code of Constraint",
    )
    play(
        """
      start: opp main
      me hand: Code of Constraint
      opp: Hill Giant
      cast Code of Constraint -> Hill Giant
      = Hill Giant untapped
    """,
        "Code of Constraint",
    )


def test_no_draw_step() -> None:
    """Fasting."""
    for said, hand, life, board in ("yes", "none", 22, "Fasting"), ("no", "Wastes", 20, "none"):
        play(
            f"""
          start: my upkeep
          me: Fasting
          resolve
          to main -> {said}
          = me hand {hand}
          = me life {life}
          = me board {board}
        """,
            "Fasting",
        )


def test_white_mana_for_life() -> None:
    """Flash Conscription."""
    for lands, life in ("5 Mountain; Plains", 23), ("6 Mountain", 20):
        play(
            f"""
          me lands: {lands}
          me hand: Flash Conscription
          opp: Hill Giant (tapped)
          cast Flash Conscription -> Hill Giant
          attack Hill Giant
          = opp life 17
          = me life {life}
        """,
            "Flash Conscription",
        )


def test_a_spawn_that_was_paid_for() -> None:
    """Primeval Spawn."""
    spawn, raise_ = "Primeval Spawn", "Test Rise"
    new(raise_, "Return target creature card from your graveyard to the battlefield.", "Sorcery")
    free = new(
        "Test Free",
        "You may cast a creature spell from your hand without paying its mana cost.",
        "Sorcery",
    )
    play(
        f"""
      me hand: {spawn}; {raise_}; {free}; {spawn}
      me graveyard: {spawn}
      cast {raise_} -> {spawn}
      = me exile {spawn}
      cast {free} -> {spawn}
      = me exile {spawn}; {spawn}
      cast {spawn}
      = me board {spawn}
    """,
        spawn,
    )


def test_ten_mana_among_ten_cards() -> None:
    spawn = "Primeval Spawn"
    play(
        f"""
      me: {spawn}
      me hand: Murder
      me library: Hill Giant; Hill Giant; Hill Giant; Memnite; Forest
      cast Murder -> {spawn}; Hill Giant; Hill Giant; Memnite; Memnite; Hill Giant; Hill Giant
      = me board Hill Giant; Hill Giant; Memnite
      = me exile has Forest
    """,
        spawn,
    )


def test_kinds_of_creatures() -> None:
    """Valiant Changeling, Hoshi Sato and Sarek. [CR 205.3m]"""
    play(
        """
      me: Llanowar Elves; Grizzly Bears
      me hand: Valiant Changeling
      cast Valiant Changeling
      = me untapped 16
    """,
        "Valiant Changeling",
    )
    play(
        """
      me: Universal Automaton
      me hand: Valiant Changeling
      cast Valiant Changeling
      = me untapped 18
    """,
        "Valiant Changeling",
    )


def test_a_card_for_every_five() -> None:
    sarek = "Sarek, Federation Ambassador"
    play(f"me: {sarek}; Llanowar Elves; Grizzly Bears\nto combat\n= me hand Wastes", sarek)
    play(f"me: {sarek}; Llanowar Elves\nto combat\n= me hand none\n= Llanowar Elves 1/1", sarek)


def test_a_sentry_that_wakes() -> None:
    """Veiled Sentry: no enchantment any more. [CR 205.1a]"""
    play(
        """
      start: opp main
      me: Veiled Sentry
      opp hand: Hill Giant; Memnite
      opp cast Hill Giant
      = Veiled Sentry 4/4
      = Veiled Sentry isnt enchantment
      opp cast Memnite
      = Veiled Sentry 4/4
    """,
        "Veiled Sentry",
    )


def test_twins() -> None:
    """Stangg."""
    for killed in "Stangg", "Stangg Twin":
        play(
            f"""
          me hand: Stangg; Murder
          cast Stangg
          = me board Stangg; Stangg Twin
          = Stangg Twin 3/4
          cast Murder -> {killed}
          = me board none
          = me graveyard Murder; Stangg
        """,
            "Stangg",
        )


def test_under_their_control() -> None:
    """Yavimaya Dryad."""
    play(
        """
      me hand: Yavimaya Dryad
      opp lands: none
      me library: Shock; Forest
      cast Yavimaya Dryad -> opp; yes; Forest
      = opp count Forest 1
    """,
        "Yavimaya Dryad",
    )


def test_a_card_with_morph() -> None:
    """Dermoplasm."""
    name = "Dermoplasm"
    play(
        f"""
      me hand: {name}; Battering Craghorn; Hill Giant
      cast {name} #2
      activate {name} -> Battering Craghorn
      = me board Battering Craghorn
      = me hand {name}; Hill Giant
    """,
        name,
    )


def test_the_dead_are_exiled() -> None:
    """Wight."""
    play(
        """
      me: Wight
      opp: Memnite
      start: opp main
      opp attack Memnite | Wight blocks Memnite
      = opp exile Memnite
      = me count Zombie 2
    """,
        "Wight",
    )


def test_spells_and_abilities_of_that_name() -> None:
    """Kai Winn."""
    name = "Kai Winn, Faithless Leader"
    play(
        f"""
      me hand: {name}
      opp: Llanowar Elves; Mind Stone
      opp hand: Llanowar Elves; Shock
      cast {name} -> Llanowar Elves
      to opp main
      = opp life 20
      opp cast Shock -> me
      = opp life 20
      opp activate Llanowar Elves
      = opp life 17
      opp cast Llanowar Elves
      = opp life 14
    """,
        name,
    )


def test_what_else_it_could_target() -> None:
    """Captured by the Consulate."""
    name = "Captured by the Consulate"
    play(
        f"""
      me: Memnite
      me hand: {name}
      opp: Hill Giant
      opp hand: Shock
      cast {name} -> Hill Giant
      to opp main
      opp cast Shock -> Memnite
      = Hill Giant damage 2
      = me board has Memnite
    """,
        name,
    )


def test_another_permanent() -> None:
    """Saw."""
    play(
        """
      me: Memnite; Saw (on Memnite)
      me lands: Forest
      attack Memnite -> yes
      = me board Memnite; Saw
      = me hand Wastes
    """,
        "Saw",
    )
    play("me: Memnite; Saw (on Memnite)\nme lands: none\nattack Memnite\n= me hand none", "Saw")


def test_of_the_same_mana_value() -> None:
    """Skyfire Kirin."""
    spirit = new("Test Spirit", "Flying", "Creature — Spirit", mana_cost="{3}{R}")
    play(
        f"""
      me: Skyfire Kirin
      me hand: {spirit}
      opp: Hill Giant; Memnite
      cast {spirit} -> Hill Giant; yes
      = me board has Hill Giant
      = opp board Memnite
    """,
        "Skyfire Kirin",
    )


def test_what_convoke_does() -> None:
    """Joyful Stormsculptor."""
    play(
        """
      me: Joyful Stormsculptor
      me hand: Stoke the Flames; Shock
      cast Shock -> opp
      = opp life 18
      cast Stoke the Flames -> opp
      = opp life 13
    """,
        "Joyful Stormsculptor",
    )


def test_the_only_creature_it_targets() -> None:
    """Loki, God of Lies."""
    name = "Loki, God of Lies"
    play(
        f"""
      me: {name}
      me hand: Giant Growth; Shock
      opp: Hill Giant (tapped)
      cast Shock -> opp
      = opp board Hill Giant
      cast Giant Growth -> Hill Giant
      = me board has Hill Giant
      = Hill Giant untapped
      = Hill Giant has haste
    """,
        name,
    )


def test_the_name_of_the_top_card() -> None:
    """Petra Sphinx."""
    for named, hand, grave in ("Shock", "Shock", "none"), ("Opt", "none", "Shock"):
        play(
            f"""
          me: Petra Sphinx
          me library: Shock
          activate Petra Sphinx -> me; {named}
          = me hand {hand}
          = me graveyard {grave}
        """,
            "Petra Sphinx",
        )


def test_a_hero_in_another_body() -> None:
    """Superior Spider-Man."""
    name = "Superior Spider-Man"
    play(
        f"""
      me hand: {name}
      opp graveyard: Serra Angel; Shock
      cast {name} -> Serra Angel
      = {name} 4/4
      = {name} has flying
      = {name} is Angel
      = {name} is Hero
      = opp exile Serra Angel
    """,
        name,
    )


def test_as_much_as_its_mana_value() -> None:
    """Kentaro: any mana."""
    name = "Kentaro, the Smiling Cat"
    samurai = "Mothrider Samurai"
    play(
        f"""
      me: {name}
      me lands: 4 Island
      me hand: {samurai}; Hill Giant
      = me cant cast Hill Giant
      cast {samurai}
      = me board has {samurai}
      = me untapped 0
    """,
        name,
    )


def test_fewer_creatures_than_each_opponent() -> None:
    """Even the Odds."""
    for mine, theirs, can in ("none", "Memnite", True), ("Memnite", "Memnite", False):
        play(
            f"""
          me: {mine}
          opp: {theirs}
          me hand: Even the Odds
          = me {"can" if can else "cant"} cast Even the Odds
        """,
            "Even the Odds",
        )


def test_a_storm_that_grows() -> None:
    """Lightning Storm: whoever discards a land chooses."""
    play(
        """
      me hand: Lightning Storm; Forest
      opp hand: Forest
      cast Lightning Storm -> opp ...
      activate Lightning Storm -> opp
      = opp life 15
    """,
        "Lightning Storm",
    )


def test_what_was_delved() -> None:
    """Murktide Regent."""
    name = "Murktide Regent"
    play(
        f"""
      me lands: 4 Island
      me hand: {name}
      me graveyard: Shock; Opt; Memnite
      cast {name}
      = {name} 5/5
    """,
        name,
    )


def test_a_goat_that_is_passed_around() -> None:
    name = "Oft-Nabbed Goat"
    play(
        f"""
      me: {name}
      = me cant activate {name}
      to opp main
      opp activate {name}
      = opp board {name}
      = {name} -1/-1 1
      = opp cant activate {name}
    """,
        name,
    )


def test_body_and_soul() -> None:
    """Soul Separator."""
    play(
        """
      me: Soul Separator
      me graveyard: Serra Angel
      activate Soul Separator -> Serra Angel
      = me exile Serra Angel
      = Serra Angel 1/1
      = Serra Angel is Spirit
      = Serra Angel is Angel
      = Zombie 4/4
    """,
        "Soul Separator",
    )


def test_as_many_as_in_their_hand() -> None:
    """Bargaining Table."""
    play(
        """
      me: Bargaining Table
      opp hand: Shock; Opt; Memnite
      activate Bargaining Table
      = me untapped 17
      = me hand Wastes
    """,
        "Bargaining Table",
    )
    play(
        """
      me: Bargaining Table
      me lands: 2 Forest
      opp hand: Shock; Opt; Memnite
      = me cant activate Bargaining Table
    """,
        "Bargaining Table",
    )


def test_other_spells_of_this_turn() -> None:
    """Storm Entity, also those cast after it."""
    play(
        """
      me hand: Storm Entity; Shock; Memnite
      cast Memnite
      cast Storm Entity ...
      cast Shock -> opp ...
      resolve
      = Storm Entity 3/3
    """,
        "Storm Entity",
    )


def test_an_equipment_for_the_exerted() -> None:
    """Rohirrim Chargers."""
    play(
        """
      me: Rohirrim Chargers
      me library: Shock; Bonesplitter; Opt
      attack Rohirrim Chargers -> yes
      = me board Bonesplitter; Rohirrim Chargers
      = opp life 14
    """,
        "Rohirrim Chargers",
    )


def test_plotted_out_of_their_libraries() -> None:
    """Mohiam."""
    name = "Mohiam, Imperial Truthsayer"
    play(
        f"""
      me: {name}
      me library: Forest
      opp library: Hill Giant
      to end -> yes; me; opp
      = me life 20
      = opp life 16
      = opp exile Hill Giant
      to opp main
      opp cast Hill Giant
      = opp board Hill Giant
    """,
        name,
    )


def test_since_your_last_turn() -> None:
    name = new(
        "Test Queen",
        "At the beginning of your upkeep, if you haven't been dealt combat damage since your last turn, you "
        "draw a card and you lose 1 life.",
        "Enchantment",
    )
    for attacked, hand in (True, "Wastes"), (False, "2 Wastes"):
        lines = f"start: opp main\nme: {name}\nopp: Memnite\n"
        lines += "opp attack Memnite\n" if attacked else ""
        play(f"{lines}to my main\n= me life 19\n= me hand {hand}")


def test_lands_come_back_tapped() -> None:
    """Silver Surfer."""
    name = "Silver Surfer, Cosmic Voyager"
    play(
        f"""
      me hand: {name}
      me: Memnite; Ancient Den
      cast {name} -> Memnite; Ancient Den
      = me exile Ancient Den; Memnite
      to end
      = me board Ancient Den; Memnite; {name}
      = Ancient Den tapped
      = Memnite untapped
    """,
        name,
    )


def test_one_more_mana_value() -> None:
    """Sidisi."""
    name = "Sidisi, Regent of the Mire"
    play(
        f"""
      me: {name}; Grizzly Bears
      me graveyard: Memnite; Hill Giant; Trained Armodon; Shock
      activate {name} -> Trained Armodon
      = me board has Trained Armodon
      = me board lacks Grizzly Bears
    """,
        name,
    )
    play(f"me: {name}; Memnite\nme graveyard: Memnite\n= me cant activate {name}", name)


def test_a_spell_in_exchange() -> None:
    """Synthesis Pod: the first card of theirs that costs one more. [CR 202.3b]"""
    play(
        """
      me: Synthesis Pod
      me hand: Grizzly Bears
      opp library: Shock; Memnite; Divination; Hill Giant
      cast Grizzly Bears ...
      activate Synthesis Pod -> opp; Divination
      = me exile Grizzly Bears
      = me hand 2 Wastes
      = opp graveyard Divination
    """,
        "Synthesis Pod",
    )


def test_encore_for_its_mana_value() -> None:
    name = "Sliver Gravemother"
    play(
        f"""
      me: {name}
      me graveyard: Muscle Sliver; Grizzly Bears
      = me cant activate Grizzly Bears
      activate Muscle Sliver
      = me exile Muscle Sliver
      = me count Muscle Sliver 1
      = me untapped 18
    """,
        name,
    )


def test_an_escape_for_a_turn() -> None:
    """Desdemona."""
    name = "Desdemona, Freedom's Edge"
    play(
        f"""
      me: {name}
      me graveyard: Trained Armodon; Shock; Opt; Shivan Dragon
      = me cant cast Trained Armodon
      attack {name} -> Trained Armodon
      cast Trained Armodon -> Shock; Opt
      = me board has Trained Armodon
      = me exile Opt; Shock
      = me graveyard Shivan Dragon
    """,
        name,
    )


def test_three_counters_as_well() -> None:
    """Dawnhand Dissident: from any of your creatures, and mana."""
    name = "Dawnhand Dissident"
    play(
        f"""
      me: {name}; Hill Giant (+1/+1 6)
      me graveyard: Grizzly Bears
      activate {name} #2 -> Grizzly Bears; Hill Giant
      = me exile Grizzly Bears
      cast Grizzly Bears
      = me board has Grizzly Bears
      = Hill Giant +1/+1 1
      = me untapped 18
    """,
        name,
    )


def test_by_chance_one_of_two() -> None:
    """Mysterious Stranger."""
    name = "Mysterious Stranger"
    play(
        f"""
      me hand: {name}
      me graveyard: Shock; Memnite
      opp graveyard: Shock
      opp life: 9
      cast {name} -> Shock; Shock; Shock; opp
      = me exile Shock
      = opp exile Shock
      = opp life 7
      = opp graveyard none
    """,
        name,
    )
    play(
        f"""
      me hand: {name}
      me graveyard: Shock; Memnite
      cast {name}
      = me exile Shock
      = opp life 20
    """,
        name,
    )


def test_plotted_from_the_top() -> None:
    """Fblthp. [CR 702.170f]"""
    name = "Fblthp, Lost on the Range"
    play(
        f"""
      me: {name}
      me library: Hill Giant; Ancient Den
      activate Hill Giant
      = me exile Hill Giant
      = me untapped 16
      = me cant cast Hill Giant
      = me cant activate Ancient Den
    """,
        name,
    )


def test_red_and_white_moons() -> None:
    """Moonhold."""
    for lands, land, creature in (
        ("3 Mountain", False, True),
        ("3 Plains", True, False),
        ("2 Mountain; Plains", False, False),
    ):
        play(
            f"""
          start: opp main
          me lands: {lands}
          me hand: Moonhold
          opp hand: Forest; Memnite; Shock
          cast Moonhold -> opp
          = opp {"can" if land else "cant"} play Forest
          = opp {"can" if creature else "cant"} cast Memnite
          = opp can cast Shock
        """,
            "Moonhold",
        )


def test_creatures_of_one_type() -> None:
    """Selective Snare."""
    play(
        """
      me hand: Selective Snare
      opp: Llanowar Elves; Elvish Mystic; Hill Giant
      cast Selective Snare -> 2; Llanowar Elves; Elvish Mystic
      = opp board Hill Giant
      = opp hand Elvish Mystic; Llanowar Elves
    """,
        "Selective Snare",
    )


def test_no_more_counters() -> None:
    """Divine Intervention: nobody wins. [CR 104.4b]"""
    name = "Divine Intervention"
    for counters, end in (1, "= me lost\n= opp lost"), (2, f"= {name} intervention 1"):
        play(
            f"""
          start: opp main
          me: {name} (intervention {counters})
          to my upkeep
          resolve
          {end}
        """,
            name,
        )


@pytest.mark.parametrize(
    "text",
    [
        "Whenever ~ becomes the target of a spell, if that spell was kicked, draw a card.",
        "{T}: Choose target opponent who has more cards in hand than you do. Draw a card. ~ is blue as you activate this ability.",
        "Whenever you cast a white or legendary instant or sorcery spell, draw a card.",
    ],
)
def test_what_stays_refused(text: str) -> None:
    refused(text)
