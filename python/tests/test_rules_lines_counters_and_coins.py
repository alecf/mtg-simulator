"""A third part of what single cards say, played.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest
from test_rules_lines_combat_and_counters import play

from mtg_cards import Parser

#: Type, mana cost, power and toughness or loyalty, and text.
CARDS = {
    "Angry Mob": (
        "Creature — Human",
        "{2}{W}{W}",
        "2+*/2+*",
        "Trample\n"
        "During your turn, Angry Mob's power and toughness are each equal to 2 plus the number "
        "of Swamps your opponents control. During turns other than yours, Angry Mob's power and "
        "toughness are each 2.",
    ),
    "Arm the Cathars": (
        "Sorcery",
        "{1}{W}{W}",
        "",
        "Until end of turn, target creature gets +3/+3, up to one other target creature gets "
        "+2/+2, and up to one other target creature gets +1/+1. Those creatures gain vigilance "
        "until end of turn.",
    ),
    "Artificer's Hex": (
        "Enchantment — Aura",
        "{B}",
        "",
        "Enchant Equipment\n"
        "At the beginning of your upkeep, if enchanted Equipment is attached to a creature, "
        "destroy that creature.",
    ),
    "Aura Graft": (
        "Instant",
        "{1}{U}",
        "",
        "Gain control of target Aura that's attached to a permanent. Attach it to another "
        "permanent it can enchant.",
    ),
    "Ballroom Brawlers": (
        "Creature — Human Warrior",
        "{3}{W}{W}",
        "3/5",
        "Whenever this creature attacks, this creature and up to one other target creature you "
        "control both gain your choice of first strike or lifelink until end of turn.",
    ),
    "Bewitching Leechcraft": (
        "Enchantment — Aura",
        "{1}{U}",
        "",
        "Enchant creature\n"
        "When this Aura enters, tap enchanted creature.\n"
        'Enchanted creature has "If this creature would untap during your untap step, remove a '
        "+1/+1 counter from it instead. If you do, untap it.\" (Otherwise, it doesn't untap.)",
    ),
    "Blood Lust": (
        "Instant",
        "{1}{R}",
        "",
        "If target creature has toughness 5 or greater, it gets +4/-4 until end of turn. "
        "Otherwise, it gets +4/-X until end of turn, where X is its toughness minus 1.",
    ),
    "Bronze Cudgels": (
        "Artifact — Equipment",
        "{1}",
        "",
        "{2}: Until end of turn, equipped creature gets +X/+0, where X is the number of times "
        "this ability has resolved this turn.\n"
        "Equip {1} ({1}: Attach to target creature you control. Equip only as a sorcery.)",
    ),
    "Captured by the Consulate": (
        "Enchantment — Aura",
        "{3}{W}",
        "",
        "Enchant creature you don't control\n"
        "Enchanted creature can't attack.\n"
        "Whenever an opponent casts a spell, if it has a single target, change the target to "
        "enchanted creature if able.",
    ),
    "Chaos Moon": (
        "Enchantment",
        "{3}{R}",
        "",
        "At the beginning of each upkeep, count the number of permanents. If the number is odd, "
        "until end of turn, red creatures get +1/+1 and whenever a player taps a Mountain for "
        "mana, that player adds an additional {R}. If the number is even, until end of turn, red "
        "creatures get -1/-1 and if a player taps a Mountain for mana, that Mountain produces "
        "colorless mana instead of any other type.",
    ),
    "Concussive Bolt": (
        "Sorcery",
        "{3}{R}{R}",
        "",
        "Concussive Bolt deals 4 damage to target player or planeswalker.\n"
        "Metalcraft — If you control three or more artifacts, creatures controlled by that "
        "player or by that planeswalker's controller can't block this turn.",
    ),
    "Death Match": (
        "Enchantment",
        "{3}{B}",
        "",
        "Whenever a creature enters, that creature's controller may have target creature of "
        "their choice get -3/-3 until end of turn.",
    ),
    "Dismantle": (
        "Sorcery",
        "{2}{R}",
        "",
        "Destroy target artifact. If that artifact had counters on it, put that many +1/+1 "
        "counters or charge counters on an artifact you control.",
    ),
    "Dominaria's Judgment": (
        "Instant",
        "{2}{W}",
        "",
        "Until end of turn, creatures you control gain protection from white if you control a "
        "Plains, from blue if you control an Island, from black if you control a Swamp, from red "
        "if you control a Mountain, and from green if you control a Forest.",
    ),
    "Done for the Day": (
        "Enchantment",
        "{2}{G}",
        "",
        "At the beginning of your end step, if you control an Employee, a Performer, or a Robot, "
        "you may get {TK} or create a Treasure token. If you control all three, you may put a "
        "sticker on a nonland permanent you own.",
    ),
    "Eliminate the Impossible": (
        "Instant",
        "{1}{U}",
        "",
        "Investigate. Creatures your opponents control get -2/-0 until end of turn. If any of "
        "them are suspected, they're no longer suspected. (To investigate, create a Clue token. "
        'It\'s an artifact with "{2}, Sacrifice this token: Draw a card.")',
    ),
    "Everflame Eidolon": (
        "Enchantment Creature — Spirit",
        "{1}{R}",
        "1/1",
        "Bestow {2}{R} (If you cast this card for its bestow cost, it's an Aura spell with "
        "enchant creature. It becomes a creature again if it's not attached.)\n"
        "{R}: This creature gets +1/+0 until end of turn. If it's an Aura, enchanted creature "
        "gets +1/+0 until end of turn instead.\n"
        "Enchanted creature gets +1/+1.",
    ),
    "Evil's Thrall": (
        "Sorcery",
        "{2}{R}",
        "",
        "Gain control of target creature until end of turn. If you control a Villain with "
        "greater mana value than that creature, gain control of that creature until the end of "
        "your next turn instead. Untap that creature. It gains haste until end of turn.",
    ),
    "Gideon's Triumph": (
        "Instant",
        "{1}{W}",
        "",
        "Target opponent sacrifices a creature of their choice that attacked or blocked this "
        "turn. If you control a Gideon planeswalker, that player sacrifices two of those "
        "creatures of their choice instead.",
    ),
    "Glittering Lion": (
        "Creature — Cat",
        "{2}{W}",
        "2/2",
        "Prevent all damage that would be dealt to this creature.\n"
        '{3}: Until end of turn, this creature loses "Prevent all damage that would be dealt to '
        'this creature." Any player may activate this ability.',
    ),
    "Glittering Lynx": (
        "Creature — Cat",
        "{W}",
        "1/1",
        "Prevent all damage that would be dealt to this creature.\n"
        '{2}: Until end of turn, this creature loses "Prevent all damage that would be dealt to '
        'this creature." Any player may activate this ability.',
    ),
    "Goblin Artisans": (
        "Creature — Goblin Artificer",
        "{R}",
        "1/1",
        "{T}: Flip a coin. If you win the flip, draw a card. If you lose the flip, counter "
        "target artifact spell you control that isn't the target of an ability from another "
        "creature named Goblin Artisans.",
    ),
    "Graceful Takedown": (
        "Sorcery",
        "{1}{G}",
        "",
        "Any number of target enchanted creatures you control and up to one other target "
        "creature you control each deal damage equal to their power to target creature you don't "
        "control.",
    ),
    "Haunted Plate Mail": (
        "Artifact — Equipment",
        "{4}",
        "",
        "Equipped creature gets +4/+4.\n"
        "{0}: Until end of turn, this permanent becomes a 4/4 Spirit artifact creature that's no "
        "longer an Equipment. Activate only if you control no creatures.\n"
        "Equip {4} ({4}: Attach to target creature you control. Equip only as a sorcery.)",
    ),
    "Hellcat, Undying Vigilante": (
        "Legendary Creature — Human Hero",
        "{G}{G}",
        "2/2",
        "Haste\n"
        "When Hellcat dies, return her to the battlefield under her owner's control with a +1/+1 "
        "counter on her. She loses all abilities and gains haste.",
    ),
    "Imaginary Threats": (
        "Instant",
        "{2}{U}{U}",
        "",
        "Creatures target opponent controls attack this turn if able. During that player's next "
        "untap step, creatures they control don't untap.\n"
        "Cycling {2} ({2}, Discard this card: Draw a card.)",
    ),
    "Jean-Luc, Mon Capitaine": (
        "Legendary Creature — Human Officer",
        "{2}{U}{R}{W}",
        "5/3",
        "Flying\n"
        "Federation — Faeries you control enter with an additional +1/+1 counter on them for "
        "each creature type among non-Borg creatures you already control.",
    ),
    "La Forge, Thoughtful as Ever": (
        "Legendary Creature — Human Artificer",
        "{3}{U}",
        "2/4",
        "{T}: For each permanent you control that you've put a counter on this turn, create a "
        "1/1 blue Faerie creature token with flying.",
    ),
    "Laccolith Rig": (
        "Enchantment — Aura",
        "{R}",
        "",
        "Enchant creature\n"
        "Whenever enchanted creature becomes blocked, you may have it deal damage equal to its "
        "power to target creature. If you do, the first creature assigns no combat damage this "
        "turn.",
    ),
    "Lim-Dûl the Necromancer": (
        "Legendary Creature — Human Wizard",
        "{5}{B}{B}",
        "4/4",
        "Whenever a creature an opponent controls dies, you may pay {1}{B}. If you do, return "
        "that card to the battlefield under your control. If it's a creature, it's a Zombie in "
        "addition to its other creature types.\n"
        "{1}{B}: Regenerate target Zombie.",
    ),
    "Magma Pummeler": (
        "Creature — Elemental",
        "{X}{R}{R}",
        "0/0",
        "This creature enters with X +1/+1 counters on it.\n"
        "If damage would be dealt to this creature while it has a +1/+1 counter on it, prevent "
        "that damage and remove that many +1/+1 counters from it. When one or more counters are "
        "removed from this creature this way, it deals that much damage to any target.",
    ),
    "Magnanimous Magistrate": (
        "Creature — Human Advisor",
        "{5}{W}",
        "3/4",
        "This creature enters with five reprieve counters on it.\n"
        "Whenever another nontoken creature you control dies, if its mana value was 1 or "
        "greater, you may remove that many reprieve counters from this creature. If you do, "
        "return that card to the battlefield under its owner's control.",
    ),
    "Maze's Mantle": (
        "Enchantment — Aura",
        "{2}{G}",
        "",
        "Flash\n"
        "Enchant creature\n"
        "When this Aura enters, if enchanted creature has toxic, that creature gains hexproof "
        "until end of turn.\n"
        "Enchanted creature gets +2/+2.",
    ),
    "Meddle": (
        "Instant",
        "{1}{U}",
        "",
        "If target spell has only one target and that target is a creature, change that spell's "
        "target to another creature.",
    ),
    "Mindbender Spores": (
        "Creature — Fungus Wall",
        "{2}{G}",
        "0/1",
        "Defender (This creature can't attack.)\n"
        "Flying\n"
        "Whenever this creature blocks a creature, put four fungus counters on that creature. "
        "The creature gains \"This creature doesn't untap during your untap step if it has a "
        'fungus counter on it" and "At the beginning of your upkeep, remove a fungus counter '
        'from this creature."',
    ),
    "Mindsparker": (
        "Creature — Elemental",
        "{1}{R}{R}",
        "3/2",
        "First strike (This creature deals combat damage before creatures without first strike.)\n"
        "Whenever an opponent casts a white or blue instant or sorcery spell, this creature "
        "deals 2 damage to that player.",
    ),
    "Moonhold": (
        "Instant",
        "{2}{R/W}",
        "",
        "Target player can't play lands this turn if {R} was spent to cast this spell and can't "
        "cast creature spells this turn if {W} was spent to cast this spell. (Do both if {R}{W} "
        "was spent.)",
    ),
    "Musician": (
        "Creature — Human Wizard",
        "{2}{U}",
        "1/3",
        "Cumulative upkeep {1} (At the beginning of your upkeep, put an age counter on this "
        "permanent, then sacrifice it unless you pay its upkeep cost for each age counter on "
        "it.)\n"
        "{T}: Put a music counter on target creature. If it doesn't have \"At the beginning of "
        'your upkeep, destroy this creature unless you pay {1} for each music counter on it," it '
        "gains that ability.",
    ),
    "Odric, Blood-Cursed": (
        "Legendary Creature — Vampire Soldier",
        "{1}{R}{W}",
        "3/3",
        "When Odric enters, create X Blood tokens, where X is the number of abilities from among "
        "flying, first strike, double strike, deathtouch, haste, hexproof, indestructible, "
        "lifelink, menace, reach, trample, and vigilance found among creatures you control. "
        "(Count each ability only once.)",
    ),
    "Ogre Marauder": (
        "Creature — Ogre Warrior",
        "{1}{B}{B}",
        "3/1",
        'Whenever this creature attacks, it gains "this creature can\'t be blocked" until end of '
        "turn unless defending player sacrifices a creature of their choice.",
    ),
    "Preacher": (
        "Creature — Human Cleric",
        "{1}{W}{W}",
        "1/1",
        "You may choose not to untap this creature during your untap step.\n"
        "{T}: For as long as this creature remains tapped, gain control of target creature of an "
        "opponent's choice they control.",
    ),
    "Price of Betrayal": (
        "Sorcery",
        "{B}",
        "",
        "Remove up to five counters from target artifact, creature, planeswalker, or opponent.",
    ),
    "Quantum Reduction": (
        "Enchantment — Aura",
        "{1}{U}",
        "",
        "Teamwork 2 (As an additional cost to cast this spell, you may tap any number of "
        "creatures you control with total power 2 or more.)\n"
        "You may cast this spell as though it had flash if it's cast using teamwork.\n"
        "Enchant creature\n"
        "Enchanted creature gets -5/-0 and loses all abilities.",
    ),
    "Quicksilver Dragon": (
        "Creature — Dragon",
        "{4}{U}{U}",
        "5/5",
        "Flying\n"
        "{U}: If target spell has only one target and that target is this creature, change that "
        "spell's target to another creature.\n"
        "Morph {4}{U} (You may cast this card face down as a 2/2 creature for {3}. Turn it face "
        "up any time for its morph cost.)",
    ),
    "Rhino, Terrible Trampler": (
        "Legendary Creature — Human Villain",
        "{4}{G}{G}",
        "7/6",
        "Trample\n"
        "When Rhino enters, destroy target artifact or land. Distribute three +1/+1 counters "
        "among up to three other target creatures. They gain trample until end of turn.",
    ),
    "Riding the Dilu Horse": (
        "Sorcery",
        "{2}{G}",
        "",
        "Target creature gets +2/+2 and gains horsemanship. (It can't be blocked except by "
        "creatures with horsemanship. This effect lasts indefinitely.)",
    ),
    "Rocket Launcher": (
        "Artifact",
        "{4}",
        "",
        "{2}: This artifact deals 1 damage to any target. Destroy this artifact at the beginning "
        "of the next end step. Activate only if you've controlled this artifact continuously "
        "since the beginning of your most recent turn.",
    ),
    "Shuriken": (
        "Artifact — Equipment",
        "{1}",
        "",
        'Equipped creature has "{T}, Unattach Shuriken: Shuriken deals 2 damage to target '
        "creature. That creature's controller gains control of Shuriken unless it was unattached "
        'from a Ninja."\n'
        "Equip {2} ({2}: Attach to target creature you control. Equip only as a sorcery.)",
    ),
    "Simic Guildmage": (
        "Creature — Elf Wizard",
        "{G/U}{G/U}",
        "2/2",
        "({G/U} can be paid with either {G} or {U}.)\n"
        "{1}{G}: Move a +1/+1 counter from target creature onto another target creature with the "
        "same controller.\n"
        "{1}{U}: Attach target Aura attached to a permanent to another permanent with the same "
        "controller.",
    ),
    "Sky Swallower": (
        "Creature — Leviathan",
        "{3}{U}{U}",
        "8/8",
        "Flying\n"
        "When this creature enters, target opponent gains control of all other permanents you "
        "control.",
    ),
    "Skyfire Kirin": (
        "Legendary Creature — Kirin Spirit",
        "{2}{R}{R}",
        "3/3",
        "Flying\n"
        "Whenever you cast a Spirit or Arcane spell, you may gain control of target creature "
        "with that spell's mana value until end of turn.",
    ),
    "Spark Rupture": (
        "Enchantment",
        "{2}{W}",
        "",
        "When this enchantment enters, draw a card.\n"
        "Each planeswalker with one or more loyalty counters on it loses all abilities and is a "
        "creature with power and toughness each equal to the number of loyalty counters on it.",
    ),
    "Spatial Binding": (
        "Enchantment",
        "{U}{B}",
        "",
        "Pay 1 life: Until your next upkeep, target permanent can't phase out.",
    ),
    "Sulu, Heroic Helmsman": (
        "Legendary Creature — Human Pilot",
        "{1}{W}",
        "2/2",
        "Sulu stations Spacecraft and crews Vehicles as though his power were tripled.",
    ),
    "Thrull Wizard": (
        "Creature — Thrull Wizard",
        "{2}{B}",
        "1/1",
        "{1}{B}: Counter target black spell unless that spell's controller pays {B} or {3}.",
    ),
    "Touch of Moonglove": (
        "Instant",
        "{B}",
        "",
        "Target creature you control gets +1/+0 and gains deathtouch until end of turn. Whenever "
        "a creature dealt damage by that creature dies this turn, its controller loses 2 life. "
        "(Any amount of damage a creature with deathtouch deals to a creature is enough to "
        "destroy it.)",
    ),
    "Tsabo's Assassin": (
        "Creature — Phyrexian Zombie Assassin",
        "{2}{B}{B}",
        "1/1",
        "{T}: Destroy target creature if it shares a color with the most common color among all "
        "permanents or a color tied for most common. A creature destroyed this way can't be "
        "regenerated.",
    ),
    "Tsabo's Web": (
        "Artifact",
        "{2}",
        "",
        "When this artifact enters, draw a card.\n"
        "Each land with an activated ability that isn't a mana ability doesn't untap during its "
        "controller's untap step.",
    ),
    "Tundra Fumarole": (
        "Snow Sorcery",
        "{1}{R}{R}",
        "",
        "Tundra Fumarole deals 4 damage to target creature or planeswalker. Add {C} for each {S} "
        "spent to cast this spell. Until end of turn, you don't lose this mana as steps and "
        "phases end. ({S} is mana from a snow source.)",
    ),
    "Turf War": (
        "Enchantment",
        "{4}{R}",
        "",
        "When this enchantment enters, for each player, put a contested counter on target land "
        "that player controls.\n"
        "Whenever a creature deals combat damage to a player, if that player controls one or "
        "more lands with contested counters on them, that creature's controller gains control of "
        "one of those lands of their choice and untaps it.",
    ),
    "Undergrowth": (
        "Instant",
        "{G}",
        "",
        "As an additional cost to cast this spell, you may pay {2}{R}.\n"
        "Prevent all combat damage that would be dealt this turn. If this spell's additional "
        "cost was paid, this effect doesn't affect combat damage that would be dealt by red "
        "creatures.",
    ),
    "Voidpouncer": (
        "Creature — Eldrazi",
        "{1}{R}",
        "3/1",
        "Devoid (This card has no color.)\n"
        "Kicker {2}{C} (You may pay an additional {2}{C} as you cast this spell.)\n"
        "If this creature was kicked, it enters with two +1/+1 counters and a trample counter on "
        "it and with haste.",
    ),
    "Waiting in the Weeds": (
        "Sorcery",
        "{1}{G}{G}",
        "",
        "Each player creates a 1/1 green Cat creature token for each untapped Forest they control.",
    ),
    "Warrior's Blades": (
        "Artifact — Equipment",
        "{2}{R}{W}",
        "",
        "When this Equipment enters, it deals 3 damage to any target and you gain 3 life.\n"
        "Equipped creature gets +2/+1.\n"
        "Equip {3}. This ability costs {1} less to activate for each +1/+1 counter on the "
        "creature it targets.",
    ),
    "Whipgrass Entangler": (
        "Creature — Human Cleric",
        "{2}{W}",
        "1/3",
        "{1}{W}: Until end of turn, target creature gains \"This creature can't attack or block "
        'unless its controller pays {1} for each Cleric on the battlefield."',
    ),
    "Withering Wisps": (
        "Enchantment",
        "{1}{B}{B}",
        "",
        "At the beginning of the end step, if no creatures are on the battlefield, sacrifice "
        "this enchantment.\n"
        "{B}: This enchantment deals 1 damage to each creature and each player. Activate no more "
        "times each turn than the number of snow Swamps you control.",
    ),
}

GAMES = {
    "Sulu, Heroic Helmsman": """
        me: Sulu, Heroic Helmsman; Consulate Dreadnought
        activate Consulate Dreadnought -> Sulu, Heroic Helmsman
        = Consulate Dreadnought is creature
    """,
    "Odric, Blood-Cursed": """
        me: Serra Angel; Air Elemental; Glint Hawk; Craw Wurm
        opp: Typhoid Rats
        me hand: Odric, Blood-Cursed
        cast Odric, Blood-Cursed
        = me count Blood 2
    """,
    "Tsabo's Web": """
        me: Tsabo's Web; Mishra's Factory (tapped)
        me lands: Island
        opp: Llanowar Wastes (tapped)
        to opp main
        = Llanowar Wastes untapped
        to my main
        = Mishra's Factory tapped
    """,
    "Bronze Cudgels": """
        me: Hill Giant; Bronze Cudgels (on Hill Giant)
        activate Bronze Cudgels
        = Hill Giant 4/3
        activate Bronze Cudgels
        = Hill Giant 6/3
        to opp main
        = Hill Giant 3/3
        activate Bronze Cudgels
        = Hill Giant 4/3
    """,
    "Lim-Dûl the Necromancer": """
        me: Lim-Dûl the Necromancer
        opp: Hill Giant
        me hand: Murder
        cast Murder -> Hill Giant; yes
        = me board Lim-Dûl the Necromancer; Hill Giant
        = Hill Giant is Zombie
        = Hill Giant is Giant
        activate Lim-Dûl the Necromancer -> Hill Giant
    """,
    "Captured by the Consulate": """
        opp: Hill Giant
        me: Craw Wurm
        me hand: Captured by the Consulate
        opp hand: Murder
        cast Captured by the Consulate -> Hill Giant
        to opp main
        = opp cant attack Hill Giant
        opp cast Murder -> Craw Wurm
        = opp graveyard Murder; Hill Giant
        = me board Craw Wurm
    """,
    "Captured by the Consulate if able": """
        opp: Hill Giant
        me hand: Captured by the Consulate
        opp hand: Lava Spike
        cast Captured by the Consulate -> Hill Giant
        to opp main
        opp cast Lava Spike -> me
        = me life 17
        = Hill Giant damage 0
    """,
    "Evil's Thrall": """
        opp: Hill Giant
        me hand: Evil's Thrall
        cast Evil's Thrall -> Hill Giant
        = me can attack Hill Giant
        to opp main
        = opp board Hill Giant
    """,
    "Evil's Thrall and a Villain": """
        me: Rhino, Terrible Trampler
        opp: Hill Giant (tapped)
        me hand: Evil's Thrall
        cast Evil's Thrall -> Hill Giant
        = Hill Giant untapped
        to opp main
        = me board has Hill Giant
        = Hill Giant lacks haste
        to my main
        = me board has Hill Giant
        to opp main
        = opp board Hill Giant
    """,
    "Mindsparker": """
        me: Mindsparker
        opp hand: Shock; Opt
        opp cast Shock -> me
        = opp life 20
        opp cast Opt
        = opp life 18
    """,
    "Simic Guildmage": """
        me: Simic Guildmage; Hill Giant (+1/+1 2); Grizzly Bears
        opp: Craw Wurm
        activate Simic Guildmage -> Hill Giant; Grizzly Bears
        = Hill Giant +1/+1 1
        = Grizzly Bears +1/+1 1
    """,
    "Simic Guildmage and an Aura": """
        me: Simic Guildmage
        opp: Craw Wurm; Hill Giant; Holy Strength (on Craw Wurm)
        activate Simic Guildmage #2 -> Holy Strength; Hill Giant
        = Hill Giant 4/5
        = Craw Wurm 6/4
        = opp board has Holy Strength
    """,
    "Magma Pummeler": """
        me: Magma Pummeler (+1/+1 5)
        opp hand: Lightning Bolt; Lava Axe
        opp cast Lightning Bolt -> Magma Pummeler; opp
        = Magma Pummeler 2/2
        = Magma Pummeler damage 0
        = opp life 17
    """,
    "Magma Pummeler and more damage than counters": """
        me: Magma Pummeler (+1/+1 2); Glorious Anthem
        opp hand: Lightning Bolt
        opp cast Lightning Bolt -> Magma Pummeler; opp
        = Magma Pummeler 1/1
        = opp life 18
    """,
    "Artificer's Hex": """
        opp: Hill Giant; Bonesplitter (on Hill Giant); Craw Wurm
        me hand: Artificer's Hex
        cast Artificer's Hex -> Bonesplitter
        to opp main
        = opp board Bonesplitter; Craw Wurm; Hill Giant
        to my main
        = opp board Bonesplitter; Craw Wurm
        to opp main
        to my main
        = opp board Bonesplitter; Craw Wurm
    """,
    "Blood Lust": """
        me: Craw Wurm; Wall of Stone; Memnite
        me hand: 3 Blood Lust
        cast Blood Lust -> Craw Wurm
        = Craw Wurm 10/1
        cast Blood Lust -> Wall of Stone
        = Wall of Stone 4/4
        cast Blood Lust -> Memnite
        = Memnite 5/1
    """,
    "Hellcat, Undying Vigilante": """
        me: Hellcat, Undying Vigilante
        opp hand: 2 Murder
        opp cast Murder -> Hellcat, Undying Vigilante
        = Hellcat, Undying Vigilante 3/3
        = Hellcat, Undying Vigilante has haste
        opp cast Murder -> Hellcat, Undying Vigilante
        = me graveyard Hellcat, Undying Vigilante
    """,
    "Rhino, Terrible Trampler": """
        me hand: Rhino, Terrible Trampler
        me: Grizzly Bears; Hill Giant
        opp: Sol Ring
        cast Rhino, Terrible Trampler -> Sol Ring; Grizzly Bears; Hill Giant; 2 to Grizzly Bears
        = opp board none
        = Grizzly Bears 4/4
        = Hill Giant 4/4
        = Hill Giant has trample
    """,
    "Voidpouncer alone": """
        me hand: Voidpouncer
        cast Voidpouncer
        = Voidpouncer 3/1
        = Voidpouncer lacks haste
    """,
    "Maze's Mantle": """
        me: Hill Giant; Blightbelly Rat
        me hand: 2 Maze's Mantle
        cast Maze's Mantle -> Blightbelly Rat
        = Blightbelly Rat has hexproof
        = Blightbelly Rat 4/4
        cast Maze's Mantle -> Hill Giant
        = Hill Giant lacks hexproof
        to opp main
        = Blightbelly Rat lacks hexproof
    """,
    "Meddle": """
        me: Craw Wurm
        opp: Hill Giant; Memnite
        me hand: Meddle
        opp hand: Murder
        opp cast Murder -> Craw Wurm ...
        cast Meddle -> Murder; Hill Giant
        = me board Craw Wurm
        = opp board Memnite
    """,
    "Meddle and a player": """
        me: Craw Wurm
        me hand: Meddle
        opp hand: Shock
        opp cast Shock -> me ...
        cast Meddle
        = me life 18
    """,
    "Quicksilver Dragon": """
        me: Quicksilver Dragon; Memnite
        opp: Hill Giant
        opp hand: 2 Murder
        opp cast Murder -> Quicksilver Dragon ...
        activate Quicksilver Dragon -> Hill Giant
        = opp board none
        opp cast Murder -> Memnite ...
        activate Quicksilver Dragon
        = me board Quicksilver Dragon
    """,
    "Aura Graft": """
        opp: Craw Wurm; Pacifism (on Craw Wurm)
        me: Hill Giant
        me hand: Aura Graft
        cast Aura Graft -> Hill Giant
        = me board Hill Giant; Pacifism
        = me cant attack Hill Giant
        = opp board Craw Wurm
    """,
    "Withering Wisps": """
        me: Withering Wisps; Craw Wurm; 2 Snow-Covered Swamp
        opp: Hill Giant
        activate Withering Wisps
        = me life 19
        = opp life 19
        = Hill Giant damage 1
        activate Withering Wisps
        = me cant activate Withering Wisps
        to opp main
        = me can activate Withering Wisps
    """,
    "Waiting in the Weeds": """
        me hand: Waiting in the Weeds
        me lands: 5 Forest
        opp lands: 2 Forest; Swamp
        cast Waiting in the Weeds
        = opp count Cat 2
        = me count Cat 2
    """,
    "Haunted Plate Mail": """
        me: Haunted Plate Mail
        activate Haunted Plate Mail
        = Haunted Plate Mail 4/4
        = Haunted Plate Mail is artifact
        = Haunted Plate Mail is Spirit
        = Haunted Plate Mail isnt Equipment
        to opp main
        = Haunted Plate Mail is Equipment
        = Haunted Plate Mail isnt creature
    """,
    "Undergrowth": """
        me: Hill Giant; Craw Wurm
        opp hand: Undergrowth
        attack Hill Giant; Craw Wurm ...
        opp cast Undergrowth -> kicked
        to main2
        = opp life 17
    """,
    "Undergrowth alone": """
        me: Hill Giant; Craw Wurm
        opp hand: Undergrowth
        attack Hill Giant; Craw Wurm ...
        opp cast Undergrowth
        to main2
        = opp life 20
    """,
    "Turf War": """
        me hand: Turf War
        me: Hill Giant; Maze of Ith
        opp: Karn's Bastion (tapped)
        cast Turf War -> Maze of Ith; Karn's Bastion
        attack Hill Giant
        = me board has Karn's Bastion
        = Karn's Bastion untapped
        = Maze of Ith contested 1
    """,
    "Thrull Wizard": """
        me: Thrull Wizard
        opp hand: Dark Ritual; Divination; Vampire Nighthawk
        opp lands: 1 Swamp
        opp cast Dark Ritual ...
        activate Thrull Wizard
        = opp graveyard Dark Ritual
    """,
    "Touch of Moonglove": """
        me: Memnite
        opp: Craw Wurm
        me hand: Touch of Moonglove
        cast Touch of Moonglove -> Memnite
        = Memnite 2/1
        attack Memnite | Craw Wurm blocks Memnite
        = opp life 18
        = me life 20
        = opp graveyard Craw Wurm
    """,
    "Spatial Binding": """
        me: Spatial Binding
        opp: Hill Giant
        opp hand: Slip Out the Back
        activate Spatial Binding -> Hill Giant
        = me life 19
        opp cast Slip Out the Back -> Hill Giant
        = opp board Hill Giant
        = Hill Giant 4/4
    """,
    "Price of Betrayal": """
        me hand: 2 Price of Betrayal
        opp: Hill Giant (+1/+1 7)
        cast Price of Betrayal -> Hill Giant; Hill Giant; Hill Giant; Hill Giant; Hill Giant; Hill Giant
        = Hill Giant +1/+1 2
    """,
    "Arm the Cathars": """
        me: Hill Giant; Memnite; Craw Wurm
        me hand: Arm the Cathars
        cast Arm the Cathars -> Hill Giant; Memnite; Craw Wurm
        = Hill Giant 6/6
        = Memnite 3/3
        = Craw Wurm 7/5
        = Memnite has vigilance
    """,
    "Laccolith Rig": """
        me: Craw Wurm; Laccolith Rig (on Craw Wurm)
        opp: Wall of Stone; Serra Angel
        attack Craw Wurm | Wall of Stone blocks Craw Wurm -> Serra Angel; yes
        = opp board Wall of Stone
        = Wall of Stone damage 0
    """,
    "Preacher": """
        me: Preacher
        opp: Hill Giant; Craw Wurm
        activate Preacher -> Hill Giant
        = me board Preacher; Hill Giant
        to opp main
        = me board Preacher; Hill Giant
        to my main
        = opp board Craw Wurm; Hill Giant
    """,
    "Spark Rupture": """
        opp: Jace Beleren (loyalty 3)
        me hand: Spark Rupture
        cast Spark Rupture
        = me hand Wastes
        = Jace Beleren 3/3
        = Jace Beleren is creature
        = Jace Beleren isnt planeswalker
        to opp main
        = opp cant activate Jace Beleren
    """,
    "Mindbender Spores": """
        opp: Air Elemental
        me: Mindbender Spores
        start: opp main
        opp attack Air Elemental | Mindbender Spores blocks Air Elemental
        = Air Elemental fungus 4
        to my main
        to opp main
        = Air Elemental fungus 3
        = Air Elemental tapped
    """,
    "Warrior's Blades": """
        me hand: Warrior's Blades
        me: Hill Giant (+1/+1 2); Memnite
        cast Warrior's Blades -> opp
        = opp life 17
        = me life 23
        activate Warrior's Blades -> Hill Giant
        = me untapped 15
        activate Warrior's Blades -> Memnite
        = me untapped 12
        = Memnite 3/2
    """,
    "Dismantle": """
        me hand: Dismantle
        me: Sol Ring; Hill Giant
        opp: Memnite (+1/+1 2)
        cast Dismantle -> Memnite; Mode 2
        = Sol Ring charge 2
        = Sol Ring +1/+1 0
    """,
    "Bewitching Leechcraft": """
        opp: Hill Giant (+1/+1 1)
        me hand: Bewitching Leechcraft
        cast Bewitching Leechcraft -> Hill Giant
        = Hill Giant tapped
        to opp main
        = Hill Giant untapped
        = Hill Giant +1/+1 0
        opp attack Hill Giant
        to my main
        to opp main
        = Hill Giant tapped
    """,
    "Skyfire Kirin": """
        me: Skyfire Kirin
        opp: Hill Giant; Craw Wurm
        me hand: Lantern Kami; Kami of Old Stone
        cast Kami of Old Stone -> Hill Giant; yes
        = me board has Hill Giant
        to opp main
        = opp board Hill Giant; Craw Wurm
    """,
    "Done for the Day": """
        me: Done for the Day; Llanowar Elves
        to end
        = me board Done for the Day; Llanowar Elves
    """,
    "Done for the Day with a Robot": """
        me: Done for the Day; Pathway Arrows; Memnite
        to end
        = me board Done for the Day; Memnite; Pathway Arrows
    """,
    "Chaos Moon, even": """
        me: Chaos Moon; Hill Giant; Grizzly Bears
        opp: Memnite
        me lands: 3 Mountain
        opp lands: 3 Mountain
        me hand: 2 Shock
        start: my upkeep
        to my main
        = Hill Giant 2/2
        = Grizzly Bears 2/2
        = me cant cast Shock
        activate Mountain
        = me cant cast Shock
        = opp life 20
        = me hand 2 Shock; Wastes
    """,
    "Chaos Moon, odd": """
        me: Chaos Moon; Hill Giant; Grizzly Bears
        me lands: 2 Mountain
        opp lands: 2 Mountain
        me hand: Stone Rain; Ball Lightning
        start: my upkeep
        to my main
        = Hill Giant 4/4
        cast Ball Lightning
        = me board has Ball Lightning
        to main2
        = Hill Giant 4/4
    """,
    "Eliminate the Impossible": """
        opp: Hill Giant; Repeat Offender
        me: Craw Wurm
        me hand: Eliminate the Impossible
        opp activate Repeat Offender
        = Repeat Offender has menace
        cast Eliminate the Impossible
        = Repeat Offender lacks menace
        = Hill Giant 1/3
        = Craw Wurm 6/4
        = me count Clue 1
    """,
    "Rocket Launcher": """
        me: Rocket Launcher
        activate Rocket Launcher -> opp
        activate Rocket Launcher -> opp
        = opp life 18
        to opp main
        = me graveyard Rocket Launcher
    """,
    "Rocket Launcher, new": """
        me: Rocket Launcher (sick)
        = me cant activate Rocket Launcher
    """,
    "Tundra Fumarole": """
        me lands: 3 Snow-Covered Mountain
        opp: Craw Wurm
        me hand: Tundra Fumarole; Memnite; Sol Ring; Bonesplitter; Ornithopter; Palladium Myr
        cast Tundra Fumarole -> Craw Wurm
        = opp board none
        to combat
        to main2
        = me can cast Palladium Myr
    """,
    "Musician": """
        me: Musician; Musician
        opp: Hill Giant
        activate Musician -> Hill Giant
        activate Musician -> Hill Giant
        = Hill Giant music 2
        to opp main -> yes
        = Hill Giant music 2
        = opp untapped 18
    """,
    "Musician unpaid": """
        me: Musician
        opp: Hill Giant
        activate Musician -> Hill Giant
        to opp main -> no
        = opp graveyard Hill Giant
    """,
    "Glittering Lynx": """
        me: Glittering Lynx
        opp hand: 2 Shock
        opp cast Shock -> Glittering Lynx
        = Glittering Lynx damage 0
        opp activate Glittering Lynx
        opp cast Shock -> Glittering Lynx
        = me graveyard Glittering Lynx
    """,
    "Glittering Lion": """
        me: Glittering Lion
        opp hand: 2 Shock
        opp activate Glittering Lion
        opp cast Shock -> Glittering Lion
        = me graveyard Glittering Lion
        = opp untapped 16
    """,
    "Moonhold": """
        me lands: 2 Wastes; Mountain
        opp hand: Island; Ornithopter; Opt
        me hand: Moonhold
        start: opp main
        cast Moonhold -> opp
        = opp cant play Island
        = opp can cast Ornithopter
        = opp can cast Opt
    """,
    "Moonhold with white": """
        me lands: 2 Wastes; Plains
        opp hand: Island; Ornithopter; Opt
        me hand: Moonhold
        start: opp main
        cast Moonhold -> opp
        = opp can play Island
        = opp cant cast Ornithopter
        = opp can cast Opt
    """,
    "Death Match": """
        me: Death Match
        opp: Craw Wurm; Grizzly Bears
        me hand: Memnite
        opp hand: Ornithopter
        start: opp main
        opp cast Ornithopter -> Grizzly Bears; yes
        = opp board Craw Wurm; Ornithopter
    """,
    "Riding the Dilu Horse": """
        me: Hill Giant
        me hand: Riding the Dilu Horse
        opp: Craw Wurm
        cast Riding the Dilu Horse -> Hill Giant
        = Hill Giant 5/5
        attack Hill Giant | Craw Wurm cant block Hill Giant
        = opp life 15
        to opp main
        = Hill Giant has horsemanship
    """,
    "Gideon's Triumph": """
        opp: Hill Giant; Craw Wurm; Memnite
        me hand: Gideon's Triumph
        start: opp main
        opp attack Hill Giant; Craw Wurm
        cast Gideon's Triumph -> opp; Craw Wurm
        = opp board Hill Giant; Memnite
    """,
    "Gideon's Triumph with him": """
        opp: Hill Giant; Craw Wurm; Memnite
        me: Gideon Jura (loyalty 6)
        me hand: Gideon's Triumph
        start: opp main
        opp attack Hill Giant; Craw Wurm
        cast Gideon's Triumph -> opp
        = opp board Memnite
    """,
    "Imaginary Threats": """
        opp: Hill Giant; Craw Wurm
        me hand: Imaginary Threats
        start: opp main
        cast Imaginary Threats -> opp
        opp attack Hill Giant; Craw Wurm
        = me life 11
        to my main
        to opp main
        = Hill Giant tapped
        to my main
        to opp main
        = Hill Giant untapped
    """,
    "Shuriken": """
        me: Hill Giant; Shuriken (on Hill Giant)
        opp: Craw Wurm; Memnite
        activate Hill Giant -> Craw Wurm
        = Craw Wurm damage 2
        = opp board has Shuriken
    """,
    "Shuriken of a Ninja": """
        me: Ninja of the Deep Hours; Shuriken (on Ninja of the Deep Hours)
        opp: Craw Wurm
        activate Ninja of the Deep Hours -> Craw Wurm
        = Craw Wurm damage 2
        = me board has Shuriken
    """,
    "Quantum Reduction": """
        me: Hill Giant
        opp: Serra Angel
        me hand: Quantum Reduction
        start: opp main
        cast Quantum Reduction -> Serra Angel; Hill Giant
        = Serra Angel -1/4
        = Serra Angel lacks flying
        = Hill Giant tapped
    """,
    "La Forge, Thoughtful as Ever": """
        me: La Forge, Thoughtful as Ever; Hill Giant; Memnite; Craw Wurm (+1/+1 1)
        opp: Air Elemental
        me hand: 2 Battlegrowth; Instill Infection
        cast Battlegrowth -> Hill Giant
        cast Battlegrowth -> Hill Giant
        cast Instill Infection -> Air Elemental
        activate La Forge, Thoughtful as Ever
        = me count Faerie 1
        = Faerie has flying
    """,
    "Concussive Bolt": """
        me: Memnite; Ornithopter; Sol Ring; Hill Giant
        opp: Craw Wurm
        me hand: Concussive Bolt
        cast Concussive Bolt -> opp
        = opp life 16
        attack Hill Giant | Craw Wurm cant block Hill Giant
        = opp life 13
    """,
    "Concussive Bolt with two": """
        me: Memnite; Sol Ring; Hill Giant
        opp: Craw Wurm; Jace Beleren (loyalty 5)
        me hand: Concussive Bolt
        cast Concussive Bolt -> Jace Beleren
        = Jace Beleren loyalty 1
        attack Hill Giant | Craw Wurm blocks Hill Giant
        = me graveyard has Hill Giant
    """,
    "Concussive Bolt at Jace": """
        me: Memnite; Ornithopter; Sol Ring; Hill Giant
        opp: Craw Wurm; Jace Beleren (loyalty 5)
        me hand: Concussive Bolt
        cast Concussive Bolt -> Jace Beleren
        attack Hill Giant | Craw Wurm cant block Hill Giant
        = opp life 17
    """,
    "Magnanimous Magistrate": """
        me: Magnanimous Magistrate (reprieve 5); Hill Giant; Memnite
        opp hand: 2 Murder
        opp cast Murder -> Memnite
        = me graveyard Memnite
        opp cast Murder -> Hill Giant; yes
        = me board Magnanimous Magistrate; Hill Giant
        = Magnanimous Magistrate reprieve 1
    """,
    "Dominaria's Judgment": """
        me: Hill Giant
        me lands: 3 Plains; Swamp
        me hand: Dominaria's Judgment
        opp hand: Murder; Shock; Unsummon
        cast Dominaria's Judgment
        = opp cast Shock targets me; opp; Hill Giant
        opp cast Unsummon -> Hill Giant
        = me hand Hill Giant
    """,
    "Dominaria's Judgment and black": """
        me: Hill Giant
        me lands: 3 Plains; Swamp
        me hand: Dominaria's Judgment
        opp hand: Dark Banishing; Tragic Slip
        cast Dominaria's Judgment
        = opp cant cast Tragic Slip
    """,
    "Angry Mob": """
        me: Angry Mob
        = Angry Mob 6/6
        to opp main
        = Angry Mob 2/2
    """,
    "Graceful Takedown": """
        me: Hill Giant; Holy Strength (on Hill Giant); Craw Wurm; Memnite
        opp: Leviathan
        me hand: Graceful Takedown
        cast Graceful Takedown -> Hill Giant; Craw Wurm; Leviathan
        = opp graveyard Leviathan
    """,
    "Jean-Luc, Mon Capitaine": """
        me: Jean-Luc, Mon Capitaine; Grizzly Bears
        me hand: Zephyr Sprite
        cast Zephyr Sprite
        = Zephyr Sprite +1/+1 3
    """,
    "Ballroom Brawlers": """
        me: Ballroom Brawlers; Hill Giant
        attack Ballroom Brawlers; Hill Giant -> Hill Giant; Mode 2
        = me life 26
        = Hill Giant has lifelink
        = Hill Giant lacks first strike
    """,
    "Goblin Artisans": """
        me: Goblin Artisans
        me hand: Sol Ring
        cast Sol Ring ...
        activate Goblin Artisans
        = me graveyard Sol Ring
        = me hand none
    """,
    "Sky Swallower": """
        me: Hill Giant; Sol Ring
        me hand: Sky Swallower
        cast Sky Swallower -> opp
        = me board Sky Swallower
        = opp board Hill Giant; Sol Ring
        = me untapped 0
    """,
    "Tsabo's Assassin": """
        me: Tsabo's Assassin; Hill Giant; Serra Angel
        opp: Craw Wurm; Goblin Piker; Lim-Dûl the Necromancer
        me lands: Island
        activate Tsabo's Assassin -> Craw Wurm
        = opp board has Craw Wurm
        to opp main
        to my main
        activate Tsabo's Assassin -> Goblin Piker
        = opp board Craw Wurm; Lim-Dûl the Necromancer
    """,
    "Ogre Marauder": """
        me: Ogre Marauder
        opp: Memnite; Craw Wurm
        attack Ogre Marauder | Craw Wurm blocks Ogre Marauder -> yes; Memnite
        = me graveyard Ogre Marauder
        = opp board Craw Wurm
    """,
    "Ogre Marauder and nothing given": """
        me: Ogre Marauder
        opp: Memnite; Craw Wurm
        attack Ogre Marauder | Craw Wurm cant block Ogre Marauder -> no
        = opp life 17
    """,
    "Everflame Eidolon": """
        me: Hill Giant
        me hand: Everflame Eidolon
        cast Everflame Eidolon #2
        activate Everflame Eidolon
        = Hill Giant 5/4
    """,
    "Everflame Eidolon by itself": """
        me: Everflame Eidolon
        activate Everflame Eidolon
        = Everflame Eidolon 2/1
    """,
    "Whipgrass Entangler": """
        me: Whipgrass Entangler; Whipgrass Entangler
        opp: Hill Giant
        opp lands: 2 Island
        start: opp main
        activate Whipgrass Entangler -> Hill Giant
        opp attack Hill Giant
        = opp untapped 0
        = me life 17
    """,
    "Whipgrass Entangler, too dear": """
        me: Whipgrass Entangler; Whipgrass Entangler
        opp: Hill Giant
        opp lands: 1 Island
        start: opp main
        activate Whipgrass Entangler -> Hill Giant
        = opp cant attack Hill Giant
    """,
    "Voidpouncer kicked": """
        me hand: 2 Voidpouncer
        me lands: 6 Mountain; 4 Wastes
        cast Voidpouncer -> kicked 4
        = Voidpouncer 5/3
        = Voidpouncer has haste
        = Voidpouncer trample 1
    """,
}

KINDS = [
    "Advisor",
    "Arcane",
    "Artificer",
    "Assassin",
    "Aura",
    "Blood",
    "Borg",
    "Cat",
    "Cleric",
    "Clue",
    "Dragon",
    "Eldrazi",
    "Elemental",
    "Elf",
    "Employee",
    "Equipment",
    "Faerie",
    "Forest",
    "Fungus",
    "Gideon",
    "Goblin",
    "Hero",
    "Human",
    "Island",
    "Kirin",
    "Leviathan",
    "Mountain",
    "Ninja",
    "Officer",
    "Ogre",
    "Performer",
    "Phyrexian",
    "Pilot",
    "Plains",
    "Rhino",
    "Robot",
    "Soldier",
    "Spacecraft",
    "Spirit",
    "Swamp",
    "Thrull",
    "Treasure",
    "Vampire",
    "Vehicle",
    "Villain",
    "Wall",
    "Warrior",
    "Wizard",
    "Zombie",
]

PARSER = Parser(KINDS)


@pytest.mark.parametrize("title", GAMES)
def test_games(title: str) -> None:
    play(title, GAMES[title], CARDS, PARSER)
