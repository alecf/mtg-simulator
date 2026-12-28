"""Cards that are played a great deal and that nothing else is like (`mtg_cards.rules.lines_doubling_and_copying`).

Played as the texts and the rules say, in the language of the cards' tests.
"""

from test_rules_choices import printed

from mtg_playtest import script


def play(card: str, lines: str) -> None:
    printed(card)
    (test,) = script.tests_in("- game\n" + lines)
    assert script.run(test) is None


# ---- Entering as a copy ----


def test_a_mirror_for_one_turn() -> None:
    """[CR 611.2, 707.4]"""
    play("Cursed Mirror", """
    me hand: Cursed Mirror
    opp: Serra Angel
    cast Cursed Mirror -> Serra Angel
    = my Serra Angel 4/4
    = my Serra Angel has haste
    attack my Serra Angel
    = opp life 16
    to opp upkeep
    = me board Cursed Mirror
    = Cursed Mirror isnt creature
    """)  # fmt: skip


def test_a_mirror_of_nothing() -> None:
    play("Cursed Mirror", """
    me hand: Cursed Mirror
    cast Cursed Mirror
    = me board Cursed Mirror
    """)  # fmt: skip


def test_sakashima_keeps_what_she_has() -> None:
    """[CR 707.9a, 704.5j]"""
    play("Sakashima of a Thousand Faces", """
    me: Isamaru, Hound of Konda
    me hand: Sakashima of a Thousand Faces
    cast Sakashima of a Thousand Faces -> Isamaru, Hound of Konda
    = me count Isamaru, Hound of Konda 2
    = me graveyard none
    """)  # fmt: skip


# ---- Casting and playing ----


def test_what_they_find_is_yours() -> None:
    """[CR 701.23, 614.6]"""
    play("Opposition Agent", """
    start: opp main
    me: Opposition Agent
    opp hand: Demonic Tutor
    opp library: Hill Giant; Shock
    opp cast Demonic Tutor -> Hill Giant
    = opp hand none
    = opp exile Hill Giant
    to my main
    cast Hill Giant
    = me board Opposition Agent; Hill Giant
    """)  # fmt: skip


def test_any_color_for_what_they_found() -> None:
    """[CR 609.4b]"""
    play("Opposition Agent", """
    start: opp main
    me: Opposition Agent
    me lands: 4 Forest
    opp hand: Demonic Tutor
    opp library: Hill Giant; Shock
    opp cast Demonic Tutor -> Hill Giant
    to my main
    cast Hill Giant
    = me board Opposition Agent; Hill Giant
    """)  # fmt: skip


def test_your_own_search_is_yours() -> None:
    play("Opposition Agent", """
    me: Opposition Agent
    me hand: Demonic Tutor
    me library: Hill Giant; Shock
    cast Demonic Tutor -> Hill Giant
    = me hand Hill Giant
    """)  # fmt: skip


def test_one_of_each_type() -> None:
    play("Muldrotha, the Gravetide", """
    me: Muldrotha, the Gravetide
    me graveyard: Hill Giant; Memnite; Glorious Anthem; Island; Shock
    me lands: 11 Plains; Mountain
    = me cant cast Shock
    cast Hill Giant
    = me can cast Memnite
    = me can cast Glorious Anthem
    play Island
    cast Glorious Anthem
    cast Memnite
    = me graveyard Shock
    """)  # fmt: skip


def test_two_creatures_are_one_too_many() -> None:
    play("Muldrotha, the Gravetide", """
    me: Muldrotha, the Gravetide
    me graveyard: Hill Giant; Grizzly Bears
    cast Hill Giant
    = me cant cast Grizzly Bears
    """)  # fmt: skip


def test_muldrotha_only_in_your_turn() -> None:
    play("Muldrotha, the Gravetide", """
    start: opp main
    me: Muldrotha, the Gravetide; Leyline of Anticipation
    me graveyard: Hill Giant
    = me cant cast Hill Giant
    """)  # fmt: skip


# ---- Mana ----


def test_the_throne_pays_for_one_color() -> None:
    """[CR 106.6, 602.1b]"""
    play("Throne of Eldraine", """
    me hand: Throne of Eldraine; Hill Giant; Serra Angel
    me lands: 8 Plains
    cast Throne of Eldraine -> white
    = me untapped 3
    = me can activate Throne of Eldraine #2
    = me can cast Serra Angel
    = me cant cast Hill Giant
    activate Throne of Eldraine
    = me hand Hill Giant; Serra Angel; 2 Wastes
    """)  # fmt: skip


def test_the_throne_draws_for_one_color() -> None:
    play("Throne of Eldraine", """
    me hand: Throne of Eldraine
    me lands: 8 Plains
    cast Throne of Eldraine -> blue
    = me cant activate Throne of Eldraine #2
    """)  # fmt: skip


def test_twice_the_mana() -> None:
    play("Doubling Cube", """
    me: Doubling Cube; 2 Gilded Lotus
    me hand: Shivan Dragon
    me lands: Forest
    activate Gilded Lotus -> red
    activate Gilded Lotus -> red
    activate Doubling Cube
    cast Shivan Dragon
    = me board has Shivan Dragon
    """)  # fmt: skip


def test_their_abilities_and_any_color() -> None:
    """[CR 609.4b, 613.1f]"""
    play("Drana and Linvala", """
    me: Drana and Linvala
    me lands: 2 Plains
    opp: Shivan Dragon
    = opp cant activate Shivan Dragon
    activate Drana and Linvala
    activate Drana and Linvala
    = Drana and Linvala 5/4
    """)  # fmt: skip


# ---- Copies of spells and abilities ----


def test_one_more_copy() -> None:
    """[CR 707.10]"""
    play("Twinning Staff", """
    me: Twinning Staff
    me hand: Shock; Twincast
    cast Shock -> opp ...
    cast Twincast -> Shock; opp; opp
    = opp life 14
    """)  # fmt: skip


def test_the_staff_with_itself() -> None:
    play("Twinning Staff", """
    me: Twinning Staff
    me hand: Shock
    opp: Hill Giant; Memnite
    cast Shock -> opp ...
    activate Twinning Staff #1 -> Shock; Hill Giant; Memnite
    = opp life 18
    = Hill Giant damage 2
    = opp graveyard Memnite
    """)  # fmt: skip


def test_no_more_of_an_ability() -> None:
    play("Twinning Staff", """
    me: Twinning Staff; Strionic Resonator; Guttersnipe
    me hand: Shock
    cast Shock -> opp ...
    activate Strionic Resonator
    = opp life 14
    """)  # fmt: skip


def test_the_first_with_a_treasure() -> None:
    """[CR 702.85a]"""
    play("Rain of Riches", """
    me hand: Rain of Riches; Grizzly Bears; Hill Giant
    me lands: 7 Mountain; 2 Forest
    me library: Memnite
    cast Rain of Riches
    = me count Treasure 2
    cast Grizzly Bears
    = me board lacks Memnite
    cast Hill Giant -> Memnite
    = me count Treasure 0
    = me board has Memnite
    """)  # fmt: skip


def test_firebending_twice() -> None:
    """[CR 603.3b, 707.10]"""
    play("Firebender Ascension", """
    me: Firebender Ascension (quest 3); Goblin Guide (tapped); Hellrider
    attack Hellrider -> yes
    = Firebender Ascension quest 4
    = opp life 15
    """)  # fmt: skip


def test_what_enters_for_them_works_for_you_too() -> None:
    play("Aboleth Spawn", """
    start: opp main
    me: Aboleth Spawn
    opp hand: Elvish Visionary
    opp cast Elvish Visionary -> yes
    = opp hand Wastes
    = me hand Wastes
    """)  # fmt: skip


def test_your_own_isnt_copied() -> None:
    play("Aboleth Spawn", """
    me: Aboleth Spawn
    me hand: Elvish Visionary
    cast Elvish Visionary
    = me hand Wastes
    """)  # fmt: skip


def test_deaths_for_the_one_who_holds_the_blade() -> None:
    """[CR 603.2d]"""
    play("The Masamune", """
    me: Blood Artist; The Masamune (on Blood Artist); Memnite
    me hand: Shock
    cast Shock -> Memnite; opp; opp
    = opp life 18
    = me life 22
    """)  # fmt: skip


# ---- Turns ----


def test_emrakul_takes_their_turn() -> None:
    """[CR 724.1, 500.7]"""
    play("Emrakul, the Promised End", """
    me hand: Emrakul, the Promised End
    me graveyard: Shock; Memnite; Island
    cast Emrakul, the Promised End
    = me untapped 11
    = me board Emrakul, the Promised End
    to opp main
    to opp upkeep
    = me hand none
    = opp hand Wastes
    to my main
    = me hand Wastes
    = opp hand 2 Wastes
    """)  # fmt: skip


# ---- Tokens ----


def test_another_one_like_it() -> None:
    play("Yenna, Redtooth Regent", """
    me: Yenna, Redtooth Regent; Glorious Anthem
    activate Yenna, Redtooth Regent -> Glorious Anthem
    = me count Glorious Anthem 2
    = Yenna, Redtooth Regent tapped
    = Yenna, Redtooth Regent 6/6
    """)  # fmt: skip


def test_not_if_there_are_two() -> None:
    """[CR 201.2a]"""
    play("Yenna, Redtooth Regent", """
    me: Yenna, Redtooth Regent; Glorious Anthem; Glorious Anthem
    = me cant activate Yenna, Redtooth Regent
    """)  # fmt: skip


def test_an_aura_untaps_yenna() -> None:
    play("Yenna, Redtooth Regent", """
    me: Yenna, Redtooth Regent; Rancor (on Yenna, Redtooth Regent)
    activate Yenna, Redtooth Regent -> Rancor
    = me count Rancor 2
    = Yenna, Redtooth Regent untapped
    """)  # fmt: skip


def test_a_second_weapon_for_a_turn() -> None:
    """[CR 707.9a, 118.7]"""
    play("Firion, Wild Rose Warrior", """
    me: Firion, Wild Rose Warrior
    me hand: Loxodon Warhammer
    me lands: 4 Island
    cast Loxodon Warhammer
    = me count Loxodon Warhammer 2
    = me untapped 1
    activate Loxodon Warhammer -> Firion, Wild Rose Warrior
    = Firion, Wild Rose Warrior 6/3
    = Firion, Wild Rose Warrior has haste
    to opp upkeep
    = me count Loxodon Warhammer 1
    """)  # fmt: skip


def test_delina_rolls() -> None:
    """Whatever she rolls, there is a token, and they are gone after combat."""
    play("Delina, Wild Mage", """
    me: Delina, Wild Mage; Hill Giant
    attack Delina, Wild Mage -> Hill Giant ...
    resolve
    = me count Hill Giant 2
    = my Hill Giant isnt token
    to main2
    = me count Hill Giant 1
    """)  # fmt: skip


# ---- Spells ----


def test_counted_and_gone() -> None:
    play("Ripples of Potential", """
    me: Hill Giant (+1/+1 1); Memnite
    opp: Serra Angel (+1/+1 1)
    me hand: Ripples of Potential
    cast Ripples of Potential -> Hill Giant; Hill Giant
    = me board Memnite
    = Serra Angel +1/+1 1
    to opp main
    to my upkeep
    = Hill Giant +1/+1 2
    """)  # fmt: skip


def test_a_cyberman() -> None:
    """[CR 708.2]"""
    play("Cyber Conversion", """
    me hand: Cyber Conversion
    opp: Serra Angel
    cast Cyber Conversion -> Serra Angel
    = Serra Angel 2/2
    = Serra Angel is Cyberman
    = Serra Angel is artifact
    = Serra Angel lacks flying
    """)  # fmt: skip


# ---- All at once ----


def test_copies_of_all_tokens() -> None:
    """[CR 608.2c]"""
    play("Parallel Evolution", """
    me hand: Parallel Evolution; Raise the Alarm
    opp hand: Raise the Alarm
    cast Raise the Alarm
    opp cast Raise the Alarm
    cast Parallel Evolution
    = me count Soldier 4
    = opp count Soldier 4
    """)  # fmt: skip


def test_a_truce() -> None:
    """[CR 608.2c]"""
    play("Truce", """
    me hand: Truce
    cast Truce -> 1; 0
    = me hand Wastes
    = opp hand none
    = me life 22
    = opp life 24
    """)  # fmt: skip


def test_a_truce_for_a_while() -> None:
    """[CR 608.2c]"""
    play("Temporary Truce", """
    me hand: Temporary Truce
    cast Temporary Truce -> 2; 1
    = me hand 2 Wastes
    = opp hand Wastes
    = me life 20
    = opp life 22
    """)  # fmt: skip


def test_the_coin_falls_one_way_or_the_other() -> None:
    """[CR 705.2]"""
    printed("Mutalith Vortex Beast")
    start = "- game\nme hand: Mutalith Vortex Beast\ncast Mutalith Vortex Beast\n"
    ends = ["= me hand Wastes\n= opp life 20", "= me hand none\n= opp life 17"]
    fell = []
    for end in ends:
        (test,) = script.tests_in(start + end)
        fell.append(script.run(test) is None)
    assert sorted(fell) == [False, True]


def test_the_great_work() -> None:
    """[CR 714.2b, 712.14a]"""
    play("Urabrask", """
    me: Urabrask
    opp: Hill Giant
    me hand: 3 Shock
    me lands: 4 Mountain
    = me cant activate Urabrask
    cast Shock -> opp
    = opp life 17
    cast Shock -> opp
    cast Shock -> opp
    = opp life 11
    activate Urabrask
    = me board The Great Work
    = opp life 8
    = opp board none
    to my main
    = me board The Great Work; 3 Treasure
    """)  # fmt: skip


def test_a_die_and_new_targets() -> None:
    """A power of 15 makes any roll at least 16. [CR 115.7d]"""
    play("Wyll's Reversal", """
    me: Emrakul, the Aeons Torn
    me hand: Wyll's Reversal
    opp hand: Lightning Bolt
    start: opp main
    opp cast Lightning Bolt -> me ...
    cast Wyll's Reversal -> Lightning Bolt; opp; opp
    = me life 20
    = opp life 14
    = me graveyard Wyll's Reversal
    """)  # fmt: skip
