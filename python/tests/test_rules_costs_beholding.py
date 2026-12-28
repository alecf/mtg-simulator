"""Costs, mana and the next spell in words that the engine learned late: played, with what the text
says they do."""

import pytest
from test_rules_costs import meaning, new
from test_rules_costs_pay import play

from mtg_cards import Refused


def test_mana_for_kicked_spells() -> None:
    """[CR 106.6, 702.33d]"""
    new("Kick Druid", "{T}: Add {G}{G}. Spend this mana only to cast kicked spells.")
    new(
        "Kicked Bear",
        "Kicker {G}\nWhen ~ enters, if it was kicked, you gain 3 life.",
        mana_cost="{G}",
    )
    play("""me: Kick Druid
        me lands: 1 Forest
        me hand: Kicked Bear
        cast Kicked Bear -> kicked 2
        = me life 23""")
    play("""me: Kick Druid
        me lands: none
        me hand: Llanowar Elves
        = me cant cast Llanowar Elves""")


def test_mana_for_what_is_kicked_in_some_way() -> None:
    """[CR 702.33c, 702.33d]"""
    new("Kick Stone", "{T}: Add {G}{G}. Spend this mana only to cast kicked spells.")
    new(
        "Often Kicked",
        "Multikicker {1}\n~ enters with a +1/+1 counter on it for each time it was kicked.",
        mana_cost="{G}",
    )
    play("""me: Kick Stone
        me lands: none
        me hand: Often Kicked
        cast Often Kicked -> kicked 2
        = Often Kicked 3/3""")


def test_mana_for_x() -> None:
    new("X Giant", "{T}: Add {C}{C}{C}{C}. Spend this mana only on costs that contain {X}.")
    new("X Bear", "~ enters with X +1/+1 counters on it.", mana_cost="{X}{G}")
    play("""me: X Giant
        me lands: 1 Forest
        me hand: X Bear; Grizzly Bears
        = me cant cast Grizzly Bears
        cast X Bear -> 4
        = X Bear +1/+1 4""")


def test_mana_for_equipment() -> None:
    new(
        "Lance Bear",
        "{T}: Add {R}. Spend this mana only to cast an Equipment spell or activate an equip ability.",
    )
    new("Bear Lance", "Equipped creature gets +2/+0.\nEquip {1}", "Artifact — Equipment")
    play("""me: Lance Bear; Hill Giant; Bear Lance (on Hill Giant); Grizzly Bears
        me lands: none
        me hand: Memnite; Raging Goblin
        = me cant cast Raging Goblin
        activate Bear Lance -> Grizzly Bears
        = Lance Bear tapped
        = Grizzly Bears 4/2""")


def test_counters_from_among() -> None:
    """[CR 601.2h] They can be on several creatures, and of several kinds."""
    new("Among Bear", "{1}, Remove three counters from among creatures you control: Draw a card.")
    play("""me: Among Bear (+1/+1 1); Grizzly Bears (+1/+1 1); Hill Giant
        = me cant activate Among Bear""")
    play("""me: Among Bear (+1/+1 1); Grizzly Bears (+1/+1 2); Hill Giant
        activate Among Bear
        = me hand Wastes
        = Among Bear +1/+1 0
        = Grizzly Bears +1/+1 0""")


def test_one_or_more_counters() -> None:
    """[CR 107.1c] As many as the player likes, but not none."""
    new(
        "Flux Bear",
        "{1}{G}, Remove one or more +1/+1 counters from among creatures you control: Create an X/X "
        "green Elf creature token, where X is the number of +1/+1 counters removed this way.",
    )
    play("""me: Flux Bear; Grizzly Bears (+1/+1 3)
        activate Flux Bear -> 2
        = Elf 2/2
        = Grizzly Bears +1/+1 1""")
    play("""me: Flux Bear; Grizzly Bears
        = me cant activate Flux Bear""")


def test_two_counters_of_any_kind() -> None:
    new(
        "Mare Bear",
        "~ enters with three -1/-1 counters on it.\n{1}{U}, Remove a counter from ~: Draw a card.\n"
        "{2}{U}, Remove two counters from ~: Tap target creature. Put a stun counter on it.",
        power="4", toughness="5",
    )  # fmt: skip
    play("""me hand: Mare Bear
        opp: Hill Giant
        cast Mare Bear
        = Mare Bear 1/2
        activate Mare Bear #2 -> Hill Giant
        = Mare Bear 3/4
        = Hill Giant tapped
        = Hill Giant stun 1
        = me cant activate Mare Bear #2
        activate Mare Bear #1
        = Mare Bear 4/5
        = me hand Wastes""")


def test_shoals() -> None:
    """[CR 107.3b, 118.9] X is the mana value of the card."""
    new(
        "Red Shoal",
        "You may exile a red card with mana value X from your hand rather than pay this spell's mana "
        "cost.\nTarget creature gets +X/+0 until end of turn.",
        "Instant",
        mana_cost="{X}{R}{R}",
    )
    play("""me: Grizzly Bears
        me lands: none
        me hand: Red Shoal; Hill Giant; Raging Goblin; Craw Wurm
        cast Red Shoal -> 4; Grizzly Bears
        = Grizzly Bears 6/2
        = me exile Hill Giant
        = me hand Craw Wurm; Raging Goblin""")


def test_beholding_and_exiling() -> None:
    """[CR 607.2a, 701.4a] From the battlefield or the hand, and it comes back to the hand."""
    new(
        "Elf Champion",
        "As an additional cost to cast this spell, behold an Elf and exile it.\n"
        "When ~ leaves the battlefield, return the exiled card to its owner's hand.",
        "Creature — Elf",
        mana_cost="{3}{G}",
    )
    play("""me hand: Elf Champion; Llanowar Elves; Shock
        cast Elf Champion
        = me exile Llanowar Elves
        = me hand Shock
        cast Shock -> Elf Champion
        = me hand Llanowar Elves
        = me exile none""")
    play("""me: Llanowar Elves
        me hand: Elf Champion; Shock
        cast Elf Champion
        = me board Elf Champion
        cast Shock -> Elf Champion
        = me hand Llanowar Elves""")
    play("""me: Grizzly Bears
        me hand: Elf Champion
        = me cant cast Elf Champion""")


def test_next_spell_is_safe() -> None:
    new("Safe Bear", "{U}: The next spell you cast this turn can't be countered.")
    play("""me: Safe Bear
        me hand: Hill Giant; Craw Wurm
        opp hand: Counterspell; Counterspell
        activate Safe Bear
        cast Hill Giant ...
        opp cast Counterspell -> Hill Giant
        = me board has Hill Giant
        cast Craw Wurm ...
        opp cast Counterspell -> Craw Wurm
        = me board lacks Craw Wurm""")


def test_once_from_the_graveyard() -> None:
    new(
        "Sibsig Bear",
        "Once during each of your turns, you may cast a creature spell from your graveyard by exiling "
        "three other cards from your graveyard in addition to paying its other costs.",
    )
    play("""me: Sibsig Bear
        me graveyard: Grizzly Bears; Hill Giant; Shock; Shock; Shock; Shock; Shock; Shock
        = me cant cast Shock
        cast Grizzly Bears -> Shock; Shock; Shock
        = me board Grizzly Bears; Sibsig Bear
        = me untapped 18
        = me cant cast Hill Giant""")
    play("""me: Sibsig Bear
        me graveyard: Grizzly Bears; Shock; Shock
        = me cant cast Grizzly Bears""")


def test_only_with_its_keyword() -> None:
    """[CR 702.152a] The graveyard is only for blitz."""
    new(
        "Blitz Bear",
        "Blitz—{2}{B}{B}, Pay 2 life.\nYou may cast this card from your graveyard using its blitz ability.",
        mana_cost="{1}{B}",
    )
    play("""me graveyard: Blitz Bear
        me lands: 3 Swamp
        = me cant cast Blitz Bear""")
    play("""me graveyard: Blitz Bear
        cast Blitz Bear
        = me life 18
        = me untapped 16
        = Blitz Bear has haste
        to opp main
        = me graveyard Blitz Bear""")


def test_abilities_of_what_is_equipped_are_copied() -> None:
    new(
        "Copy Bracers",
        "Whenever an ability of equipped creature is activated, if it isn't a mana ability, copy that "
        "ability. You may choose new targets for the copy.\nEquip {3}",
        "Artifact — Equipment",
    )
    new(
        "Dear Bracers",
        "Whenever an ability of equipped creature is activated, if it isn't a mana ability, you may pay "
        "{1}. If you do, copy that ability. You may choose new targets for the copy.\nEquip {2}",
        "Artifact — Equipment",
    )
    play("""me: Prodigal Sorcerer; Copy Bracers (on Prodigal Sorcerer)
        activate Prodigal Sorcerer -> opp; opp
        = opp life 18""")
    play("""me: Prodigal Sorcerer; Dear Bracers (on Prodigal Sorcerer)
        activate Prodigal Sorcerer -> opp; no
        = opp life 19
        = me untapped 20""")
    play("""me: Prodigal Sorcerer; Dear Bracers (on Prodigal Sorcerer)
        activate Prodigal Sorcerer -> opp; yes; opp
        = opp life 18
        = me untapped 19""")


def test_paid_life_is_counted() -> None:
    """[CR 119.4] Life that is lost isn't paid."""
    new("Font", "Whenever you pay life, put that many blood counters on ~.", "Enchantment")
    new("Pay Bear", "Pay 2 life: Draw a card.")
    play("""me: Font; Pay Bear
        opp hand: Shock
        activate Pay Bear
        = Font blood 2
        opp cast Shock -> me
        = Font blood 2""")


def test_from_exile() -> None:
    new(
        "Arcanum Bear",
        "Whenever you play a land from exile or cast a spell from exile, you gain 2 life.\n"
        "{T}: Look at the top card of your library. You may exile it face down.\n"
        "{T}: Until end of turn, you may play cards exiled with ~. Spells you cast this way cost {2} "
        "less to cast.\n{0}: Untap ~.",
    )
    play("""me: Arcanum Bear
        me library: Hill Giant; Forest
        me hand: Craw Wurm
        activate Arcanum Bear #1
        activate Arcanum Bear
        activate Arcanum Bear #1
        activate Arcanum Bear
        = me library 30
        = me cant cast Hill Giant
        activate Arcanum Bear #2
        cast Hill Giant
        = me untapped 18
        = me life 22
        play Forest
        = me life 24
        cast Craw Wurm
        = me life 24
        = me untapped 13""")


def test_only_black_mana_on_x() -> None:
    """[CR 107.3a, 601.2h]"""
    new(
        "Crypt Bear",
        "{X}: ~ deals X damage to each creature and each player. Spend only black mana on X.",
        toughness="5",
    )
    play("""me: Crypt Bear
        me lands: 2 Swamp; 3 Forest
        opp: Grizzly Bears
        activate Crypt Bear -> 2
        = me life 18
        = opp life 18
        = opp graveyard Grizzly Bears
        = me untapped 3""")
    play("""me: Crypt Bear
        me lands: 5 Forest
        activate Crypt Bear
        = me life 20
        = me untapped 5""")


def test_less_for_each_time_in_command() -> None:
    new(
        "Myth Bear",
        "Your commander costs {1} less to cast for each time it's been cast from the command zone this game.",
    )
    play("""me: Myth Bear
        me hand: Hill Giant
        cast Hill Giant
        = me untapped 16""")


def test_base_power() -> None:
    """[CR 208.4b]"""
    new(
        "Bright Bear",
        "Whenever another creature you control dies, if its power was different from its base power, draw a card.",
    )
    play("""me: Bright Bear; Grizzly Bears (+1/+1 1); Hill Giant
        me hand: Lightning Bolt; Lightning Bolt
        cast Lightning Bolt -> Hill Giant
        = me hand Lightning Bolt
        cast Lightning Bolt -> Grizzly Bears
        = me hand Wastes""")
    new(
        "Base Bear",
        "Whenever ~ deals combat damage to a player, draw cards equal to its base power.",
    )
    play("""me: Base Bear (+1/+1 3)
        attack Base Bear
        = opp life 15
        = me hand Wastes; Wastes""")
    new(
        "Small Cheer Bear",
        "Whenever ~ attacks, each other creature you control with base power and toughness 1/1 gets +2/+0 until end of turn.",
    )
    play("""me: Small Cheer Bear; Memnite (+1/+1 1); Grizzly Bears
        attack Small Cheer Bear
        = Memnite 4/2
        = Grizzly Bears 2/2""")


def test_cards_away() -> None:
    new(
        "Bane Bear",
        "This spell costs {1} less to cast for each card you own in exile and in your graveyard that's an "
        "instant card, a sorcery card, or a card that has an Adventure.",
        mana_cost="{7}{U}",
    )
    play("""me hand: Bane Bear
        me exile: Shock; Hill Giant
        me graveyard: Divination; Grizzly Bears; Bonecrusher Giant
        opp graveyard: Shock
        cast Bane Bear
        = me untapped 15""")


def test_beholding_for_its_power() -> None:
    """[CR 701.4a]"""
    new(
        "Emergence",
        "As an additional cost to cast this spell, choose a creature you control or reveal a creature card "
        "from your hand.\n~ deals damage equal to the power of the creature you chose or the card you "
        "revealed to target creature.",
        "Sorcery",
    )
    play("""me hand: Emergence; Hill Giant
        opp: Craw Wurm
        cast Emergence -> Craw Wurm
        = Craw Wurm damage 3
        = me hand Hill Giant""")
    play("""me: Grizzly Bears (+1/+1 1)
        me hand: Emergence
        opp: Craw Wurm
        cast Emergence -> Craw Wurm
        = Craw Wurm damage 3""")


def test_what_the_cost_exiled_at_random() -> None:
    new(
        "Tomb Bear",
        "As an additional cost to cast this spell, you may exile any number of creature cards from your "
        "graveyard. This spell costs {2} less to cast for each card exiled this way.\n"
        "Whenever ~ attacks or dies, choose a card at random exiled with ~ and put that card into its owner's hand.",
        mana_cost="{6}{B}",
    )
    play("""me hand: Tomb Bear; Shock
        me graveyard: Grizzly Bears; Hill Giant; Divination
        cast Tomb Bear -> Grizzly Bears; Hill Giant
        = me untapped 17
        = me exile Grizzly Bears; Hill Giant
        cast Shock -> Tomb Bear
        = me count Bear 0
        = me library 30""")
    play("""me hand: Tomb Bear; Shock
        me graveyard: Hill Giant
        cast Tomb Bear -> Hill Giant
        cast Shock -> Tomb Bear
        = me hand Hill Giant
        = me exile none""")


def test_turns_for_counters() -> None:
    """[CR 107.1a, 602.2b] Rounded down."""
    new(
        "Hour Bear",
        "Remove all +1/+1 counters from ~: For each five counters removed this way, take an extra turn after this one.",
    )
    play("""me: Hour Bear (+1/+1 9)
        activate Hour Bear
        = Hour Bear +1/+1 0
        to my upkeep
        = opp hand none
        to opp upkeep""")
    play("""me: Hour Bear (+1/+1 4)
        activate Hour Bear
        to my upkeep
        = opp hand Wastes""")


def test_upkeep_that_gets_less() -> None:
    new(
        "Domain Bear",
        "Domain — At the beginning of your upkeep, sacrifice ~ unless you pay {10}. This cost is reduced by "
        "{2} for each basic land type among lands you control.",
    )
    play("""me: Domain Bear
        me lands: 3 Forest; 3 Island
        start: opp main
        to my upkeep -> yes
        = me board Domain Bear
        = me untapped 0""")
    play("""me: Domain Bear
        me lands: 7 Forest
        start: opp main
        to my upkeep
        = me board none""")
    play("""me: Domain Bear
        start: opp main
        to my upkeep -> no
        = me board none""")


def test_an_opponent_gains_life() -> None:
    """[CR 118.9, 702.24a]"""
    new(
        "Vigor Shot",
        "If you control a Forest, rather than pay this spell's mana cost, you may have an opponent gain 3 "
        "life.\nTarget creature gets +4/+4 until end of turn.",
        "Instant",
        mana_cost="{2}{G}",
    )
    play("""me: Grizzly Bears; Forest (tapped)
        me lands: none
        me hand: Vigor Shot
        cast Vigor Shot -> Grizzly Bears
        = Grizzly Bears 6/6
        = me life 20
        = opp life 23""")
    play("""me: Grizzly Bears; Swamp
        me lands: none
        me hand: Vigor Shot
        = me cant cast Vigor Shot""")
    new("Shard Bear", "Cumulative upkeep—An opponent gains 1 life.")
    play("""me: Shard Bear (age 1)
        start: opp main
        to my upkeep -> yes
        = me board Shard Bear
        = Shard Bear age 2
        = opp life 22""")
    play("""me: Shard Bear (age 1)
        start: opp main
        to my upkeep -> no
        = me board none
        = opp life 20""")


def test_control_by_counters_removed() -> None:
    new(
        "Coax Bear",
        "{T}, Remove one or more +1/+1 counters from ~: Gain control of target creature with power less "
        "than or equal to the number of +1/+1 counters removed this way.",
    )
    play("""me: Coax Bear (+1/+1 3)
        opp: Grizzly Bears; Hill Giant
        activate Coax Bear -> 2
        = me board Coax Bear; Grizzly Bears
        = Coax Bear +1/+1 1""")
    play("""me: Coax Bear
        opp: Memnite
        = me cant activate Coax Bear""")


def test_minus_x_from_among() -> None:
    """[CR 107.3a] X can be 0."""
    new(
        "Old Bear",
        "{B}, Remove X +1/+1 counters from among creatures you control: Target creature gets -X/-X until end of turn.",
    )
    play("""me: Old Bear (+1/+1 1); Grizzly Bears (+1/+1 1)
        opp: Craw Wurm
        activate Old Bear -> 2; Craw Wurm
        = Craw Wurm 4/2
        = Grizzly Bears 2/2
        = Old Bear 2/2""")


def test_a_counter_from_something_else() -> None:
    new(
        "Soul Bear",
        "{T}, Remove a counter from an artifact, creature, land, or planeswalker you control: Draw a card.",
    )
    play("""me: Soul Bear; Grizzly Bears (stun 1)
        opp: Hill Giant (+1/+1 1)
        activate Soul Bear
        = Grizzly Bears stun 0
        = Hill Giant +1/+1 1
        = me hand Wastes""")
    play("""me: Soul Bear
        opp: Hill Giant (+1/+1 1)
        = me cant activate Soul Bear""")


def test_hourglass() -> None:
    new(
        "Hour Stone",
        "{T}, Remove X time counters from ~ and exile it: Return each nonland permanent card with mana "
        "value X from your graveyard to the battlefield. Activate only as a sorcery.",
        "Artifact",
    )
    play("""me: Hour Stone (time 3)
        me graveyard: Grizzly Bears; Elvish Visionary; Divination; Hill Giant; Swamp
        opp graveyard: Bear Cub
        activate Hour Stone -> 2
        = me board Grizzly Bears; Elvish Visionary
        = me graveyard Divination; Hill Giant; Swamp
        = me exile Hour Stone""")


def test_dice_for_each() -> None:
    """Four dice cannot be known, but there are as many as creatures of the kind."""
    text = (
        "{1}, {T}: Roll X six-sided dice, where X is the number of Bobbleheads you control. Create a tapped "
        "Treasure token for each even result. If you rolled 6 exactly seven times, you win the game."
    )
    ron = meaning(text, "Artifact")
    assert (
        'RollDice(sides: 6, count: Count(All([Subtype("Bobblehead"), ControlledBy(You)])), slot: "roll")'
        in ron
    )
    assert 'Compare(Rolled("roll", Is(Eq, 6)), Eq, N(7)), then: [WinGame(You)]' in ron


def test_up_to_x_targets() -> None:
    """[CR 601.2b, 601.2c] X is counted when it is activated."""
    new(
        "Agile Bear",
        "{3}, {T}: Up to X target creatures you control each gain haste until end of turn and can't be "
        "blocked this turn except by creatures with haste, where X is the number of Bobbleheads you control as "
        "you activate this ability.",
        "Creature — Bobblehead",
    )
    play("""me: Agile Bear; Hill Giant; Craw Wurm
        opp: Grizzly Bears; Raging Goblin
        activate Agile Bear -> Hill Giant
        = Hill Giant has haste
        = Craw Wurm lacks haste
        attack Hill Giant; Craw Wurm | Grizzly Bears cant block Hill Giant""")
    play("""me: Agile Bear; Hill Giant; Craw Wurm
        opp: Raging Goblin
        activate Agile Bear -> Hill Giant
        attack Hill Giant | Raging Goblin blocks Hill Giant
        = opp graveyard Raging Goblin""")


def test_base_size_for_many() -> None:
    """[CR 611.2d] What it's worth is settled when it resolves."""
    new(
        "Bess Bear",
        "Whenever one or more other creatures you control with base power and toughness 1/1 enter, put a "
        "+1/+1 counter on ~.\nWhenever ~ attacks, each other creature you control with base power and "
        "toughness 1/1 gets +X/+X until end of turn, where X is the number of +1/+1 counters on ~.",
    )
    play("""me: Bess Bear
        me hand: Memnite; Grizzly Bears
        cast Grizzly Bears
        = Bess Bear +1/+1 0
        cast Memnite
        = Bess Bear +1/+1 1""")
    play("""me: Bess Bear (+1/+1 2); Memnite; Grizzly Bears
        attack Bess Bear
        = Memnite 3/3
        = Grizzly Bears 2/2""")


def test_a_level_can_be_paid_for() -> None:
    new(
        "Class Bear",
        "{T}: Add {U} or {R}. Spend this mana only to cast an instant or sorcery spell or to gain a Class level.",
    )
    new("Bear Class", "{R}: Level 2\nCreatures you control get +1/+1.", "Enchantment — Class")
    play("""me: Class Bear; Bear Class
        me lands: none
        me hand: Raging Goblin
        = me cant cast Raging Goblin
        activate Bear Class -> {R}
        = Class Bear 3/3
        = Class Bear tapped""")


def test_mana_to_turn_face_up() -> None:
    new(
        "Zeal Bear",
        "{T}: Add two mana of any one color. Spend this mana only to turn permanents face up.",
    )
    play("""me: Zeal Bear
        me lands: none
        me hand: Memnite; Grizzly Bears
        = me cant cast Grizzly Bears""")


def test_colorful_without_x() -> None:
    new(
        "Nest Bear",
        "Exile a card from your graveyard: Add {C}. Spend this mana only to cast a spell that's one or more "
        "colors without {X} in its mana cost.",
    )
    play("""me: Nest Bear
        me lands: 1 Forest
        me graveyard: Shock; Shock; Shock; Shock
        me hand: Grizzly Bears; Icy Manipulator
        cast Grizzly Bears
        = me graveyard Shock; Shock; Shock""")


def test_fire_of_dragons() -> None:
    new(
        "Dragon Fire",
        "As an additional cost to cast this spell, you may reveal a Dragon card from your hand or choose a "
        "Dragon you control.\n~ deals 3 damage to target creature or planeswalker. If you revealed a Dragon "
        "card or chose a Dragon as you cast this spell, ~ deals damage equal to the power of that card or "
        "creature instead.",
        "Instant",
    )
    play("""me hand: Dragon Fire
        opp: Craw Wurm
        cast Dragon Fire -> Craw Wurm
        = Craw Wurm damage 3""")
    play("""me hand: Dragon Fire; Shivan Dragon
        opp: Craw Wurm
        cast Dragon Fire -> kicked; Craw Wurm
        = opp graveyard Craw Wurm""")
    play("""me hand: Dragon Fire; Shivan Dragon
        opp: Craw Wurm
        cast Dragon Fire -> done; Craw Wurm
        = Craw Wurm damage 3""")


def test_copy_of_what_was_exiled() -> None:
    new(
        "Curie Bear",
        "Whenever ~ deals combat damage to a player, draw cards equal to its base power.\n{1}{U}, Exile "
        "another nontoken artifact creature you control: ~ becomes a copy of the exiled creature, except it "
        'has "Whenever this creature deals combat damage to a player, draw cards equal to its base power."',
    )
    play("""me: Curie Bear; Ornithopter; Memnite
        activate Curie Bear -> Memnite
        = me board Memnite; Ornithopter
        = me exile Memnite""")


def test_equipping_at_any_time() -> None:
    """[CR 702.6a, 307.5]"""
    new(
        "Quick Bear",
        "During your turn, you may activate equip abilities any time you could cast an instant.",
    )
    new("Bear Lance", "Equipped creature gets +2/+0.\nEquip {1}", "Artifact — Equipment")
    lines = """me: {}; Hill Giant; Bear Lance (on Hill Giant); Grizzly Bears
        attack Grizzly Bears ...
        = me {} activate Bear Lance"""
    play(lines.format("Quick Bear", "can"))
    play(lines.format("Bear Cub", "cant"))


def test_bestowing_from_the_graveyard() -> None:
    """[CR 702.103b]"""
    new(
        "Bestow Bear",
        "Bestow {R}\nEnchanted creature gets +2/+2.\nYou may cast this card from your graveyard using its "
        "bestow ability.",
        "Enchantment Creature — Bear",
        mana_cost="{2}{R}",
    )
    play("""me: Hill Giant
        me graveyard: Bestow Bear
        me lands: 1 Mountain
        cast Bestow Bear -> Hill Giant
        = Hill Giant 5/5""")
    play("""me graveyard: Bestow Bear
        = me cant cast Bestow Bear""")


def test_mutating_from_the_graveyard() -> None:
    """[CR 702.140a]"""
    new(
        "Mutant Bear",
        "Mutate {2}{G}\nTrample\nYou may cast this card from your graveyard using its mutate ability.",
        mana_cost="{G}",
        power="6",
        toughness="6",
    )
    play("""me: Hill Giant
        me graveyard: Mutant Bear
        me lands: 3 Forest
        cast Mutant Bear -> Hill Giant; yes
        = Mutant Bear 6/6
        = me board Mutant Bear""")
    play("""me: Hill Giant
        me graveyard: Mutant Bear
        me lands: 1 Forest
        = me cant cast Mutant Bear""")


def test_permanent_spells_are_not_lands() -> None:
    """[CR 305.9] Playing a land isn't casting it."""
    new(
        "Brood Bear",
        "Once during each of your turns, you may cast a permanent spell from your graveyard by sacrificing "
        "a land in addition to paying its other costs.",
    )
    play("""me: Brood Bear
        me graveyard: Forest; Grizzly Bears; Shock
        = me cant play Forest
        = me cant cast Shock
        cast Grizzly Bears -> Plains
        = me board Brood Bear; Grizzly Bears
        = me graveyard Forest; Plains; Shock""")


def test_creatures_without_abilities() -> None:
    """[CR 113.12] Mana for them, and what has abilities can't block them."""
    new(
        "Vanilla Bear",
        "{T}: Add {G}{W}. Spend this mana only to cast creature spells with no abilities.\n"
        "Creatures you control with no abilities can't be blocked by creatures with abilities.",
    )
    play("""me: Vanilla Bear; Hill Giant
        me lands: none
        me hand: Grizzly Bears; Llanowar Elves
        opp: Serra Angel; Craw Wurm
        = me cant cast Llanowar Elves
        = me can cast Grizzly Bears
        attack Hill Giant | Serra Angel cant block Hill Giant""")


def test_x_is_never_taken_from_nothing() -> None:
    for text in (
        "You may exile a green card with mana value X from your hand rather than pay this spell's mana cost.\n"
        "Draw a card.",
        "Spend only green mana on X.\nDraw a card.",
    ):
        with pytest.raises(Refused):
            meaning(text, "Instant")


def test_cycling_an_instant_or_a_sorcery() -> None:
    """[CR 702.29c] What happens on cycling isn't part of the spell."""
    new(
        "Decree of Bears",
        "Exile all artifacts, creatures, and lands from the battlefield, all cards from all graveyards, and "
        "all cards from all hands.\nCycling {5}{R}{R}\nWhen you cycle this card, destroy all lands.",
        "Sorcery",
        mana_cost="{8}{R}{R}",
    )
    play("""me hand: Decree of Bears; Shock
        me: Memnite; Glorious Anthem
        me graveyard: Divination
        opp: Grizzly Bears
        opp lands: 1 Forest
        opp hand: Shock
        opp graveyard: Hill Giant
        cast Decree of Bears
        = me board Glorious Anthem
        = opp board none
        = me hand none
        = opp hand none
        = opp graveyard none
        = opp exile Grizzly Bears; Forest; Shock; Hill Giant""")
    play("""me hand: Decree of Bears
        me: Memnite
        opp: Grizzly Bears
        opp lands: 1 Forest
        activate Decree of Bears
        = me board Memnite
        = opp board Grizzly Bears
        = opp graveyard Forest
        = me hand Wastes""")
    new(
        "Bear Blast",
        "~ deals 3 damage to any target.\nCycling {1}{R}{R}\n"
        "When you cycle this card, you may have it deal 1 damage to any target.",
        "Instant",
    )
    play("""me hand: Bear Blast
        activate Bear Blast -> opp; yes
        = opp life 19
        = me hand Wastes""")
    play("""me hand: Bear Blast
        cast Bear Blast -> opp
        = opp life 17
        = me hand none""")


def test_the_first_outlaw_spell() -> None:
    """[CR 700.12]"""
    new(
        "Retreat",
        "Whenever you cast your first outlaw spell each turn, you draw a card and you lose 1 life.",
    )
    new("Outlaw One", "", "Creature — Human Rogue")
    new("Outlaw Two", "", "Creature — Human Warlock")
    play("""me: Retreat
        me hand: Grizzly Bears; Outlaw One; Outlaw Two
        cast Grizzly Bears
        = me life 20
        cast Outlaw One
        = me life 19
        cast Outlaw Two
        = me life 19
        = me hand Wastes""")
