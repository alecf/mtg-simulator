"""What the very last single cards say, played.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_playtest import script
from mtg_sim import _native

#: Type, mana cost, power and toughness or loyalty, and text.
CARDS = {
    "Akroma, Vision of Ixidor": (
        "Legendary Creature — Angel",
        "{5}{W}{W}",
        "6/6",
        "Flying, first strike, vigilance, trample\n"
        "At the beginning of each combat, until end of turn, each other creature you control "
        "gets +1/+1 if it has flying, +1/+1 if it has first strike, and so on for double strike, "
        "deathtouch, haste, hexproof, indestructible, lifelink, menace, protection, reach, "
        "trample, vigilance, and partner.\n"
        "Partner",
    ),
    "Aku Djinn": (
        "Creature — Djinn",
        "{3}{B}{B}",
        "5/6",
        "Trample\n"
        "At the beginning of your upkeep, put a +1/+1 counter on each creature each opponent "
        "controls.",
    ),
    "Ancient Imperiosaur": (
        "Creature — Dinosaur",
        "{5}{G}{G}",
        "6/6",
        "Convoke (Your creatures can help cast this spell. Each creature you tap while casting "
        "this spell pays for {1} or one mana of that creature's color.)\n"
        "Trample, ward {2}\n"
        "This creature enters with two +1/+1 counters on it for each creature that convoked it.",
    ),
    "Arena": (
        "Land",
        "",
        "",
        "{3}, {T}: Tap target creature you control and target creature of an opponent's choice "
        "they control. Those creatures fight each other. (Each deals damage equal to its power "
        "to the other.)",
    ),
    "Aurora Shifter": (
        "Creature — Shapeshifter",
        "{1}{U}",
        "1/3",
        "Whenever this creature deals combat damage to a player, you get that many {E}.\n"
        "At the beginning of combat on your turn, you may pay {E}{E}. When you do, this creature "
        "becomes a copy of another target creature you control, except it has this ability and "
        '"Whenever this creature deals combat damage to a player, you get that many {E}."',
    ),
    "Benthic Anomaly": (
        "Creature — Eldrazi Serpent",
        "{6}{U}",
        "7/8",
        "Devoid (This card has no color.)\n"
        "When you cast this spell, for each opponent, choose a creature that player controls. "
        "Create a token that's a copy of one of those creatures, except its power is equal to "
        "the total power of those creatures, its toughness is equal to the total toughness of "
        "those creatures, and it's a colorless Eldrazi creature.",
    ),
    "Blaster Hulk": (
        "Artifact Creature — Pirate",
        "{6}{R}{R}",
        "8/8",
        "This spell costs {1} less to cast for each {E} (energy counter) you've paid or lost "
        "this turn.\n"
        "Haste\n"
        "Whenever this creature attacks, you get {E}{E}, then you may pay eight {E}. When you "
        "do, this creature deals 8 damage divided as you choose among up to eight targets.",
    ),
    "Bloatfly Swarm": (
        "Creature — Insect Mutant",
        "{3}{B}",
        "0/0",
        "Flying\n"
        "This creature enters with five +1/+1 counters on it.\n"
        "If damage would be dealt to this creature while it has a +1/+1 counter on it, prevent "
        "that damage, remove that many +1/+1 counters from it, then give each player a rad "
        "counter for each +1/+1 counter removed this way.",
    ),
    "Bone Shaman": (
        "Creature — Giant Shaman",
        "{2}{R}{R}",
        "3/3",
        '{B}: Until end of turn, this creature gains "Creatures dealt damage by this creature '
        "this turn can't be regenerated this turn.\"",
    ),
    "Breath of Fury": (
        "Enchantment — Aura",
        "{2}{R}{R}",
        "",
        "Enchant creature you control\n"
        "When enchanted creature deals combat damage to a player, sacrifice it and attach this "
        "Aura to a creature you control. If you do, untap all creatures you control and after "
        "this phase, there is an additional combat phase.",
    ),
    "Bronzehide Lion": (
        "Creature — Cat",
        "{G}{W}",
        "3/3",
        "{G}{W}: This creature gains indestructible until end of turn.\n"
        "When this creature dies, return it to the battlefield. It's an Aura enchantment with "
        'enchant creature you control and "{G}{W}: Enchanted creature gains indestructible until '
        'end of turn," and it loses all other abilities.',
    ),
    "Cocoon": (
        "Enchantment — Aura",
        "{G}",
        "",
        "Enchant creature you control\n"
        "When this Aura enters, tap enchanted creature and put three pupa counters on this Aura.\n"
        "Enchanted creature doesn't untap during your untap step if this Aura has a pupa counter "
        "on it.\n"
        "At the beginning of your upkeep, remove a pupa counter from this Aura. If you can't, "
        "sacrifice it, put a +1/+1 counter on enchanted creature, and that creature gains flying.",
    ),
    "Discordant Spirit": (
        "Creature — Spirit",
        "{2}{B}{R}",
        "2/2",
        "At the beginning of each end step, if it's an opponent's turn, put a +1/+1 counter on "
        "this creature for each 1 damage dealt to you this turn.\n"
        "At the beginning of your end step, remove all +1/+1 counters from this creature.",
    ),
    "Dread Wight": (
        "Creature — Zombie",
        "{3}{B}{B}",
        "3/4",
        "At end of combat, put a paralyzation counter on each creature blocking or blocked by "
        "this creature and tap those creatures. Each of those creatures doesn't untap during its "
        "controller's untap step for as long as it has a paralyzation counter on it. Each of "
        'those creatures gains "{4}: Remove a paralyzation counter from this creature."',
    ),
    "Elvish Healer": (
        "Creature — Elf Cleric",
        "{2}{W}",
        "1/2",
        "{T}: Prevent the next 1 damage that would be dealt to any target this turn. If it's a "
        "green creature, prevent the next 2 damage instead.",
    ),
    "Erg Raiders": (
        "Creature — Human Warrior",
        "{1}{B}",
        "2/3",
        "At the beginning of your end step, if this creature didn't attack this turn, it deals 2 "
        "damage to you unless it came under your control this turn.",
    ),
    "Erithizon": (
        "Creature — Beast",
        "{2}{G}{G}",
        "4/4",
        "Whenever this creature attacks, put a +1/+1 counter on target creature of defending "
        "player's choice.",
    ),
    "Fasting": (
        "Enchantment",
        "{W}",
        "",
        "At the beginning of your upkeep, put a hunger counter on this enchantment. Then destroy "
        "this enchantment if it has five or more hunger counters on it.\n"
        "If you would begin your draw step, you may skip that step instead. If you do, you gain "
        "2 life.\n"
        "When you draw a card, destroy this enchantment.",
    ),
    "Finishing Move": (
        "Sorcery",
        "{2}{G}",
        "",
        "You get {TK}{TK}, then you may put a sticker on a nonland permanent you own. Target "
        "creature you control deals damage equal to its power to target creature you don't "
        "control.",
    ),
    "Firion, Wild Rose Warrior": (
        "Legendary Creature — Human Rebel Warrior",
        "{2}{R}",
        "3/3",
        "Equipped creatures you control have haste.\n"
        "Whenever a nontoken Equipment you control enters, create a token that's a copy of it, "
        'except it has "This Equipment\'s equip abilities cost {2} less to activate." Sacrifice '
        "that token at the beginning of the next upkeep.",
    ),
    "Flamebreak": (
        "Sorcery",
        "{R}{R}{R}",
        "",
        "Flamebreak deals 3 damage to each creature without flying and each player. Creatures "
        "dealt damage this way can't be regenerated this turn.",
    ),
    "Floral Spuzzem": (
        "Creature — Elemental",
        "{3}{G}",
        "2/2",
        "Whenever this creature attacks and isn't blocked, you may destroy target artifact "
        "defending player controls. If you do, this creature assigns no combat damage this turn.",
    ),
    "Giant Turtle": (
        "Creature — Turtle",
        "{1}{G}{G}",
        "2/4",
        "This creature can't attack if it attacked during your last turn.",
    ),
    "Goblin Rock Sled": (
        "Creature — Goblin",
        "{1}{R}",
        "3/1",
        "Trample\n"
        "This creature doesn't untap during your untap step if it attacked during your last "
        "turn.\n"
        "This creature can't attack unless defending player controls a Mountain.",
    ),
    "Goblin Sappers": (
        "Creature — Goblin",
        "{1}{R}",
        "1/1",
        "{R}{R}, {T}: Target creature you control can't be blocked this turn. Destroy it and "
        "this creature at end of combat.\n"
        "{R}{R}{R}{R}, {T}: Target creature you control can't be blocked this turn. Destroy it "
        "at end of combat.",
    ),
    "Goblin Ski Patrol": (
        "Creature — Goblin",
        "{1}{R}",
        "1/1",
        "{1}{R}: This creature gets +2/+0 and gains flying. Its controller sacrifices it at the "
        "beginning of the next end step. Activate only once and only if you control a snow "
        "Mountain.",
    ),
    "Harold and Bob, First Numens": (
        "Legendary Creature — Treefolk Mutant",
        "{2}{G}",
        "3/3",
        "Reach, vigilance\n"
        "When Harold and Bob dies, if it was a creature, return it to the battlefield. It's an "
        "Aura enchantment with enchant Forest you control and \"Enchanted Forest has '{T}: Add "
        "three mana of any one color. You get two rad counters.'\" Harold and Bob loses all other "
        "abilities.",
    ),
    "Heroic Defiance": (
        "Enchantment — Aura",
        "{1}{W}",
        "",
        "Enchant creature\n"
        "Enchanted creature gets +3/+3 unless it shares a color with the most common color among "
        "all permanents or a color tied for most common.",
    ),
    "Illithid Harvester": (
        "Creature — Horror",
        "{4}{U}",
        "4/4",
        "Ceremorphosis — When this creature enters, turn any number of target tapped nontoken "
        "creatures face down. They're 2/2 Horror creatures.",
    ),
    "Infinite Authority": (
        "Enchantment — Aura",
        "{W}{W}{W}",
        "",
        "Enchant creature\n"
        "Whenever enchanted creature blocks or becomes blocked by a creature with toughness 3 or "
        "less, destroy the other creature at end of combat. At the beginning of the next end "
        "step, if that creature was destroyed this way, put a +1/+1 counter on the first "
        "creature.",
    ),
    "Izzet Generatorium": (
        "Artifact",
        "{U}{R}",
        "",
        "If you would get one or more {E} (energy counters), you get that many plus one {E} "
        "instead.\n"
        "{T}: Draw a card. Activate only if you've paid or lost four or more {E} this turn.",
    ),
    "Lesser Werewolf": (
        "Creature — Werewolf",
        "{3}{B}",
        "2/4",
        "{B}: If this creature's power is 1 or more, it gets -1/-0 until end of turn and put a "
        "-0/-1 counter on target creature blocking or blocked by this creature. Activate only "
        "during the declare blockers step.",
    ),
    "Liege of the Tangle": (
        "Creature — Elemental",
        "{6}{G}{G}",
        "8/8",
        "Trample\n"
        "Whenever this creature deals combat damage to a player, you may choose any number of "
        "target lands you control and put an awakening counter on each of them. Each of those "
        "lands is an 8/8 green Elemental creature for as long as it has an awakening counter on "
        "it. They're still lands.",
    ),
    "Lwaxana Troi, Charming Guest": (
        "Legendary Creature — Betazoid Advisor",
        "{1}{R}",
        "2/2",
        "You may choose not to untap Lwaxana Troi during your untap step.\n"
        "{2}, {T}: Choose another target creature you control. For as long as Lwaxana Troi "
        "remains tapped, if a triggered ability of that creature triggers, that ability triggers "
        "an additional time.",
    ),
    "Mad Dog": (
        "Creature — Dog",
        "{1}{R}",
        "2/2",
        "At the beginning of your end step, if this creature didn't attack or come under your "
        "control this turn, sacrifice it.",
    ),
    "Mana Web": (
        "Artifact",
        "{3}",
        "",
        "Whenever a land an opponent controls is tapped for mana, tap all lands that player "
        "controls that could produce any type of mana that land could produce.",
    ),
    "Nova Pentacle": (
        "Artifact",
        "{4}",
        "",
        "{3}, {T}: The next time a source of your choice would deal damage to you this turn, "
        "that damage is dealt to target creature of an opponent's choice instead.",
    ),
    "Ochre Jelly": (
        "Creature — Ooze",
        "{X}{G}",
        "0/0",
        "Trample\n"
        "This creature enters with X +1/+1 counters on it.\n"
        "Split — When this creature dies, if it had two or more +1/+1 counters on it, create a "
        "token that's a copy of it at the beginning of the next end step. The token enters with "
        "half that many +1/+1 counters on it, rounded down.",
    ),
    "Old-Growth Troll": (
        "Creature — Troll Warrior",
        "{G}{G}{G}",
        "4/4",
        "Trample\n"
        "When Old-Growth Troll dies, if it was a creature, return it to the battlefield. It's an "
        "Aura enchantment with enchant Forest you control and \"Enchanted Forest has '{T}: Add "
        "{G}{G}' and '{1}, {T}, Sacrifice this land: Create a tapped 4/4 green Troll Warrior "
        "creature token with trample.'\"",
    ),
    "Orcish Conscripts": (
        "Creature — Orc",
        "{R}",
        "2/2",
        "This creature can't attack unless at least two other creatures attack.\n"
        "This creature can't block unless at least two other creatures block.",
    ),
    "Out of Time": (
        "Enchantment",
        "{1}{W}{W}",
        "",
        "When this enchantment enters, untap all creatures, then those creatures phase out until "
        "this enchantment leaves the battlefield. Put a time counter on this enchantment for "
        "each creature that phased out this way.\n"
        "Vanishing (At the beginning of your upkeep, remove a time counter from this "
        "enchantment. When the last is removed, sacrifice it.)",
    ),
    "Personal Incarnation": (
        "Creature — Avatar Incarnation",
        "{3}{W}{W}{W}",
        "6/6",
        "{0}: The next 1 damage that would be dealt to this creature this turn is dealt to its "
        "owner instead. Only this creature's owner may activate this ability.\n"
        "When this creature dies, its owner loses half their life, rounded up.",
    ),
    "Pillar Tombs of Aku": (
        "World Enchantment",
        "{2}{B}{B}",
        "",
        "At the beginning of each player's upkeep, that player may sacrifice a creature of their "
        "choice. If that player doesn't, they lose 5 life and you sacrifice this enchantment.",
    ),
    "Rampaging Soulrager": (
        "Creature — Spirit",
        "{2}{R}",
        "1/4",
        "This creature gets +3/+0 as long as there are two or more unlocked doors among Rooms "
        "you control.",
    ),
    "Sakashima of a Thousand Faces": (
        "Legendary Creature — Human Rogue",
        "{3}{U}",
        "3/1",
        "You may have Sakashima enter as a copy of another creature you control, except it has "
        "Sakashima's other abilities.\n"
        'The "legend rule" doesn\'t apply to permanents you control.\n'
        "Partner (You can have two commanders if both have partner.)",
    ),
    "Smoky Lounge": (
        "Enchantment — Room",
        "{2}{R}",
        "",
        "At the beginning of your first main phase, add {R}{R}. Spend this mana only to cast "
        "Room spells and unlock doors.\n"
        "(You may cast either half. That door unlocks on the battlefield. As a sorcery, you may "
        "pay the mana cost of a locked door to unlock it.)",
    ),
    "Sokrates, Athenian Teacher": (
        "Legendary Creature — Human Advisor",
        "{1}{W}{U}",
        "0/4",
        "Defender\n"
        "Sokrates has hexproof as long as it's untapped.\n"
        'Sokratic Dialogue — {T}: Until end of turn, target creature gains "If this creature '
        "would deal combat damage to a player, prevent that damage. This creature's controller "
        'and that player each draw half that many cards, rounded down."',
    ),
    "Sovereign Okinec Ahau": (
        "Legendary Creature — Cat Noble",
        "{2}{G}{W}",
        "3/4",
        "Ward {2}\n"
        "Whenever Sovereign Okinec Ahau attacks, for each creature you control with power "
        "greater than that creature's base power, put a number of +1/+1 counters on that "
        "creature equal to the difference.",
    ),
    "Spike Cannibal": (
        "Creature — Spike",
        "{1}{B}{B}",
        "0/0",
        "This creature enters with a +1/+1 counter on it.\n"
        "When this creature enters, move all +1/+1 counters from all creatures onto it.",
    ),
    "Steamflogger Boss": (
        "Creature — Goblin Rigger",
        "{3}{R}",
        "3/3",
        "Other Riggers you control get +1/+0 and have haste.\n"
        "If a Rigger you control would assemble a Contraption, it assembles two Contraptions "
        "instead.",
    ),
    "Storm Entity": (
        "Creature — Elemental",
        "{1}{R}",
        "1/1",
        "Haste\n"
        "This creature enters with a +1/+1 counter on it for each other spell cast this turn.",
    ),
    "Street Savvy": (
        "Enchantment — Aura",
        "{G}",
        "",
        "Enchant creature\n"
        "Enchanted creature gets +0/+2 and can block creatures with landwalk abilities as though "
        "they didn't have those abilities.",
    ),
    "Temporal Distortion": (
        "Enchantment",
        "{3}{U}{U}",
        "",
        "Whenever a creature or land becomes tapped, put an hourglass counter on it.\n"
        "Each permanent with an hourglass counter on it doesn't untap during its controller's "
        "untap step.\n"
        "At the beginning of each player's upkeep, remove all hourglass counters from permanents "
        "that player controls.",
    ),
    "Toggo, Goblin Weaponsmith": (
        "Legendary Creature — Goblin Artificer",
        "{2}{R}",
        "2/2",
        "Landfall — Whenever a land you control enters, create a colorless Equipment artifact "
        "token named Rock with \"Equipped creature has '{1}, {T}, Sacrifice Rock: This creature "
        "deals 2 damage to any target'\" and equip {1}.\n"
        "Partner (You can have two commanders if both have partner.)",
    ),
    "Tundra Kavu": (
        "Creature — Kavu",
        "{2}{R}",
        "2/2",
        "{T}: Target land becomes a Plains or an Island until end of turn.",
    ),
    "Valiant Changeling": (
        "Creature — Shapeshifter",
        "{5}{W}{W}",
        "3/3",
        "This spell costs {1} less to cast for each creature type among creatures you control. "
        "This effect can't reduce the amount of mana this spell costs by more than {5}.\n"
        "Changeling (This card is every creature type.)\n"
        "Double strike",
    ),
    "Vine Gecko": (
        "Creature — Elemental Lizard",
        "{1}{G}",
        "2/2",
        "The first kicked spell you cast each turn costs {1} less to cast.\n"
        "Whenever you cast a kicked spell, put a +1/+1 counter on this creature.",
    ),
    "Voodoo Doll": (
        "Artifact",
        "{6}",
        "",
        "At the beginning of your upkeep, put a pin counter on this artifact.\n"
        "At the beginning of your end step, if this artifact is untapped, destroy this artifact "
        "and it deals damage to you equal to the number of pin counters on it.\n"
        "{X}{X}, {T}: This artifact deals damage equal to the number of pin counters on it to "
        "any target. X is the number of pin counters on this artifact.",
    ),
    "Wall of Dust": (
        "Creature — Wall",
        "{2}{R}",
        "1/4",
        "Defender (This creature can't attack.)\n"
        "Whenever this creature blocks a creature, that creature can't attack during its "
        "controller's next turn.",
    ),
    "Wayta, Trainer Prodigy": (
        "Legendary Creature — Human Warrior",
        "{R}{G}{W}",
        "1/5",
        "Haste\n"
        "{2}{G}, {T}: Target creature you control fights another target creature. This ability "
        "costs {2} less to activate if it targets two creatures you control.\n"
        "If a creature you control being dealt damage causes a triggered ability of a permanent "
        "you control to trigger, that ability triggers an additional time.",
    ),
    "Wildgrowth Archaic": (
        "Creature — Avatar",
        "{2/G}{2/G}",
        "0/0",
        "Reach, trample\n"
        "Converge — This creature enters with a +1/+1 counter on it for each color of mana spent "
        "to cast it.\n"
        "Whenever you cast a creature spell, that creature enters with X additional +1/+1 "
        "counters on it, where X is the number of colors of mana spent to cast it.",
    ),
    "Woeleecher": (
        "Creature — Elemental",
        "{5}{W}",
        "3/5",
        "{W}, {T}: Remove a -1/-1 counter from target creature. If you do, you gain 2 life.",
    ),
}

GAMES = {
    "A copy that keeps what Sakashima has": """
        me: Craw Wurm
        me hand: Sakashima of a Thousand Faces
        cast Sakashima of a Thousand Faces -> Craw Wurm
        = me count Wurm 2
    """,
    "The legend rule doesn't apply to a copy by Sakashima": """
        me: Isamaru, Hound of Konda
        me hand: Sakashima of a Thousand Faces
        cast Sakashima of a Thousand Faces -> Isamaru, Hound of Konda
        = me count Dog 2
    """,
    "Okinec gives as much as each is above its base power": """
        me: Sovereign Okinec Ahau; Hill Giant (+1/+1 2); Craw Wurm
        attack Sovereign Okinec Ahau
        = Hill Giant 7/7
        = Craw Wurm 6/4
        = Sovereign Okinec Ahau 3/4
    """,
    "Firion copies an Equipment for a turn": """
        me: Firion, Wild Rose Warrior; Hill Giant
        me hand: Loxodon Warhammer
        cast Loxodon Warhammer
        = me count Equipment 2
        activate Loxodon Warhammer -> Hill Giant
        = Hill Giant has haste
        to opp upkeep
        = me count Equipment 1
    """,
    "Benthic Anomaly makes what they have into one": """
        me hand: Benthic Anomaly
        opp: Craw Wurm; Hill Giant
        cast Benthic Anomaly -> Craw Wurm
        = me count Eldrazi 2
        = Craw Wurm isnt green
        = me board Benthic Anomaly; Craw Wurm
    """,
    "Sokrates makes both draw instead": """
        me: Sokrates, Athenian Teacher; Craw Wurm
        activate Sokrates, Athenian Teacher -> Craw Wurm
        attack Craw Wurm
        = opp life 20
        = me library 27
        = opp library 27
    """,
    "Izzet Generatorium after four energy": """
        me: Izzet Generatorium; Blaster Hulk
        = me cant activate Izzet Generatorium
    """,
    "Damage takes counters from Bloatfly Swarm": """
        me hand: Bloatfly Swarm
        opp hand: Shock
        cast Bloatfly Swarm
        = Bloatfly Swarm 5/5
        opp cast Shock -> Bloatfly Swarm
        = Bloatfly Swarm 3/3
        = Bloatfly Swarm damage 0
    """,
    "Breath of Fury goes on to the next creature": """
        me: Hill Giant; Craw Wurm; Breath of Fury (on Hill Giant)
        attack Hill Giant
        = me graveyard Hill Giant
        = me board Breath of Fury; Craw Wurm
        = opp life 17
    """,
    "Out of Time takes everybody away": """
        me: Hill Giant
        opp: Craw Wurm; Memnite (tapped)
        me hand: Out of Time; Disenchant
        cast Out of Time
        = me board Out of Time
        = opp board none
        = Out of Time time 3
        cast Disenchant -> Out of Time
        = me board Hill Giant
        = opp board Craw Wurm; Memnite
        = Memnite untapped
    """,
    "Ochre Jelly splits": """
        me hand: Ochre Jelly; Murder
        cast Ochre Jelly -> 5
        = Ochre Jelly 5/5
        cast Murder -> Ochre Jelly
        = me board none
        to end
        = Ochre Jelly 2/2
        = me count Ooze 1
    """,
    "Rocks for lands": """
        me: Toggo, Goblin Weaponsmith; Hill Giant
        me hand: Forest
        play Forest
        = me count Equipment 1
        activate Rock -> Hill Giant
        activate Hill Giant -> opp
        = opp life 18
        = me count Equipment 0
        = Hill Giant tapped
    """,
    "Tapped creatures become Horrors": """
        me hand: Illithid Harvester
        opp: Craw Wurm (tapped); Hill Giant
        cast Illithid Harvester -> Craw Wurm
        = opp count Horror 1
        = Craw Wurm 2/2
        = Craw Wurm isnt green
        = Hill Giant isnt Horror
    """,
    "Aurora Shifter keeps what it has": """
        me: Aurora Shifter; Craw Wurm
        attack Aurora Shifter
        = me energy 1
    """,
    "Wayta pays less for two of yours": """
        me: Wayta, Trainer Prodigy; Craw Wurm; Hill Giant
        opp: Memnite
        activate Wayta, Trainer Prodigy -> Craw Wurm; Hill Giant
        = me untapped 19
        = me graveyard Hill Giant
        = Craw Wurm damage 3
    """,
    "Arena with one of theirs, which they choose": """
        me: Arena; Craw Wurm
        opp: Memnite; Hill Giant
        activate Arena -> Craw Wurm; Memnite
        = Craw Wurm tapped
        = Craw Wurm damage 1
        = opp graveyard Memnite
    """,
    "Convoked by three": """
        me: Memnite; Ornithopter; Hill Giant
        me lands: 4 Forest
        me hand: Ancient Imperiosaur
        cast Ancient Imperiosaur
        = Ancient Imperiosaur 12/12
        = Memnite tapped
    """,
    "Convoked by one that is gone": """
        me: Memnite; Ornithopter; Hill Giant
        me lands: 4 Forest
        me hand: Ancient Imperiosaur
        opp hand: Murder
        cast Ancient Imperiosaur ...
        opp cast Murder -> Memnite ...
        resolve
        resolve
        = Ancient Imperiosaur 12/12
    """,
    "Harold and Bob grow on a Forest": """
        me: Harold and Bob, First Numens
        me lands: Forest; 3 Swamp
        me hand: Murder
        cast Murder -> Harold and Bob, First Numens; Forest
        = me board Harold and Bob, First Numens
        = Harold and Bob, First Numens is Aura
        = Harold and Bob, First Numens isnt creature
        = Harold and Bob, First Numens lacks reach
    """,
    "Bronzehide Lion protects another": """
        me: Bronzehide Lion; Hill Giant
        me hand: 2 Murder
        cast Murder -> Bronzehide Lion; Hill Giant
        = me board Bronzehide Lion; Hill Giant
        = Bronzehide Lion is Aura
        activate Bronzehide Lion
        = Hill Giant has indestructible
        cast Murder -> Hill Giant
        = me board Bronzehide Lion; Hill Giant
    """,
    "Old-Growth Troll in a Forest": """
        me: Old-Growth Troll
        me lands: Forest; 3 Swamp
        me hand: Murder
        cast Murder -> Old-Growth Troll; Forest
        = Old-Growth Troll is Aura
        = Old-Growth Troll has trample
        = Old-Growth Troll isnt creature
    """,
    "Two colors for a creature with Wildgrowth Archaic": """
        me: Wildgrowth Archaic (+1/+1 1); Hill Giant
        me lands: 4 Mountain; Forest
        me hand: Craw Wurm; Raging Goblin
        cast Raging Goblin
        = Raging Goblin 2/2
    """,
    "Valiant Changeling can't cost less than two": """
        me lands: 2 Plains
        me: Isamaru, Hound of Konda; Llanowar Elves; Goblin Piker; Hill Giant
        me hand: Valiant Changeling
        cast Valiant Changeling
        = Valiant Changeling 3/3
    """,
    "Mana Web taps what makes the same": """
        me: Mana Web
        opp lands: 2 Mountain; 2 Forest
        opp hand: Shock
        opp cast Shock -> me
        = opp untapped 2
        = me life 18
    """,
    "Lands awake": """
        me: Liege of the Tangle
        attack Liege of the Tangle -> Forest; Island
        = Forest 8/8
        = Island is land
        = Forest is Elemental
    """,
    "Lwaxana Troi makes it trigger twice": """
        me: Lwaxana Troi, Charming Guest; Elvish Visionary; Soul Warden
        me hand: Memnite; Ornithopter
        activate Lwaxana Troi, Charming Guest -> Soul Warden
        cast Memnite
        = me life 22
    """,
    "Flamebreak": """
        me hand: Flamebreak
        opp: Craw Wurm; Air Elemental; Hill Giant
        cast Flamebreak
        = me life 17
        = opp life 17
        = Craw Wurm damage 3
        = Air Elemental damage 0
        = opp graveyard Hill Giant
    """,
    "Only the first kicked spell costs less with Vine Gecko": """
        me: Vine Gecko
        me hand: 2 Kavu Titan
        cast Kavu Titan -> kicked 2
        = me untapped 16
        = Vine Gecko 3/3
        cast Kavu Titan -> kicked 2
        = me untapped 11
        = Vine Gecko 4/4
    """,
    "A Spike eats them all": """
        me: Hill Giant (+1/+1 2)
        opp: Craw Wurm (+1/+1 3)
        me hand: Spike Cannibal
        cast Spike Cannibal
        = Spike Cannibal 6/6
        = Craw Wurm 6/4
        = Hill Giant 3/3
    """,
    "Finishing Move after two tickets": """
        me: Craw Wurm
        opp: Hill Giant
        me hand: Finishing Move
        cast Finishing Move -> Craw Wurm; Hill Giant
        = opp graveyard Hill Giant
    """,
    "The third spell of the turn": """
        me hand: Memnite; Shock; Storm Entity
        cast Memnite
        cast Shock -> opp
        cast Storm Entity
        = Storm Entity 3/3
    """,
    "Doors give power": """
        me: Rampaging Soulrager
        me hand: Smoky Lounge
        cast Smoky Lounge
        = Rampaging Soulrager 1/4
    """,
    "Wall of Dust keeps it from attacking": """
        opp: Wall of Dust
        me: Hill Giant; Craw Wurm
        attack Hill Giant | Wall of Dust blocks Hill Giant
        to opp main
        to my main
        = me cant attack Hill Giant
        = me can attack Craw Wurm
        to opp main
        to my main
        = me can attack Hill Giant
    """,
    "Aku Djinn is good for others": """
        me: Aku Djinn; Hill Giant
        opp: Craw Wurm
        start: opp main
        to my upkeep
        = Craw Wurm 7/5
        = Hill Giant 3/3
    """,
    "Hourglasses": """
        me: Temporal Distortion; Hill Giant
        attack Hill Giant
        = Hill Giant hourglass 1
        to opp main
        = Hill Giant hourglass 1
        to my main
        = Hill Giant hourglass 0
        = Hill Giant tapped
        to opp main
        to my main
        = Hill Giant untapped
    """,
    "Giant Turtle rests every other turn": """
        me: Giant Turtle
        attack Giant Turtle
        to opp main
        to my main
        = me cant attack Giant Turtle
        to opp main
        to my main
        = me can attack Giant Turtle
    """,
    "Goblin Rock Sled stays tapped once": """
        me: Goblin Rock Sled
        attack Goblin Rock Sled
        to opp main
        to my main
        = Goblin Rock Sled tapped
        to opp main
        to my main
        = Goblin Rock Sled untapped
    """,
    "Voodoo Doll costs twice its pins": """
        me: Voodoo Doll
        start: opp main
        to my main
        activate Voodoo Doll -> opp
        = opp life 19
        = me untapped 18
        to end
        = me board Voodoo Doll
        = me life 20
    """,
    "Voodoo Doll at home": """
        me: Voodoo Doll
        start: opp main
        to my main
        to opp main
        = me board none
        = me life 19
    """,
    "Mad Dog stays for its first turn only": """
        me hand: Mad Dog
        cast Mad Dog
        to opp main
        = me board Mad Dog
        to my main
        to opp main
        = me board none
    """,
    "Erg Raiders": """
        me hand: Erg Raiders
        cast Erg Raiders
        to opp main
        = me life 20
        to my main
        to opp main
        = me life 18
    """,
    "Somebody pays for the Pillar Tombs": """
        me: Pillar Tombs of Aku; Memnite
        opp: Hill Giant
        to opp main -> no
        = opp life 15
        = me board Memnite
    """,
    "Everybody pays for the Pillar Tombs": """
        me: Pillar Tombs of Aku; Memnite
        opp: Hill Giant
        to opp main -> yes
        = opp graveyard Hill Giant
        = me board Memnite; Pillar Tombs of Aku
    """,
    "Goblin Sappers get through, and die": """
        me: Goblin Sappers; Craw Wurm
        opp: Hill Giant
        activate Goblin Sappers -> Craw Wurm
        attack Craw Wurm
        = opp life 14
        = me graveyard Craw Wurm; Goblin Sappers
    """,
    "Goblin Sappers for more": """
        me: Goblin Sappers; Craw Wurm
        activate Goblin Sappers #2 -> Craw Wurm
        attack Craw Wurm
        = me graveyard Craw Wurm
    """,
    "Street Savvy": """
        opp: Hill Giant; Street Savvy (on Hill Giant)
        me: Shanodin Dryads
        = Hill Giant 3/5
        attack Shanodin Dryads | Hill Giant blocks Shanodin Dryads
        = me graveyard Shanodin Dryads
    """,
    "Nova Pentacle sends it elsewhere": """
        me: Nova Pentacle; Craw Wurm
        opp: Hill Giant
        opp hand: Lava Axe; Shock
        start: opp main
        activate Nova Pentacle -> Craw Wurm; Hill Giant
        = me life 20
    """,
    "Tundra Kavu": """
        me: Tundra Kavu
        me lands: Swamp
        activate Tundra Kavu -> Swamp; Island
        = Swamp is Island
        = Swamp isnt Swamp
    """,
    "Infinite Authority": """
        me: Craw Wurm; Infinite Authority (on Craw Wurm)
        opp: Wall of Stone; Wall of Wood
        attack Craw Wurm | Wall of Wood blocks Craw Wurm
        = opp graveyard Wall of Wood
        to end
        = Craw Wurm +1/+1 0
    """,
    "Infinite Authority without damage": """
        me: Memnite; Infinite Authority (on Memnite)
        opp: Wall of Wood
        attack Memnite | Wall of Wood blocks Memnite
        = opp graveyard Wall of Wood
        to end
        = Memnite +1/+1 1
    """,
    "Infinite Authority leaves the tough alone": """
        me: Memnite; Infinite Authority (on Memnite)
        opp: Wall of Stone
        attack Memnite | Wall of Stone blocks Memnite
        = opp board Wall of Stone
    """,
    "Fasting": """
        me: Fasting
        start: opp main
        to my main -> yes
        = me life 22
        = me library 30
        = Fasting hunger 1
        to opp main
        to my main -> no
        = me life 22
        = me board none
    """,
    "Personal Incarnation": """
        me: Personal Incarnation
        opp hand: Shock; Murder
        activate Personal Incarnation
        opp cast Shock -> Personal Incarnation
        = Personal Incarnation damage 1
        = me life 19
        opp cast Murder -> Personal Incarnation
        = me life 9
    """,
    "Cocoon": """
        me: Hill Giant
        me hand: Cocoon
        cast Cocoon -> Hill Giant
        = Hill Giant tapped
        = Cocoon pupa 3
        to opp main
        to my main
        = Hill Giant tapped
        = Cocoon pupa 2
        to opp main
        to my main
        to opp main
        to my main
        = Cocoon pupa 0
        to opp main
        to my main
        = me graveyard Cocoon
        = Hill Giant 4/4
        = Hill Giant has flying
        = Hill Giant untapped
    """,
    "Goblin Ski Patrol without snow": """
        me: Goblin Ski Patrol
        = me cant activate Goblin Ski Patrol
    """,
    "Goblin Ski Patrol": """
        me: Goblin Ski Patrol; Snow-Covered Mountain
        activate Goblin Ski Patrol
        = Goblin Ski Patrol 3/1
        = Goblin Ski Patrol has flying
        = me cant activate Goblin Ski Patrol
        to opp main
        = me graveyard Goblin Ski Patrol
    """,
    "Dread Wight": """
        me: Dread Wight
        opp: Wall of Stone; Hill Giant
        attack Dread Wight | Wall of Stone blocks Dread Wight
        = Wall of Stone tapped
        = Wall of Stone paralyzation 1
        = Hill Giant untapped
        to opp main
        = Wall of Stone tapped
        opp activate Wall of Stone
        = Wall of Stone paralyzation 0
        to my main
        to opp main
        = Wall of Stone untapped
    """,
    "Orcish Conscripts and two more": """
        me: Orcish Conscripts; Hill Giant; Craw Wurm
        attack Orcish Conscripts; Hill Giant; Craw Wurm
        = opp life 9
    """,
    "Floral Spuzzem": """
        me: Floral Spuzzem
        opp: Sol Ring
        attack Floral Spuzzem -> Sol Ring; yes
        = opp graveyard Sol Ring
        = opp life 20
    """,
    "Floral Spuzzem prefers damage": """
        me: Floral Spuzzem
        opp: Sol Ring
        attack Floral Spuzzem -> Sol Ring; no
        = opp board Sol Ring
        = opp life 18
    """,
    "Woeleecher": """
        me: Woeleecher; Hill Giant (-1/-1 1)
        activate Woeleecher -> Hill Giant
        = Hill Giant 3/3
        = me life 22
        to opp main
        to my main
        activate Woeleecher -> Hill Giant
        = me life 22
    """,
    "Heroic Defiance": """
        me: Hill Giant; Heroic Defiance (on Hill Giant); Glorious Anthem; Holy Strength (on Hill Giant)
        = Hill Giant 8/9
    """,
    "Heroic Defiance on what is common": """
        me: Hill Giant; Heroic Defiance (on Hill Giant); Goblin Piker
        = Hill Giant 3/3
    """,
    "Steamflogger Boss": """
        me: 2 Steamflogger Boss
        = Steamflogger Boss 4/3
        = Steamflogger Boss has haste
    """,
    "Discordant Spirit": """
        me: Discordant Spirit
        opp: Hill Giant
        start: opp main
        opp attack Hill Giant
        to my main
        = Discordant Spirit 5/5
        to opp main
        = Discordant Spirit 2/2
    """,
    "Erithizon": """
        me: Erithizon
        opp: Hill Giant
        attack Erithizon -> Hill Giant
        = Hill Giant 4/4
        = Erithizon 4/4
    """,
    "Elvish Healer": """
        me: Elvish Healer; Craw Wurm; Hill Giant
        me hand: Lightning Bolt
        activate Elvish Healer -> Craw Wurm
        cast Lightning Bolt -> Craw Wurm
        = Craw Wurm damage 1
    """,
    "Elvish Healer for a red one": """
        me: Elvish Healer; Craw Wurm; Hill Giant
        me hand: Lightning Bolt
        activate Elvish Healer -> Hill Giant
        cast Lightning Bolt -> Hill Giant
        = Hill Giant damage 2
    """,
    "Lesser Werewolf out of combat": """
        me: Lesser Werewolf
        opp: Hill Giant
        = me cant activate Lesser Werewolf
    """,
    "Bone Shaman": """
        me: Bone Shaman
        opp: Drudge Skeletons
        activate Bone Shaman
        = Bone Shaman 3/3
    """,
    "Each kind of ability is worth one to Akroma": """
        me: Akroma, Vision of Ixidor; Serra Angel; Craw Wurm; Goblin Piker
        attack Akroma, Vision of Ixidor
        = Serra Angel 6/6
        = Craw Wurm 6/4
    """,
}

KINDS = [
    "Advisor",
    "Angel",
    "Artificer",
    "Aura",
    "Avatar",
    "Beast",
    "Betazoid",
    "Cat",
    "Cleric",
    "Dinosaur",
    "Djinn",
    "Dog",
    "Eldrazi",
    "Elemental",
    "Elf",
    "Equipment",
    "Forest",
    "Giant",
    "Goblin",
    "Horror",
    "Human",
    "Incarnation",
    "Insect",
    "Island",
    "Kavu",
    "Lizard",
    "Mountain",
    "Mutant",
    "Noble",
    "Ooze",
    "Orc",
    "Pirate",
    "Plains",
    "Rebel",
    "Rigger",
    "Rogue",
    "Room",
    "Serpent",
    "Shaman",
    "Shapeshifter",
    "Spike",
    "Spirit",
    "Swamp",
    "Treefolk",
    "Troll",
    "Turtle",
    "Wall",
    "Warrior",
    "Werewolf",
    "Zombie",
]

PARSER = Parser(KINDS)


def play(
    title: str, game: str, cards: dict[str, tuple[str, str, str, str]], parser: Parser
) -> None:
    """Play this, with those of the cards that are in it and that the engine doesn't know yet."""
    for name, (types, cost, size, text) in cards.items():
        if name in game and name not in mtg_sim.card_names():
            c = {
                "name": name,
                "layout": "normal",
                "type_line": types,
                "mana_cost": cost,
                "oracle_text": text,
            }
            power, _, toughness = size.partition("/")
            if size:
                c |= {"power": power, "toughness": toughness} if toughness else {"loyalty": size}
            _native.add_cards(f"[{parser.card(c)}]")
    (test,) = script.tests_in(f"- {title}\n{game}")
    assert script.run(test) is None


@pytest.mark.parametrize("title", GAMES)
def test_games(title: str) -> None:
    play(title, GAMES[title], CARDS, PARSER)


def test_two_more_have_to_attack() -> None:
    test_games("Orcish Conscripts and two more")
    (test,) = script.tests_in(
        "- alone\nme: Orcish Conscripts; Hill Giant\nattack Orcish Conscripts; Hill Giant"
    )
    assert "attack" in str(script.run(test))


@pytest.mark.parametrize(
    "text",
    [
        "Whenever this creature attacks, put a +1/+1 counter on target creature of a player's choice.",
        "This creature can't attack unless at least two other tapped creatures attack.",
        "As this creature enters, choose up or down.",
    ],
)
def test_what_stays_refused(text: str) -> None:
    with pytest.raises(Refused):
        PARSER.card(
            {
                "name": "Test",
                "layout": "normal",
                "mana_cost": "{1}",
                "type_line": "Enchantment",
                "oracle_text": text,
            }
        )
