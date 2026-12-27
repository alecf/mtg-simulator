"""More of what the very last single cards say, played.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest
from test_rules_tail_single import play

from mtg_cards import Parser

#: Type, mana cost, power and toughness or loyalty, and text.
CARDS = {
    "Attack-in-the-Box": (
        "Artifact Creature — Toy",
        "{3}",
        "2/4",
        "Whenever this creature attacks, you may have it get +4/+0 until end of turn. If you do, "
        "sacrifice it at the beginning of the next end step.",
    ),
    "Beckoning Will-o'-Wisp": (
        "Creature — Spirit",
        "{2}{W}",
        "1/3",
        "Flying\n"
        "Lure the Unwary — At the beginning of combat on your turn, choose an opponent.\n"
        "Creatures attacking the last chosen player get +1/+0.",
    ),
    "Behind the Mask": (
        "Instant",
        "{U}",
        "",
        "As an additional cost to cast this spell, you may collect evidence 6. (Exile cards with "
        "total mana value 6 or greater from your graveyard.)\n"
        "Until end of turn, target artifact or creature becomes an artifact creature with base "
        "power and toughness 4/3. If evidence was collected, it has base power and toughness 1/1 "
        "until end of turn instead.",
    ),
    "Berg Strider": (
        "Snow Creature — Giant Wizard",
        "{4}{U}",
        "4/4",
        "When this creature enters, tap target artifact or creature an opponent controls. If {S} "
        "was spent to cast this spell, that permanent doesn't untap during its controller's next "
        "untap step. ({S} is mana from a snow source.)",
    ),
    "Contested Game Ball": (
        "Artifact",
        "{2}",
        "",
        "Whenever you're dealt combat damage, the attacking player gains control of this "
        "artifact and untaps it.\n"
        "{2}, {T}: Draw a card and put a point counter on this artifact. Then if it has five or "
        "more point counters on it, sacrifice it and create a Treasure token.",
    ),
    "Creeping Peeper": (
        "Creature — Eye",
        "{1}{U}",
        "2/1",
        "{T}: Add {U}. Spend this mana only to cast an enchantment spell, unlock a door, or turn "
        "a permanent face up.",
    ),
    "Cyber Conversion": (
        "Instant",
        "{U}{U}",
        "",
        "Turn target creature face down. It's a 2/2 Cyberman artifact creature.",
    ),
    "Desolation": (
        "Enchantment",
        "{1}{B}{B}",
        "",
        "At the beginning of each end step, each player who tapped a land for mana this turn "
        "sacrifices a land of their choice. This enchantment deals 2 damage to each player who "
        "sacrificed a Plains this way.",
    ),
    "Devouring Greed": (
        "Sorcery — Arcane",
        "{2}{B}{B}",
        "",
        "As an additional cost to cast this spell, you may sacrifice any number of Spirits.\n"
        "Target player loses 2 life plus 2 life for each Spirit sacrificed this way. You gain "
        "that much life.",
    ),
    "Devouring Rage": (
        "Instant — Arcane",
        "{4}{R}",
        "",
        "As an additional cost to cast this spell, you may sacrifice any number of Spirits.\n"
        "Target creature gets +3/+0 until end of turn. For each Spirit sacrificed this way, that "
        "creature gets an additional +3/+0 until end of turn.",
    ),
    "Diaochan, Artful Beauty": (
        "Legendary Creature — Human Advisor",
        "{3}{R}",
        "1/1",
        "{T}: Destroy target creature of your choice, then destroy target creature of an "
        "opponent's choice. Activate only during your turn, before attackers are declared.",
    ),
    "Empty City Ruse": (
        "Sorcery",
        "{W}",
        "",
        "Target opponent skips all combat phases of their next turn.",
    ),
    "Emrakul's Evangel": (
        "Creature — Human Horror",
        "{2}{G}",
        "3/2",
        "{T}, Sacrifice this creature and any number of other non-Eldrazi creatures: Create a "
        "3/2 colorless Eldrazi Horror creature token for each creature sacrificed this way.",
    ),
    "Eriette, the Beguiler": (
        "Legendary Creature — Human Warlock",
        "{1}{W}{U}{B}",
        "4/4",
        "Lifelink\n"
        "Whenever an Aura you control becomes attached to a nonland permanent an opponent "
        "controls with mana value less than or equal to that Aura's mana value, gain control of "
        "that permanent for as long as that Aura is attached to it.",
    ),
    "Fear of Immobility": (
        "Enchantment Creature — Nightmare",
        "{4}{W}",
        "4/4",
        "When this creature enters, tap up to one target creature. If an opponent controls that "
        "creature, put a stun counter on it. (If a permanent with a stun counter would become "
        "untapped, remove one from it instead.)",
    ),
    "Fractalize": (
        "Instant",
        "{X}{U}",
        "",
        "Until end of turn, target creature becomes a green and blue Fractal with base power and "
        "toughness each equal to X plus 1. (It loses all other colors and creature types.)",
    ),
    "Frantic Scapegoat": (
        "Creature — Goat",
        "{R}",
        "1/1",
        "Haste\n"
        "When this creature enters, suspect it. (It has menace and can't block.)\n"
        "Whenever one or more other creatures you control enter, if this creature is suspected, "
        "you may suspect one of the other creatures. If you do, this creature is no longer "
        "suspected.",
    ),
    "Freelance Muscle": (
        "Creature — Rhino Warrior",
        "{4}{G}",
        "4/4",
        "Whenever this creature attacks or blocks, it gets +X/+X until end of turn, where X is "
        "the greatest power and/or toughness among other creatures you control.",
    ),
    "Gauntlets of Chaos": (
        "Artifact",
        "{5}",
        "",
        "{5}, Sacrifice this artifact: Exchange control of target artifact, creature, or land "
        "you control and target permanent an opponent controls that shares one of those types "
        "with it. If those permanents are exchanged this way, destroy all Auras attached to them.",
    ),
    "Glen Elendra's Answer": (
        "Instant",
        "{2}{U}{U}",
        "",
        "This spell can't be countered.\n"
        "Counter all spells your opponents control and all abilities your opponents control. "
        "Create a 1/1 blue and black Faerie creature token with flying for each spell and "
        "ability countered this way.",
    ),
    "Heliod's Punishment": (
        "Enchantment — Aura",
        "{1}{W}",
        "",
        "Enchant creature\n"
        "This Aura enters with four task counters on it.\n"
        "Enchanted creature can't attack or block. It loses all abilities and has \"{T}: Remove a "
        "task counter from Heliod's Punishment. Then if it has no task counters on it, destroy "
        "Heliod's Punishment.\"",
    ),
    "Infinite Reflection": (
        "Enchantment — Aura",
        "{5}{U}",
        "",
        "Enchant creature\n"
        "When this Aura enters attached to a creature, each other nontoken creature you control "
        "becomes a copy of that creature.\n"
        "Nontoken creatures you control enter as a copy of enchanted creature.",
    ),
    "Inniaz, the Gale Force": (
        "Legendary Creature — Djinn",
        "{3}{U}{U}",
        "4/4",
        "Flying\n"
        "{2}{W/U}: Attacking creatures with flying get +1/+1 until end of turn. ({W/U} can be "
        "paid with either {W} or {U}.)\n"
        "Whenever three or more creatures you control with flying attack, each player gains "
        "control of a nonland permanent of your choice controlled by the player to their right.",
    ),
    "Jade Orb of Dragonkind": (
        "Artifact",
        "{2}{G}",
        "",
        "{T}: Add {G}. When you spend this mana to cast a Dragon creature spell, it enters with "
        "an additional +1/+1 counter on it and gains hexproof until your next turn. (It can't be "
        "the target of spells or abilities your opponents control.)",
    ),
    "Joyful Stormsculptor": (
        "Creature — Human Shaman",
        "{3}{U}{R}",
        "2/3",
        "When this creature enters, create two 1/1 blue and red Elemental creature tokens.\n"
        "Whenever you cast a spell that has convoke, this creature deals 1 damage to each "
        "opponent and each battle they protect.",
    ),
    "Keldon Firebombers": (
        "Creature — Human Soldier",
        "{3}{R}{R}",
        "3/3",
        "When this creature enters, each player sacrifices all lands they control except for "
        "three.",
    ),
    "Kiora of Fire and Ashes": (
        "Legendary Creature — Merfolk Noble",
        "{4}{R}{R}",
        "2/2",
        "When Kiora enters, create a 5/5 red Dragon creature token with flying.\n"
        "{8}: Create a 5/5 red Dragon creature token with flying.",
    ),
    "Kosei, Penitent Warlord": (
        "Legendary Creature — Ogre Samurai",
        "{1}{G}{G}",
        "0/5",
        'As long as Kosei is enchanted, equipped, and has a counter on it, Kosei has "Whenever '
        "Kosei deals combat damage to an opponent, you draw that many cards and Kosei deals that "
        'much damage to each other opponent."',
    ),
    "Legerdemain": (
        "Sorcery",
        "{2}{U}{U}",
        "",
        "Exchange control of target artifact or creature and another target permanent that "
        "shares one of those types with it. (This effect lasts indefinitely.)",
    ),
    "Lethal Throwdown": (
        "Sorcery",
        "{B}",
        "",
        "As an additional cost to cast this spell, sacrifice a creature or sacrifice a modified "
        "creature. (Equipment, Auras you control, and counters are modifications.)\n"
        "Destroy target creature or planeswalker. If the modified creature was sacrificed, draw "
        "a card.",
    ),
    "Loki, God of Lies": (
        "Legendary Creature — God Sorcerer Villain",
        "{1}{R}{R}",
        "3/3",
        "Whenever you cast a spell that targets only a single creature, gain control of that "
        "creature until end of turn. If it's your turn, untap that creature and it gains haste "
        "until end of turn.",
    ),
    "Magmablood Archaic": (
        "Creature — Avatar",
        "{2/R}{2/R}{2/R}",
        "2/2",
        "Reach, trample\n"
        "Converge — This creature enters with a +1/+1 counter on it for each color of mana spent "
        "to cast it.\n"
        "Whenever you cast an instant or sorcery spell, creatures you control get +1/+0 until "
        "end of turn for each color of mana spent to cast that spell.",
    ),
    "Mercurial Transformation": (
        "Sorcery — Lesson",
        "{1}{U}",
        "",
        "Until end of turn, target nonland permanent loses all abilities and becomes your choice "
        "of a blue Frog creature with base power and toughness 1/1 or a blue Octopus creature "
        "with base power and toughness 4/4.",
    ),
    "Oft-Nabbed Goat": (
        "Creature — Goat",
        "{1}{B}",
        "0/5",
        "{1}: Draw a card. Gain control of this creature and put a -1/-1 counter on it. Only "
        "your opponents may activate this ability and only as a sorcery.\n"
        "When this creature dies, if it had one or more -1/-1 counters on it, its owner draws "
        "that many cards and each other player loses that much life.",
    ),
    "Professor Hojo": (
        "Legendary Creature — Human Scientist",
        "{1}{G}",
        "2/2",
        "The first activated ability you activate during your turn that targets a creature you "
        "control costs {2} less to activate.\n"
        "Whenever one or more creatures you control become the target of an activated ability, "
        "draw a card. This ability triggers only once each turn.",
    ),
    "Quinjet Technician": (
        "Creature — Human Artificer",
        "{1}{R}",
        "2/1",
        "{T}: Add {R}.\n{T}: Add {R}{R}. Spend this mana only to activate power-up abilities.",
    ),
    "Ravager Wurm": (
        "Creature — Wurm",
        "{3}{R}{G}{G}",
        "4/5",
        "Riot (This creature enters with your choice of a +1/+1 counter or haste.)\n"
        "When this creature enters, choose up to one —\n"
        "• This creature fights target creature you don't control.\n"
        "• Destroy target land with an activated ability that isn't a mana ability.",
    ),
    "Ripples of Potential": (
        "Instant",
        "{1}{U}",
        "",
        "Proliferate, then choose any number of permanents you control that had a counter put on "
        "them this way. Those permanents phase out. (To proliferate, choose any number of "
        "permanents and/or players, then give each another counter of each kind already there. "
        "Treat phased-out permanents and anything attached to them as though they don't exist "
        "until their controller's next turn.)",
    ),
    "Sarek, Federation Ambassador": (
        "Legendary Creature — Vulcan Advisor",
        "{1}{G}{W}{U}",
        "0/5",
        "Federation — At the beginning of combat on your turn, draw a card for every five "
        "creature types among non-Borg creatures you control. If you draw three or more cards "
        "this way, put two +1/+1 counters on each creature you control.",
    ),
    "Saw": (
        "Artifact — Equipment",
        "{2}",
        "",
        "Equipped creature gets +2/+0.\n"
        "Whenever equipped creature attacks, you may sacrifice a permanent other than that "
        "creature or this Equipment. If you do, draw a card.\n"
        "Equip {2} ({2}: Attach to target creature you control. Equip only as a sorcery.)",
    ),
    "Serene Master": (
        "Creature — Human Monk",
        "{1}{W}",
        "0/2",
        "Whenever this creature blocks, exchange its power and the power of target creature it's "
        "blocking until end of combat.",
    ),
    "Serrated Arrows": (
        "Artifact",
        "{4}",
        "",
        "This artifact enters with three arrowhead counters on it.\n"
        "At the beginning of your upkeep, if there are no arrowhead counters on this artifact, "
        "sacrifice it.\n"
        "{T}, Remove an arrowhead counter from this artifact: Put a -1/-1 counter on target "
        "creature.",
    ),
    "Squirrel Squatters": (
        "Creature — Squirrel",
        "{3}{G}{G}",
        "4/4",
        "When this creature enters, open an Attraction. (Put the top card of your Attraction "
        "deck onto the battlefield.)\n"
        "Whenever this creature attacks, create a 1/1 green Squirrel creature token that's "
        "tapped and attacking for each Attraction you've visited this turn.",
    ),
    "Stangg": (
        "Legendary Creature — Human Warrior",
        "{4}{R}{G}",
        "3/4",
        "When Stangg enters, create Stangg Twin, a legendary 3/4 red and green Human Warrior "
        "creature token. Exile that token when Stangg leaves the battlefield. Sacrifice Stangg "
        "when that token leaves the battlefield.",
    ),
    "Stangg, Echo Warrior": (
        "Legendary Creature — Human Warrior",
        "{2}{R}{G}",
        "3/4",
        "Whenever Stangg attacks, create Stangg Twin, a legendary 3/4 red and green Human "
        "Warrior creature token. It enters tapped and attacking. For each Aura and Equipment "
        "attached to Stangg, create a token that's a copy of it attached to Stangg Twin. "
        "Sacrifice all tokens created this way at the beginning of the next end step.",
    ),
    "Systems Override": (
        "Sorcery",
        "{2}{R}",
        "",
        "Gain control of target artifact or creature until end of turn. Untap that permanent. It "
        "gains haste until end of turn. If it's a Spacecraft, put ten charge counters on it. If "
        "you do, remove ten charge counters from it at the beginning of the next end step.",
    ),
    "Tears of Rage": (
        "Instant",
        "{2}{R}{R}",
        "",
        "Cast this spell only during the declare attackers step.\n"
        "Attacking creatures you control get +X/+0 until end of turn, where X is the number of "
        "attacking creatures. Sacrifice those creatures at the beginning of the next end step.",
    ),
    "Triarch Stalker": (
        "Artifact Creature — Necron",
        "{3}{B}{B}",
        "4/5",
        "Targeting Relay — At the beginning of combat on your turn, choose an opponent.\n"
        "Creatures attacking the last chosen player have menace.",
    ),
    "Triton Tactics": (
        "Instant",
        "{U}",
        "",
        "Up to two target creatures each get +0/+3 until end of turn. Untap those creatures. At "
        "this turn's next end of combat, tap each creature that was blocked by one of those "
        "creatures this turn and it doesn't untap during its controller's next untap step.",
    ),
    "Unblinking Observer": (
        "Creature — Homunculus",
        "{1}{U}",
        "2/1",
        "{T}: Add {U}. Spend this mana only to pay a disturb cost or cast an instant or sorcery "
        "spell.",
    ),
    "Vhati il-Dal": (
        "Legendary Creature — Human Warrior",
        "{2}{B}{G}",
        "3/3",
        "{T}: Until end of turn, target creature has base power 1 or base toughness 1.",
    ),
    "Void Mirror": (
        "Artifact",
        "{2}",
        "",
        "Whenever a player casts a spell, if no colored mana was spent to cast it, counter that "
        "spell.",
    ),
    "Volshe Tideturner": (
        "Creature — Merfolk Wizard",
        "{1}{U}",
        "1/3",
        "{T}: Add {U}. Spend this mana only to cast an instant or sorcery spell or a kicked spell.",
    ),
    "Voracious Dragon": (
        "Creature — Dragon",
        "{3}{R}{R}",
        "4/4",
        "Flying\n"
        "Devour 1 (As this creature enters, you may sacrifice any number of creatures. It enters "
        "with that many +1/+1 counters on it.)\n"
        "When this creature enters, it deals damage to any target equal to twice the number of "
        "Goblins it devoured.",
    ),
    "War Tax": (
        "Enchantment",
        "{2}{U}",
        "",
        "{X}{U}: This turn, creatures can't attack unless their controller pays {X} for each "
        "attacking creature they control.",
    ),
    "Wyll's Reversal": (
        "Instant",
        "{2}{R}",
        "",
        "Choose target spell or ability with one or more targets. Roll a d20 and add the "
        "greatest power among creatures you control.\n"
        "1—14 | You may choose new targets for that spell or ability.\n"
        "15+ | You may choose new targets for that spell or ability. Then copy it. You may "
        "choose new targets for the copy.",
    ),
}

GAMES = {
    "Ripples of Potential": """
        me: Hill Giant (+1/+1 1); Craw Wurm; Memnite (+1/+1 1)
        opp: Air Elemental (+1/+1 1)
        me hand: Ripples of Potential
        cast Ripples of Potential -> Hill Giant; Air Elemental; Hill Giant
        = me board Craw Wurm; Memnite
        = Air Elemental +1/+1 2
        = Memnite +1/+1 1
    """,
    "Oft-Nabbed Goat goes round": """
        me: Oft-Nabbed Goat
        = me cant activate Oft-Nabbed Goat
        to opp main
        opp activate Oft-Nabbed Goat
        = opp board Oft-Nabbed Goat
        = Oft-Nabbed Goat -1/-1 1
        = opp cant activate Oft-Nabbed Goat
    """,
    "Oft-Nabbed Goat dies": """
        opp: Oft-Nabbed Goat (-1/-1 2); Glorious Anthem
        me hand: Murder
        cast Murder -> Oft-Nabbed Goat
        = opp library 28
        = me life 18
        = opp life 20
    """,
    "Contested Game Ball": """
        me: Hill Giant; Craw Wurm
        opp: Contested Game Ball (tapped)
        attack Hill Giant; Craw Wurm
        = me board has Contested Game Ball
        = Contested Game Ball untapped
        activate Contested Game Ball
        = Contested Game Ball point 1
        = me library 29
    """,
    "The fifth point": """
        me: Contested Game Ball (point 4)
        activate Contested Game Ball
        = me board Treasure
    """,
    "Sarek with many": """
        me: Sarek, Federation Ambassador; Craw Wurm; Memnite; Llanowar Elves; Hill Giant
        attack Craw Wurm
        = me library 29
        = Craw Wurm +1/+1 0
    """,
    "Sarek and a Borg of every type": """
        me: Sarek, Federation Ambassador; Mirror Entity
        attack Mirror Entity
        = me library 30
        = Mirror Entity +1/+1 0
    """,
    "Sarek with fifteen types": """
        me: Sarek, Federation Ambassador; Craw Wurm; Llanowar Elves; Hill Giant; Memnite; Serra Angel; Air Elemental; Grizzly Bears; Prodigal Sorcerer; Lantern Kami; Goblin Piker
        attack Craw Wurm
        = me library 27
        = Craw Wurm +1/+1 2
        = Sarek, Federation Ambassador +1/+1 2
    """,
    "Wyll's Reversal": """
        me: Craw Wurm; Hill Giant
        me hand: Wyll's Reversal
        opp hand: Murder
        opp cast Murder -> Craw Wurm ...
        cast Wyll's Reversal -> Murder; Hill Giant; Hill Giant
        = me board Craw Wurm
    """,
    "Glen Elendra's Answer": """
        me hand: Glen Elendra's Answer
        opp: Prodigal Sorcerer
        opp hand: Lightning Bolt
        opp activate Prodigal Sorcerer -> me ...
        opp cast Lightning Bolt -> me ...
        cast Glen Elendra's Answer
        = me life 20
        = me count Faerie 2
        = opp graveyard Lightning Bolt
    """,
    "Glen Elendra's Answer to what can't be countered": """
        me hand: Glen Elendra's Answer
        opp hand: Banefire; Shock
        start: opp main
        opp cast Banefire -> 5; me ...
        opp cast Shock -> me ...
        cast Glen Elendra's Answer
        = me life 15
        = me count Faerie 1
    """,
    "Void Mirror": """
        me: Void Mirror
        me hand: Memnite; Llanowar Elves
        cast Memnite
        = me graveyard Memnite
        cast Llanowar Elves
        = me board has Llanowar Elves
    """,
    "Void Mirror with colorless mana": """
        me: Void Mirror
        opp lands: 3 Wastes
        opp hand: Ornithopter; Mind Stone
        start: opp main
        opp cast Mind Stone
        = opp graveyard Mind Stone
    """,
    "Professor Hojo": """
        me: Professor Hojo; Hill Giant; Prodigal Sorcerer; Loxodon Warhammer
        activate Loxodon Warhammer -> Hill Giant
        = me untapped 19
        = me library 29
        activate Loxodon Warhammer -> Professor Hojo
        = me untapped 16
        = me library 29
    """,
    "Loki takes what is targeted": """
        me: Loki, God of Lies
        opp: Hill Giant; Craw Wurm (tapped)
        me hand: Giant Growth
        cast Giant Growth -> Craw Wurm
        = me board has Craw Wurm
        = Craw Wurm untapped
        = Craw Wurm has haste
        = Craw Wurm 9/7
        to opp main
        = opp board has Craw Wurm
    """,
    "Joyful Stormsculptor": """
        me: Joyful Stormsculptor
        me hand: Siege Wurm; Memnite
        cast Siege Wurm
        = opp life 19
        cast Memnite
        = opp life 19
    """,
    "Magmablood Archaic": """
        me: Magmablood Archaic (+1/+1 1); Hill Giant
        me hand: Lightning Helix
        cast Lightning Helix -> opp
        = Hill Giant 5/3
        = Magmablood Archaic 5/3
    """,
    "Jade Orb of Dragonkind": """
        me: Jade Orb of Dragonkind
        me lands: 5 Mountain
        me hand: Volcanic Dragon
        cast Volcanic Dragon
        = Volcanic Dragon 5/5
        = Volcanic Dragon has hexproof
        to opp main
        = Volcanic Dragon has hexproof
        to my main
        = Volcanic Dragon lacks hexproof
        = Volcanic Dragon 5/5
    """,
    "Volshe Tideturner": """
        me: Volshe Tideturner
        me lands: Forest; 4 Wastes
        me hand: Opt; Fugitive Wizard; Kavu Titan
        = me can cast Opt
        = me cant cast Fugitive Wizard
        cast Opt
        = me graveyard Opt
    """,
    "Creeping Peeper": """
        me: Creeping Peeper
        me lands: Wastes
        me hand: Opt; Curiosity
        = me cant cast Opt
        = me can cast Curiosity
    """,
    "Unblinking Observer": """
        me: Unblinking Observer
        me lands: Wastes
        me hand: Opt; Curiosity
        = me can cast Opt
        = me cant cast Curiosity
    """,
    "Quinjet Technician": """
        me: Quinjet Technician
        me lands: Wastes
        me hand: Shock; Goblin Piker
        cast Shock -> opp
        = opp life 18
    """,
    "Quinjet Technician can't pay two for others": """
        me: Quinjet Technician
        me lands: Wastes
        me hand: Boros Reckoner; Stone Rain
        = me cant cast Boros Reckoner
        = me cant cast Stone Rain
    """,
    "Desolation": """
        me: Desolation
        me lands: 2 Plains
        me hand: Healing Salve
        opp lands: 2 Plains
        cast Healing Salve -> Mode 1; opp
        to end
        = me count Plains 1
        = opp count Plains 2
        = me life 18
        = opp life 23
    """,
    "Keldon Firebombers": """
        me lands: 5 Mountain
        opp lands: 2 Island
        me hand: Keldon Firebombers
        cast Keldon Firebombers
        = me count Mountain 3
        = opp count Island 2
    """,
    "Legerdemain": """
        me: Memnite
        opp: Craw Wurm; Sol Ring
        me hand: Legerdemain
        cast Legerdemain -> Memnite; Craw Wurm
        = me board Craw Wurm
        = opp board Memnite; Sol Ring
    """,
    "Legerdemain needs the same type": """
        me: Hill Giant
        opp: Sol Ring
        me hand: Legerdemain
        = me cant cast Legerdemain
    """,
    "Gauntlets of Chaos": """
        me: Gauntlets of Chaos; Hill Giant
        opp: Craw Wurm; Holy Strength (on Craw Wurm)
        activate Gauntlets of Chaos -> Hill Giant; Craw Wurm
        = me board Craw Wurm
        = opp board Hill Giant
        = opp graveyard Holy Strength
        = Craw Wurm 6/4
    """,
    "Eriette takes it while the Aura is there": """
        me: Eriette, the Beguiler
        opp: Hill Giant; Craw Wurm
        me hand: 2 Pacifism; Holy Strength; Claustrophobia; Disenchant
        cast Holy Strength -> Hill Giant
        = opp board Craw Wurm; Hill Giant
        cast Claustrophobia -> Craw Wurm
        = opp board Craw Wurm; Hill Giant
    """,
    "Eriette and the end of it": """
        me: Eriette, the Beguiler
        opp: Hill Giant; Grizzly Bears
        me hand: Pacifism; Disenchant
        cast Pacifism -> Grizzly Bears
        = opp board Hill Giant
        = me board has Grizzly Bears
        cast Disenchant -> Pacifism
        = opp board Grizzly Bears; Hill Giant
    """,
    "Systems Override": """
        opp: Craw Wurm (tapped)
        me hand: Systems Override
        cast Systems Override -> Craw Wurm
        attack Craw Wurm
        = opp life 14
        = Craw Wurm charge 0
        to opp main
        = opp board Craw Wurm
    """,
    "Beckoning Will-o'-Wisp": """
        me: Beckoning Will-o'-Wisp; Hill Giant
        attack Hill Giant
        = opp life 16
    """,
    "Triarch Stalker": """
        me: Triarch Stalker; Hill Giant
        opp: Craw Wurm
        attack Hill Giant
        = opp life 17
    """,
    "War Tax": """
        me: War Tax
        opp: Hill Giant; Craw Wurm
        opp lands: 5 Forest
        start: opp main
        activate War Tax -> 2
        opp attack Hill Giant; Craw Wurm
        = opp untapped 1
        = me life 11
    """,
    "Empty City Ruse": """
        me hand: Empty City Ruse
        opp: Hill Giant
        cast Empty City Ruse -> opp
        to opp main
        = opp cant attack Hill Giant
        to opp main2
        to my main
        to opp combat
        = opp can attack Hill Giant
    """,
    "Saw": """
        me: Hill Giant; Saw (on Hill Giant); Memnite
        attack Hill Giant -> yes; Memnite
        = me graveyard Memnite
        = me library 29
        = opp life 15
    """,
    "Stangg and what is on him": """
        me: Stangg, Echo Warrior; Holy Strength (on Stangg, Echo Warrior); Loxodon Warhammer (on Stangg, Echo Warrior)
        attack Stangg, Echo Warrior
        = opp life 6
        = me life 34
        = me count Human 2
        = me count Equipment 2
        to opp main
        = me count Human 1
        = me count Equipment 1
        = me count Aura 1
    """,
    "Diaochan": """
        me: Diaochan, Artful Beauty; Hill Giant
        opp: Craw Wurm; Memnite
        activate Diaochan, Artful Beauty -> Craw Wurm; Hill Giant
        = opp board Memnite
        = me board Diaochan, Artful Beauty
        to my main2
        = me cant activate Diaochan, Artful Beauty
    """,
    "Triton Tactics": """
        opp: Craw Wurm; Hill Giant
        me: Wall of Stone; Memnite
        me hand: Triton Tactics
        start: opp main
        opp attack Craw Wurm; Hill Giant | Wall of Stone blocks Craw Wurm
        = Craw Wurm tapped
    """,
    "Serene Master": """
        me: Serene Master
        opp: Craw Wurm
        start: opp main
        opp attack Craw Wurm | Serene Master blocks Craw Wurm -> Craw Wurm
        = me board Serene Master
        = opp graveyard Craw Wurm
    """,
    "Cyber Conversion": """
        opp: Craw Wurm
        me hand: Cyber Conversion
        cast Cyber Conversion -> Craw Wurm
        = Craw Wurm 2/2
        = Craw Wurm is artifact
        = Craw Wurm is Cyberman
        = Craw Wurm isnt green
    """,
    "Freelance Muscle": """
        me: Freelance Muscle; Wall of Stone; Craw Wurm
        opp: Leviathan
        attack Freelance Muscle
        = Freelance Muscle 12/12
    """,
    "Vhati il-Dal": """
        me: Vhati il-Dal
        opp: Craw Wurm
        activate Vhati il-Dal -> Craw Wurm; Mode 2
        = Craw Wurm 6/1
        to my main
        activate Vhati il-Dal -> Craw Wurm; Mode 1
        = Craw Wurm 1/4
    """,
    "Fractalize": """
        opp: Craw Wurm
        me hand: Fractalize
        cast Fractalize -> 2; Craw Wurm
        = Craw Wurm 3/3
        = Craw Wurm is blue
        = Craw Wurm is Fractal
        = Craw Wurm isnt Wurm
    """,
    "Mercurial Transformation": """
        opp: Air Elemental; Sol Ring
        me hand: 2 Mercurial Transformation
        cast Mercurial Transformation -> Air Elemental; Mode 1
        = Air Elemental 1/1
        = Air Elemental lacks flying
        = Air Elemental is Frog
        cast Mercurial Transformation -> Sol Ring; Mode 2
        = Sol Ring 4/4
        = Sol Ring isnt artifact
        to opp main
        = Air Elemental 4/4
        = Sol Ring is artifact
    """,
    "Behind the Mask": """
        me: Sol Ring; Craw Wurm
        me hand: Behind the Mask
        cast Behind the Mask -> Sol Ring
        = Sol Ring 4/3
        = Sol Ring is creature
    """,
    "Behind the Mask with evidence": """
        opp: Craw Wurm
        me graveyard: Craw Wurm
        me hand: Behind the Mask
        cast Behind the Mask -> kicked; Craw Wurm
        = Craw Wurm 1/1
        = me exile Craw Wurm
    """,
    "Attack-in-the-Box": """
        me: Attack-in-the-Box
        attack Attack-in-the-Box -> yes
        = opp life 14
        to opp main
        = me graveyard Attack-in-the-Box
    """,
    "Tears of Rage only while attacking": """
        me: Hill Giant
        me hand: Tears of Rage
        = me cant cast Tears of Rage
    """,
    "Kosei": """
        me: Kosei, Penitent Warlord (+1/+1 1); Holy Strength (on Kosei, Penitent Warlord); Loxodon Warhammer (on Kosei, Penitent Warlord)
        attack Kosei, Penitent Warlord
        = opp life 15
        = me library 25
    """,
    "Kosei without a counter": """
        me: Kosei, Penitent Warlord; Holy Strength (on Kosei, Penitent Warlord); Loxodon Warhammer (on Kosei, Penitent Warlord)
        attack Kosei, Penitent Warlord
        = opp life 16
        = me library 30
    """,
    "Heliod's Punishment": """
        me hand: Heliod's Punishment
        opp: Prodigal Sorcerer
        cast Heliod's Punishment -> Prodigal Sorcerer
        = Heliod's Punishment task 4
        = opp cant attack Prodigal Sorcerer
        opp activate Prodigal Sorcerer
        = Heliod's Punishment task 3
        = me life 20
    """,
    "The last task": """
        me: Prodigal Sorcerer
        opp: Heliod's Punishment (on Prodigal Sorcerer) (task 1)
        activate Prodigal Sorcerer
        = opp graveyard Heliod's Punishment
    """,
    "Infinite Reflection": """
        me: Craw Wurm; Hill Giant
        me hand: Infinite Reflection; Memnite
        cast Infinite Reflection -> Craw Wurm
        = me count Wurm 2
        cast Memnite
        = me count Wurm 3
    """,
    "Frantic Scapegoat": """
        me hand: Frantic Scapegoat; Memnite
        cast Frantic Scapegoat
        = Frantic Scapegoat has menace
        cast Memnite -> Memnite
        = Memnite has menace
        = Frantic Scapegoat lacks menace
    """,
    "Berg Strider without snow": """
        me hand: Berg Strider
        opp: Hill Giant
        cast Berg Strider -> Hill Giant
        = Hill Giant tapped
        to opp main
        = Hill Giant untapped
    """,
    "Berg Strider with snow": """
        me lands: 5 Snow-Covered Island
        me hand: Berg Strider
        opp: Hill Giant
        cast Berg Strider -> Hill Giant
        to opp main
        = Hill Giant tapped
        to my main
        to opp main
        = Hill Giant untapped
    """,
    "Fear of Immobility": """
        me hand: Fear of Immobility
        opp: Hill Giant
        cast Fear of Immobility -> Hill Giant
        = Hill Giant tapped
        = Hill Giant stun 1
    """,
    "Fear of Immobility at home": """
        me hand: Fear of Immobility
        me: Hill Giant
        cast Fear of Immobility -> Hill Giant
        = Hill Giant tapped
        = Hill Giant stun 0
    """,
    "Voracious Dragon": """
        me: Goblin Piker; Hill Giant
        me hand: Voracious Dragon
        cast Voracious Dragon -> Goblin Piker; Hill Giant; opp
        = Voracious Dragon 6/6
        = opp life 18
    """,
    "Kiora of Fire and Ashes": """
        me hand: Kiora of Fire and Ashes
        cast Kiora of Fire and Ashes
        = me count Dragon 1
        activate Kiora of Fire and Ashes
        = me count Dragon 2
    """,
    "Emrakul's Evangel": """
        me: Emrakul's Evangel; Hill Giant; Memnite; Eldrazi Skyspawner
        activate Emrakul's Evangel -> Hill Giant; Memnite
        = me count Horror 3
    """,
    "Lethal Throwdown": """
        me: Memnite; Hill Giant (+1/+1 1)
        opp: Craw Wurm
        me hand: Lethal Throwdown
        cast Lethal Throwdown -> Craw Wurm; Hill Giant
        = opp graveyard Craw Wurm
    """,
    "Devouring Greed": """
        me: Lantern Kami; Kami of Old Stone; Hill Giant
        me hand: Devouring Greed
        cast Devouring Greed -> kicked; opp; Lantern Kami; Kami of Old Stone
        = opp life 14
        = me life 26
        = me board Hill Giant
    """,
    "Devouring Greed alone": """
        me: Lantern Kami
        me hand: Devouring Greed
        cast Devouring Greed -> opp
        = opp life 18
        = me life 22
    """,
    "Devouring Rage": """
        me: Lantern Kami; Hill Giant
        me hand: Devouring Rage
        cast Devouring Rage -> kicked; Hill Giant; Lantern Kami
        = Hill Giant 9/3
    """,
    "Inniaz with two players": """
        me: Inniaz, the Gale Force; Air Elemental; Serra Angel; Sol Ring
        opp: Hill Giant
        attack Inniaz, the Gale Force; Air Elemental; Serra Angel -> Hill Giant; Sol Ring
        = me board has Hill Giant
        = opp board Sol Ring
    """,
    "Ravager Wurm": """
        me hand: Ravager Wurm
        opp: Rishadan Port
        cast Ravager Wurm -> Mode 2; Rishadan Port
        = opp graveyard Rishadan Port
    """,
    "Serrated Arrows": """
        me hand: Serrated Arrows
        opp: Hill Giant
        cast Serrated Arrows
        = Serrated Arrows arrowhead 3
        activate Serrated Arrows -> Hill Giant
        = Hill Giant 2/2
    """,
    "Serrated Arrows, used up": """
        me: Serrated Arrows
        start: opp main
        to my main
        = me graveyard Serrated Arrows
    """,
    "Squirrel Squatters without a visit": """
        me: Squirrel Squatters
        attack Squirrel Squatters
        = me count Squirrel 1
        = opp life 16
    """,
}

KINDS = [
    "Advisor",
    "Arcane",
    "Artificer",
    "Aura",
    "Avatar",
    "Borg",
    "Cyberman",
    "Djinn",
    "Dragon",
    "Eldrazi",
    "Elemental",
    "Equipment",
    "Eye",
    "Faerie",
    "Forest",
    "Fractal",
    "Frog",
    "Giant",
    "Goat",
    "Goblin",
    "God",
    "Homunculus",
    "Horror",
    "Human",
    "Island",
    "Kiora",
    "Lesson",
    "Merfolk",
    "Monk",
    "Mountain",
    "Necron",
    "Nightmare",
    "Noble",
    "Octopus",
    "Ogre",
    "Plains",
    "Rhino",
    "Samurai",
    "Scientist",
    "Shaman",
    "Soldier",
    "Sorcerer",
    "Spacecraft",
    "Spirit",
    "Squirrel",
    "Swamp",
    "Toy",
    "Treasure",
    "Villain",
    "Vulcan",
    "Warlock",
    "Warrior",
    "Wizard",
    "Wurm",
]

PARSER = Parser(KINDS)


@pytest.mark.parametrize("title", GAMES)
def test_games(title: str) -> None:
    play(title, GAMES[title], CARDS, PARSER)
