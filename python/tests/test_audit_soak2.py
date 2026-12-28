"""The newest cards, each in the situation in which an ability must work that random games never saw
working, and in the nearest one in which it must not. What is expected was written from the cards'
text and the rules."""

import pkgutil
from importlib import import_module

import pytest
from several_players import Several, side
from test_audit_settle import Fair, fair

from mtg_cards import Parser, rules
from mtg_playtest import script
from mtg_playtest.decks import Imported
from mtg_playtest.session import Session
from mtg_sim import Position, Side

PARSER = Parser([])


def play(lines: str) -> None:
    [test] = script.tests_in(f"- game\n{lines}")
    assert script.run(test) is None


PLAYS = """\
// Counters removed from what anybody controls.
- Glissa Sunslayer, counters
  me: Glissa Sunslayer
  opp: Hill Giant (+1/+1 4) (tapped); Glorious Anthem
  attack Glissa Sunslayer -> mode 3; Hill Giant; Hill Giant; Hill Giant; Hill Giant
  = Hill Giant +1/+1 1
  = opp life 17
- Glissa Sunslayer, an enchantment
  me: Glissa Sunslayer
  opp: Hill Giant (tapped); Glorious Anthem
  attack Glissa Sunslayer -> mode 2; Glorious Anthem
  = opp graveyard Glorious Anthem
- Glissa Sunslayer, blocked
  me: Glissa Sunslayer
  opp: Hill Giant; Glorious Anthem
  attack Glissa Sunslayer | Hill Giant blocks Glissa Sunslayer
  = opp graveyard Hill Giant
  = me hand none
- Mabel, Heir to Cragflame
  me: Hill Giant; Emberheart Challenger
  me hand: Mabel, Heir to Cragflame
  cast Mabel, Heir to Cragflame
  = Emberheart Challenger 3/3
  = Mabel, Heir to Cragflame 3/3
  = Cragflame is Legendary
  activate Cragflame -> Hill Giant
  = Hill Giant 4/4
  = Hill Giant has trample
  = Hill Giant has haste
  = Hill Giant has vigilance
- Render Inert
  me hand: Render Inert
  opp: Jace Beleren (loyalty 6)
  cast Render Inert -> Jace Beleren; Jace Beleren; Jace Beleren; Jace Beleren; Jace Beleren; Jace Beleren
  = Jace Beleren loyalty 1
  = me hand Wastes
- Render Inert, none
  me hand: Render Inert
  opp: Hill Giant
  cast Render Inert -> Hill Giant
  = me hand Wastes
- Spinal Parasite
  me lands: Plains; Island; Swamp; Mountain; Forest
  me hand: Spinal Parasite
  opp: Hill Giant (+1/+1 2)
  cast Spinal Parasite
  = Spinal Parasite +1/+1 5
  activate Spinal Parasite -> Hill Giant
  = Hill Giant +1/+1 1
  = Spinal Parasite 2/2
- Spinal Parasite, one color
  me hand: Spinal Parasite
  me lands: 5 Island
  opp: Hill Giant (+1/+1 2)
  cast Spinal Parasite
  = me graveyard Spinal Parasite
- Thornmantle Striker, counters
  me: Llanowar Elves
  me hand: Thornmantle Striker
  opp: Hill Giant (+1/+1 3)
  cast Thornmantle Striker -> mode 1; Hill Giant
  = Hill Giant +1/+1 1
- Thornmantle Striker, smaller
  me: Llanowar Elves; Viscera Seer
  me hand: Thornmantle Striker
  opp: Hill Giant (+1/+1 3)
  cast Thornmantle Striker -> mode 2; Hill Giant
  = Hill Giant 4/4
  activate Viscera Seer -> Llanowar Elves
  = Hill Giant 4/4
- Medicine Runner
  me hand: Medicine Runner
  opp: Hill Giant (+1/+1 3)
  cast Medicine Runner -> Hill Giant; yes
  = Hill Giant +1/+1 2
- Medicine Runner, no
  me hand: Medicine Runner
  opp: Hill Giant (+1/+1 3)
  cast Medicine Runner -> Hill Giant; no
  = Hill Giant +1/+1 3
- Rhys, the Evermore, two of three
  me: Rhys, the Evermore; Hill Giant (+1/+1 3)
  activate Rhys, the Evermore -> Hill Giant; Hill Giant; Hill Giant
  = Hill Giant +1/+1 1
- Rhys, the Evermore, theirs
  me: Rhys, the Evermore
  opp: Hill Giant (+1/+1 3)
  = activate Rhys, the Evermore targets Rhys, the Evermore
- Restore Balance
  me hand: Shardless Agent; Shock; Opt
  me library: Restore Balance
  me lands: 3 Forest; Island
  me: Hill Giant; Mind Stone
  opp lands: 2 Island
  opp hand: Divination
  opp: Runeclaw Bear; Craw Wurm; Coral Merfolk
  cast Shardless Agent -> Restore Balance; Forest; Hill Giant; Craw Wurm; Opt
  = me board Hill Giant; Shardless Agent; Mind Stone
// Whole lines that were lost.
- Adipose Offspring
  me hand: Adipose Offspring
  me: Hill Giant
  cast Adipose Offspring
  = me count Alien 2
- Adipose Offspring, emerged
  me hand: Adipose Offspring
  me: Hill Giant; Holy Strength (on Hill Giant)
  cast Adipose Offspring -> alt 2
  = me graveyard Hill Giant; Holy Strength
  = me untapped 18
  = me count Alien 6
// Mana that is only for some things.
- Base Camp
  me: Base Camp
  me lands: none
  me hand: Mons's Goblin Raiders; Elvish Mystic; Grizzly Bears; Savannah Lions; Kinsbaile Cavalier; Suntail Hawk; Llanowar Elves; Soul Warden
  = me cant cast Savannah Lions
  = me cant cast Suntail Hawk
  = me can cast Soul Warden
  cast Soul Warden
- Castle Garenbrig
  me: Castle Garenbrig
  me lands: 4 Forest
  me hand: Craw Wurm; Verdant Confluence
  = me cant cast Verdant Confluence
  = me can cast Craw Wurm
  cast Craw Wurm
- Smokebraider
  me: Smokebraider
  me lands: none
  me hand: Runeclaw Bear; Air Elemental; Flamekin Harbinger
  = me cant cast Runeclaw Bear
  = me can cast Flamekin Harbinger
  cast Flamekin Harbinger -> red; white; no
- Primal Beyond
  me: Primal Beyond
  me lands: none
  me hand: Llanowar Elves; Flamekin Harbinger
  = me cant cast Llanowar Elves
  = me can cast Flamekin Harbinger
  cast Flamekin Harbinger -> red; no
- Eldrazi Temple
  me: 2 Eldrazi Temple
  me lands: none
  me hand: Craw Wurm; Emrakul's Hatcher; Matter Reshaper; Mind Stone
  = me cant cast Emrakul's Hatcher
  = me can cast Matter Reshaper
  cast Matter Reshaper
- Dalakos
  me: Dalakos, Crafter of Wonders; Hill Giant
  me lands: none
  me hand: Runeclaw Bear; Bonesplitter; Mind Stone; Ornithopter
  = me cant cast Runeclaw Bear
  = me can cast Mind Stone
  cast Mind Stone
- Vedalken Engineer
  me: Vedalken Engineer
  me lands: none
  me hand: Coral Merfolk; Mind Stone; Arcum's Astrolabe
  = me cant cast Coral Merfolk
  = me can cast Mind Stone
  cast Mind Stone
- Grand Architect
  me: Grand Architect; Coral Merfolk
  me lands: none
  me hand: Divination; Palladium Myr; Coral Merfolk; Craw Wurm
  = me cant cast Divination
  = me cant cast Coral Merfolk
  = me can cast Palladium Myr
  cast Palladium Myr
- Slobad, Iron Goblin
  me: Slobad, Iron Goblin; Palladium Myr (sick)
  me lands: none
  me hand: Shock; Mind Stone; Bonesplitter
  = me cant cast Shock
  = me can cast Mind Stone
  cast Mind Stone
- Osgood, Operation Double
  me: Osgood, Operation Double
  me lands: none
  me hand: Opt; Bonesplitter
  = me cant cast Opt
  = me can cast Bonesplitter
  cast Bonesplitter
- Myr Reservoir
  me: Myr Reservoir
  me lands: none
  me hand: Mind Stone; Alloy Myr; Gold Myr
  = me cant cast Mind Stone
  = me can cast Gold Myr
  cast Gold Myr
- Soldevi Machinist
  me: Soldevi Machinist; Millstone
  me lands: none
  me hand: Mind Stone
  = me cant cast Mind Stone
  activate Millstone -> opp
  = opp library 28
- Crucible of the Spirit Dragon
  me: Crucible of the Spirit Dragon (storage 6)
  me lands: none
  me hand: Craw Wurm; Shivan Dragon
  = me cant cast Craw Wurm
  = me can cast Shivan Dragon
- Crucible of the Spirit Dragon, five
  me: Crucible of the Spirit Dragon (storage 5)
  me lands: none
  me hand: Shivan Dragon
  = me cant cast Shivan Dragon
- Vhal, Candlekeep Researcher
  me: Vhal, Candlekeep Researcher
  me lands: Island
  me hand: Mind Stone
  me graveyard: Think Twice
  = me cant cast Mind Stone
  = me can cast Think Twice
- Heartwood Crafter
  me hand: Heartwood Crafter
  me lands: Forest; Mountain; 2 Island
  cast Heartwood Crafter
  cast Soul Tether
  = me count Heartwood 1
- Mm'menon, the Right Hand
  me: Mm'menon, the Right Hand; 2 Ornithopter
  me lands: none
  me hand: Mind Stone
  me library: Mind Stone; Island; Shock
  = me cant cast Shock
  cast Mind Stone
  = me library 32
  = me hand Mind Stone
- Interdimensional Web Watch
  me hand: Interdimensional Web Watch; Runeclaw Bear
  me lands: 4 Wastes
  me library: Runeclaw Bear; Hill Giant
  cast Interdimensional Web Watch
  = me exile Runeclaw Bear; Hill Giant
  cast Runeclaw Bear -> green; white
  = me hand Runeclaw Bear
  = me exile Hill Giant
  to opp main
  to my main
  = me can cast Hill Giant
  to opp main
  = me exile Hill Giant
- Roost of Drakes
  me hand: 2 Roost of Drakes; Burst Lightning
  cast Roost of Drakes
  = me count Drake 0
  cast Roost of Drakes -> kicked 2
  = me count Drake 2
  cast Burst Lightning -> opp
  = me count Drake 2
- Dragon Cultist
  me: Isamaru, Hound of Konda (commander); Dragon Cultist; Craw Wurm
  attack Craw Wurm
  to end
  = me count Dragon 1
- Dragon Cultist, four and three
  me: Isamaru, Hound of Konda (commander); Dragon Cultist; Hill Giant; Durkwood Boars
  attack Durkwood Boars; Hill Giant
  to end
  = me count Dragon 0
- Fettergeist
  me: Fettergeist; Hill Giant; Runeclaw Bear
  me lands: 2 Island
  start: opp main
  to my upkeep -> yes
  = me untapped 0
  = me board has Fettergeist
- Megatherium
  me hand: Megatherium; Shock; Opt
  me lands: 4 Forest
  cast Megatherium
  = me graveyard Megatherium
- Homarid
  me hand: Homarid
  cast Homarid
  = Homarid 1/1
  to opp main
  to my main
  = Homarid 2/2
  to opp main
  to my main
  = Homarid 3/3
  to opp main
  to my main
  = Homarid tide 0
  = Homarid 2/2
- Zirda, the Dawnwaker
  me: Zirda, the Dawnwaker; Icy Manipulator; Rod of Ruin
  opp: Hill Giant
  activate Zirda, the Dawnwaker -> Hill Giant
  = me untapped 19
  activate Rod of Ruin -> opp
  = me untapped 18
- Overencumbered
  me hand: Overencumbered
  opp: Hill Giant
  opp lands: 2 Island
  cast Overencumbered -> opp
  = opp count Artifact 3
  to opp main
  = opp cant attack Hill Giant
- Overencumbered, paid
  me hand: Overencumbered
  opp: Hill Giant
  cast Overencumbered -> opp
  to opp combat -> yes
  opp attack Hill Giant
  = me life 17
- Haunting Imitation
  me hand: Haunting Imitation
  me library: Hill Giant
  opp library: Island
  cast Haunting Imitation
  = Hill Giant 1/1
  = Hill Giant is Spirit
  = me graveyard Haunting Imitation
- Haunting Imitation, none
  me hand: Haunting Imitation
  me library: Shock
  opp library: Island
  cast Haunting Imitation
  = me hand Haunting Imitation
  = me board none
- Invasion of Fiora
  me hand: Invasion of Fiora
  me: Isamaru, Hound of Konda
  opp: Hill Giant
  cast Invasion of Fiora -> mode 1
  = me graveyard Isamaru, Hound of Konda
  = opp board Hill Giant
- Gaea's Liege
  me: Gaea's Liege
  me lands: 3 Forest
  opp lands: 5 Forest; Island
  = Gaea's Liege 3/3
  attack Gaea's Liege
  = opp life 15
  = Gaea's Liege 3/3
- Angry Mob
  me: Angry Mob
  opp lands: 3 Swamp; Island
  = Angry Mob 5/5
  to opp main
  = Angry Mob 2/2
- Magus of the Arena
  me: Magus of the Arena; Hill Giant
  opp: Runeclaw Bear; Craw Wurm
  activate Magus of the Arena -> Hill Giant; Runeclaw Bear
  = opp graveyard Runeclaw Bear
  = Hill Giant tapped
// Triggers that wait for something rare.
- Carry Away
  me hand: Carry Away
  me: Runeclaw Bear
  opp: Hill Giant; Bonesplitter (on Hill Giant)
  cast Carry Away -> Bonesplitter
  = Hill Giant 3/3
  = me board has Bonesplitter
  activate Bonesplitter -> Runeclaw Bear
  = Runeclaw Bear 4/2
- Lim-Dul the Necromancer
  me: Lim-Dûl the Necromancer
  me hand: Doom Blade
  opp: Hill Giant
  cast Doom Blade -> Hill Giant; yes
  = me board Hill Giant; Lim-Dûl the Necromancer
  = Hill Giant is Zombie
  = Hill Giant is Giant
  = me untapped 16
- Lim-Dul the Necromancer, my own
  me: Lim-Dûl the Necromancer; Hill Giant
  me hand: Doom Blade
  cast Doom Blade -> Hill Giant
  = me graveyard has Hill Giant
  = me untapped 18
- Mabel, Bitter Recluse
  me hand: Mabel, Bitter Recluse
  opp: Jace Beleren (loyalty 5); Mind Stone (charge 3)
  cast Mabel, Bitter Recluse -> Jace Beleren; Jace Beleren; Jace Beleren
  = Jace Beleren loyalty 3
- Skulking Killer
  me hand: Skulking Killer
  opp: Runeclaw Bear
  cast Skulking Killer -> Runeclaw Bear
  = opp graveyard Runeclaw Bear
- Skulking Killer, two creatures
  me hand: Skulking Killer
  opp: Runeclaw Bear; Hill Giant
  cast Skulking Killer -> Runeclaw Bear
  = Runeclaw Bear 2/2
- Spellweaver Helix
  me hand: Spellweaver Helix; Tome Scour; Shock
  me graveyard: Tome Scour; Mind Rot
  opp hand: Island; Opt; Forest
  cast Spellweaver Helix -> Tome Scour; Mind Rot; yes
  = me exile Tome Scour; Mind Rot
  cast Shock -> opp
  = opp graveyard none
  cast Tome Scour -> me; yes; Mind Rot; opp; Island; Opt
  = opp hand Forest
  = me library 25
- Spellweaver Helix, one card
  me hand: Spellweaver Helix
  me graveyard: Tome Scour; Shock
  opp graveyard: Mind Rot
  cast Spellweaver Helix
  = me exile none
- Aboleth Spawn
  me: Aboleth Spawn
  opp hand: Wall of Omens
  start: opp main
  opp cast Wall of Omens -> yes
  = me hand Wastes
  = opp hand Wastes
- Aboleth Spawn, my own
  me: Aboleth Spawn
  me hand: Wall of Omens
  cast Wall of Omens
  = me hand Wastes
- Admiral Beckett Brass
  me: Admiral Beckett Brass; 2 Coral Merfolk; 2 Dire Fleet Hoarder
  opp: Mind Stone
  attack Admiral Beckett Brass; Dire Fleet Hoarder; Dire Fleet Hoarder
  to end -> Mind Stone
  = me board has Mind Stone
- Admiral Beckett Brass, two and a Merfolk
  me: Admiral Beckett Brass; 2 Coral Merfolk; 2 Dire Fleet Hoarder
  opp: Mind Stone
  attack Coral Merfolk; Dire Fleet Hoarder; Dire Fleet Hoarder
  to end
  = opp board Mind Stone
- Artificer's Hex
  me hand: Artificer's Hex
  opp: Hill Giant; Bonesplitter (on Hill Giant)
  cast Artificer's Hex -> Bonesplitter
  to opp main
  to my upkeep
  = opp graveyard Hill Giant
- Artificer's Hex, unattached
  me hand: Artificer's Hex
  opp: Hill Giant; Bonesplitter
  cast Artificer's Hex -> Bonesplitter
  to opp main
  to my upkeep
  = opp board Hill Giant; Bonesplitter
- Six who like kicked spells
  me: Bloodstone Goblin; Hallar, the Firefletcher; Lullmage's Familiar; Merfolk Falconer; Risen Riptide; Vine Gecko; Saproling Infestation
  me hand: 2 Burst Lightning
  me library: Island; Forest; Shock
  cast Burst Lightning -> kicked 2; opp; Island
  = me untapped 16
  = Bloodstone Goblin 3/3
  = Bloodstone Goblin has menace
  = Hallar, the Firefletcher +1/+1 1
  = opp life 15
  = me life 22
  = Risen Riptide 5/5
  = Vine Gecko +1/+1 1
  = me count Saproling 1
  cast Burst Lightning -> kicked 2; opp
  = me untapped 11
  = opp life 9
  = me count Saproling 2
- Six who like kicked spells, not kicked
  me: Bloodstone Goblin; Hallar, the Firefletcher; Lullmage's Familiar; Merfolk Falconer; Risen Riptide; Vine Gecko; Saproling Infestation
  me hand: Burst Lightning
  cast Burst Lightning -> opp
  = me untapped 19
  = Bloodstone Goblin 2/2
  = Hallar, the Firefletcher +1/+1 0
  = opp life 18
  = me life 20
  = Risen Riptide 0/5
  = Vine Gecko +1/+1 0
  = me count Saproling 0
- Saproling Infestation, theirs
  me: Saproling Infestation; Vine Gecko; Risen Riptide
  opp hand: Burst Lightning
  start: opp main
  opp cast Burst Lightning -> kicked 2; me
  = me count Saproling 1
  = Vine Gecko +1/+1 0
  = Risen Riptide 0/5
- Guerrilla Tactics
  me hand: Guerrilla Tactics; Shock
  opp hand: Mind Rot
  start: opp main
  opp cast Mind Rot -> me; opp
  = opp life 16
- Guerrilla Tactics, my own doing
  me hand: Guerrilla Tactics; Shock; Mind Rot
  cast Mind Rot -> me
  = opp life 20
- Joyful Stormsculptor
  me: Joyful Stormsculptor
  me hand: Lethal Scheme
  opp: Hill Giant
  cast Lethal Scheme -> Hill Giant
  = opp life 19
- Joyful Stormsculptor, no convoke
  me: Joyful Stormsculptor
  me hand: Doom Blade
  opp: Hill Giant
  cast Doom Blade -> Hill Giant
  = opp life 20
- Kai Winn, Faithless Leader
  me hand: Kai Winn, Faithless Leader
  opp hand: Shock; Opt
  cast Kai Winn, Faithless Leader -> Shock
  to opp main
  opp cast Opt
  = opp life 20
  opp cast Shock -> me
  = opp life 17
  = me life 18
- Kai Winn, Faithless Leader, a mana ability
  me hand: Kai Winn, Faithless Leader
  opp: Mind Stone
  cast Kai Winn, Faithless Leader -> Mind Stone
  to opp main
  opp activate Mind Stone
  = opp life 17
- Kai Winn, Faithless Leader, my own
  me hand: Kai Winn, Faithless Leader; Shock
  cast Kai Winn, Faithless Leader -> Shock
  cast Shock -> opp
  = me life 20
  = opp life 18
- Keldon Battlewagon
  me: Keldon Battlewagon; Hill Giant
  attack Keldon Battlewagon ...
  activate Keldon Battlewagon
  = Keldon Battlewagon 3/3
  = Hill Giant tapped
  to main2
  = opp life 17
  = me graveyard Keldon Battlewagon
- Maze's Mantle
  me: Myr Convert
  me hand: Maze's Mantle
  cast Maze's Mantle -> Myr Convert
  = Myr Convert has hexproof
  = Myr Convert 4/3
  to opp main
  = Myr Convert lacks hexproof
- Maze's Mantle, no toxic
  me: Hill Giant
  me hand: Maze's Mantle
  cast Maze's Mantle -> Hill Giant
  = Hill Giant lacks hexproof
- Personal Incarnation
  me: Personal Incarnation
  opp hand: Shock; Doom Blade
  start: opp main
  activate Personal Incarnation
  opp cast Shock -> Personal Incarnation
  = Personal Incarnation damage 1
  = me life 19
  opp cast Doom Blade -> Personal Incarnation
  = me life 9
- Personal Incarnation, stolen
  me: Personal Incarnation
  opp hand: Act of Treason; Fling
  start: opp main
  opp cast Act of Treason -> Personal Incarnation
  = opp cant activate Personal Incarnation
  = me can activate Personal Incarnation
  opp cast Fling -> me
  = me life 4
  = opp life 20
- Priority Boarding
  me: Priority Boarding; Vegetation Abomination
  me hand: Shock
  me library: Island; Craw Wurm
  activate Vegetation Abomination -> yes; yes
  = me exile Island
  play Island
  = me board has Priority Boarding
- Priority Boarding, too large
  me: Priority Boarding; Vegetation Abomination
  me library: Craw Wurm
  activate Vegetation Abomination -> yes
  = opp saw Craw Wurm
  = me exile none
- Pure Intentions
  me hand: Pure Intentions; Shock; Opt; Island
  opp hand: Mind Rot
  start: opp main
  opp cast Mind Rot -> me ...
  cast Pure Intentions -> Shock; Opt
  = me hand Shock; Opt; Island
- Pure Intentions, discarded
  me hand: Pure Intentions; Shock; Opt
  opp hand: Mind Rot
  start: opp main
  opp cast Mind Rot -> me; Pure Intentions; Shock
  = me graveyard Pure Intentions; Shock
  to end
  = me graveyard Shock
  = me hand Pure Intentions; Opt
- Pure Intentions, my own doing
  me hand: Pure Intentions; Shock; Opt; Mind Rot
  cast Pure Intentions
  cast Mind Rot -> me
  = me hand none
- Saavik, Stoic Student
  me: Llanowar Elves; Ornithopter
  me hand: Saavik, Stoic Student
  opp: Craw Wurm; Hill Giant
  start: opp main
  opp attack Craw Wurm ...
  cast Saavik, Stoic Student -> Craw Wurm
  = opp graveyard Craw Wurm
- Saavik, Stoic Student, none attacks
  me hand: Saavik, Stoic Student
  opp: Craw Wurm
  cast Saavik, Stoic Student
  = opp board Craw Wurm
- Virtual Assistant
  me: Virtual Assistant; Hill Giant
  me hand: Team Tactics
  cast Team Tactics -> kicked 2; Hill Giant; Hill Giant
  = me count Robot 1
- Virtual Assistant, alone
  me: Virtual Assistant; Hill Giant
  me hand: Team Tactics
  cast Team Tactics -> Hill Giant
  = me count Robot 0
- Izzet Generatorium
  me: Izzet Generatorium
  me hand: Harnessed Lightning
  opp: Craw Wurm
  = me cant activate Izzet Generatorium
  cast Harnessed Lightning -> Craw Wurm; 4
  = opp graveyard Craw Wurm
  activate Izzet Generatorium
  = me hand Wastes
- Izzet Generatorium, three
  me: Izzet Generatorium
  me hand: Harnessed Lightning
  opp: Craw Wurm
  cast Harnessed Lightning -> Craw Wurm; 3
  = me cant activate Izzet Generatorium
- La Forge, Thoughtful as Ever
  me: La Forge, Thoughtful as Ever; Hill Giant; Coral Merfolk (+1/+1 1)
  me hand: Travel Preparations; Triskelion
  cast Travel Preparations -> Hill Giant; La Forge, Thoughtful as Ever
  cast Triskelion
  activate La Forge, Thoughtful as Ever
  = me count Faerie 3
- La Forge, Thoughtful as Ever, theirs
  me: La Forge, Thoughtful as Ever; Coral Merfolk (+1/+1 1)
  me hand: Travel Preparations
  opp: Hill Giant; Runeclaw Bear
  cast Travel Preparations -> Hill Giant; Runeclaw Bear
  activate La Forge, Thoughtful as Ever
  = me count Faerie 0
- Vazi, Keen Negotiator
  me: Vazi, Keen Negotiator
  me hand: Strike It Rich
  opp lands: none
  opp hand: Shock; Opt
  cast Strike It Rich
  activate Vazi, Keen Negotiator -> opp
  = opp count Treasure 1
  to opp main
  opp cast Shock -> me; red; Vazi, Keen Negotiator
  = Vazi, Keen Negotiator +1/+1 1
  = me hand Wastes
- Vazi, Keen Negotiator, other mana
  me: Vazi, Keen Negotiator
  opp hand: Shock
  start: opp main
  opp cast Shock -> me
  = Vazi, Keen Negotiator +1/+1 0
  = me hand none
- Woeleecher
  me: Woeleecher
  opp: Hill Giant (-1/-1 2)
  activate Woeleecher -> Hill Giant
  = Hill Giant -1/-1 1
  = me life 22
- Woeleecher, none
  me: Woeleecher
  opp: Hill Giant (+1/+1 1)
  activate Woeleecher -> Hill Giant
  = Hill Giant +1/+1 1
  = me life 20
- Nihiloor
  me: Craw Wurm; Hill Giant
  me hand: Nihiloor
  opp: Hill Giant; Runeclaw Bear
  cast Nihiloor -> Craw Wurm; opp's Hill Giant
  = Craw Wurm tapped
  = opp board Runeclaw Bear
  to opp main
  to my main
  attack Craw Wurm
  = opp life 14
- Volcano Hellion
  me hand: Volcano Hellion
  opp: Craw Wurm
  cast Volcano Hellion -> Craw Wurm; 4
  = me life 16
  = opp graveyard Craw Wurm
  to opp main
  to my upkeep -> yes
  = me untapped 4
  = me board Volcano Hellion
- Volcano Hellion, not paid
  me hand: Volcano Hellion
  opp: Craw Wurm
  cast Volcano Hellion -> Craw Wurm; 0
  = me life 20
  to opp main
  to my upkeep -> no
  = me graveyard Volcano Hellion
- Volcano Hellion, not prevented
  me hand: Volcano Hellion
  opp: Craw Wurm
  opp hand: Healing Salve
  cast Volcano Hellion ...
  opp cast Healing Salve -> mode 2; Craw Wurm ...
  resolve -> Craw Wurm; 4
  = opp graveyard Craw Wurm; Healing Salve
- Volcano Hellion, prevented later
  me lands: 8 Mountain; 4 Plains
  me hand: Volcano Hellion; Lightning Greaves; Holy Day
  opp: Craw Wurm
  cast Volcano Hellion -> Craw Wurm; 1
  cast Lightning Greaves
  activate Lightning Greaves -> Volcano Hellion
  cast Holy Day
  attack Volcano Hellion
  = opp life 20
- Whispersteel Dagger
  me lands: 8 Swamp
  me: Hill Giant; Whispersteel Dagger (on Hill Giant)
  opp graveyard: Serra Angel; Craw Wurm; Shock
  attack Hill Giant
  = opp life 15
  = me cant cast Shock
  cast Serra Angel
  = me board has Serra Angel
  = me cant cast Craw Wurm
// What backs, other halves and flipped cards do.
- Temple of the Dead
  me: Aclazotz, Deepest Betrayal (transformed)
  me hand: Shock
  opp hand: 2 Island
  activate Temple of the Dead
  = me board Aclazotz, Deepest Betrayal
- Temple of the Dead, two cards each
  me: Aclazotz, Deepest Betrayal (transformed)
  me hand: 2 Shock
  opp hand: 2 Island
  = me cant activate Temple of the Dead #2
- Aclazotz, a land
  me: Aclazotz, Deepest Betrayal
  opp hand: Island
  attack Aclazotz, Deepest Betrayal
  = me count Bat 2
  = me hand none
- Aclazotz, no land
  me: Aclazotz, Deepest Betrayal
  opp hand: Shock
  attack Aclazotz, Deepest Betrayal
  = me count Bat 1
- Ajani, Nacatl Avenger
  me: Ajani, Nacatl Pariah (transformed) (loyalty 4); Sol Ring
  opp: Hill Giant; Craw Wurm; Mind Stone; Bonesplitter; Glorious Anthem
  activate Ajani, Nacatl Avenger #3 -> Bonesplitter; Craw Wurm
  = opp board Craw Wurm; Bonesplitter; Glorious Anthem
  = me board Sol Ring
- Temple of Aclazotz
  me: Arguel's Blood Fast (transformed); Craw Wurm
  activate Temple of Aclazotz
  = me life 24
- Arguel's Blood Fast
  me life: 5
  me: Arguel's Blood Fast
  start: opp main
  to my upkeep -> yes
  = me board Temple of Aclazotz
- Arguel's Blood Fast, six
  me life: 6
  me: Arguel's Blood Fast
  start: opp main
  to my upkeep
  = me board Arguel's Blood Fast
- Arlinn, the Moon's Fury
  me: Arlinn, the Pack's Hope (transformed) (loyalty 4)
  activate Arlinn, the Moon's Fury #2
  = Arlinn, the Moon's Fury 5/5
  = Arlinn, the Moon's Fury has haste
  attack Arlinn, the Moon's Fury
  = opp life 15
- Jaraku the Interloper
  me: Callow Jushi (ki 2)
  to end -> yes
  = me board Jaraku the Interloper
  to opp main
- Jaraku counters
  me: Callow Jushi (ki 2)
  opp hand: Divination
  opp lands: 7 Island
  to end -> yes
  to opp main
  opp cast Divination ...
  activate Jaraku the Interloper -> Divination; no
  = opp graveyard Divination
  = opp hand Wastes
- Chandra, Roaring Flame
  me: Chandra, Fire of Kaladesh (transformed) (loyalty 4)
  opp: Runeclaw Bear
  activate Chandra, Roaring Flame #2 -> Runeclaw Bear
  = opp graveyard Runeclaw Bear
- Kaiso, Memory of Loyalty
  me: Faithful Squire (ki 2); Hill Giant
  opp hand: Lightning Bolt
  to end -> yes
  to opp main
  activate Kaiso, Memory of Loyalty -> Hill Giant
  opp cast Lightning Bolt -> Hill Giant
  = Hill Giant damage 0
- Fangblade Eviscerator
  me: Fangblade Brigand (transformed); Hill Giant
  activate Fangblade Eviscerator #2
  = Fangblade Eviscerator 6/5
  = Hill Giant 5/3
- Shadows' Lair
  me: Grasping Shadows (dread 2); Hill Giant
  attack Hill Giant
  = me board Shadows' Lair; Hill Giant
  = me life 23
  activate Shadows' Lair
  = Shadows' Lair dread 2
  = me hand Wastes
  = me life 22
- Grist, Voracious Larva
  me: Grist, Voracious Larva
  me hand: Zombify
  me graveyard: Hill Giant
  cast Zombify -> Hill Giant; yes
  = me board Grist, the Plague Swarm; Hill Giant
  activate Grist, the Plague Swarm #1
  = me count Insect 1
- Grist, Voracious Larva, from the hand
  me: Grist, Voracious Larva
  me hand: Hill Giant
  cast Hill Giant
  = me board Grist, Voracious Larva; Hill Giant
- Grist, the Plague Swarm
  me: Grist, Voracious Larva (transformed) (loyalty 9)
  me library: Shock; Doom Blade
  opp: Mind Stone
  activate Grist, the Plague Swarm #1
  = Insect deathtouch 1
  to opp main
  to my main
  activate Grist, the Plague Swarm #2 -> Mind Stone
  = opp graveyard Mind Stone
- Grist, the Plague Swarm, the last
  me: Grist, Voracious Larva (transformed) (loyalty 6)
  me graveyard: Hill Giant; Craw Wurm; Shock
  activate Grist, the Plague Swarm #2
  = Hill Giant 1/1
  = me count Insect 3
- Havengul Laboratory
  me lands: 16 Plains; 4 Swamp
  me: Havengul Laboratory
  me hand: 3 Thraben Inspector; Doom Blade
  me graveyard: Hill Giant
  cast Thraben Inspector
  cast Thraben Inspector
  cast Thraben Inspector
  activate Clue
  activate Clue
  activate Clue
  to end
  = me board has Havengul Mystery; Hill Giant
  cast Doom Blade -> Hill Giant
  = me board has Havengul Laboratory
- Havengul Laboratory, two Clues
  me lands: 16 Plains
  me: Havengul Laboratory
  me hand: 2 Thraben Inspector
  me graveyard: Hill Giant
  cast Thraben Inspector
  cast Thraben Inspector
  activate Clue
  activate Clue
  to end
  = me board has Havengul Laboratory
  = me graveyard Hill Giant
- Goka the Unjust
  me: Initiate of Blood
  me hand: Shock
  opp: Hill Giant
  cast Shock -> Hill Giant
  activate Initiate of Blood -> Hill Giant
  = opp graveyard Hill Giant
  = me board Goka the Unjust
  = Goka the Unjust 4/4
- Initiate of Blood, it lives
  me: Initiate of Blood
  me hand: Shock
  opp: Craw Wurm
  cast Shock -> Craw Wurm
  activate Initiate of Blood -> Craw Wurm
  = me board Initiate of Blood
- Teferi Akosa of Zhalfir
  me: Invasion of New Phyrexia (transformed) (loyalty 5); 2 Hill Giant; Craw Wurm (tapped)
  opp: Mind Stone; Runeclaw Bear
  activate Teferi Akosa of Zhalfir #3 -> Hill Giant; Hill Giant; Mind Stone
  = opp board Runeclaw Bear
  = opp library 31
  = Hill Giant tapped
- Ormendahl, the Corrupter
  me life: 13
  me: Jerren, Corrupted Bishop; Hill Giant
  to end -> yes
  = me board has Ormendahl, the Corrupter
  activate Ormendahl, the Corrupter
  = me hand Wastes
- Journey to Eternity
  me: Hill Giant; Journey to Eternity (on Hill Giant)
  me hand: Doom Blade
  me graveyard: Craw Wurm
  cast Doom Blade -> Hill Giant
  = me board Hill Giant; Atzal, Cave of Eternity
  activate Atzal, Cave of Eternity -> Craw Wurm
  = me board has Craw Wurm
- Imbraham, Dean of Theory
  me hand: Kianne, Dean of Substance
  me: Lightning Greaves
  me library: Shock; Opt; Island
  me lands: 12 Island
  cast Imbraham, Dean of Theory
  activate Lightning Greaves -> Imbraham, Dean of Theory
  activate Imbraham, Dean of Theory -> 2; Opt
  = me hand Opt
  = me exile Shock
- Autumn-Tail, Kitsune Sage
  me: Kitsune Mystic; Holy Strength (on Kitsune Mystic); Flight (on Kitsune Mystic); Hill Giant
  to end
  activate Autumn-Tail, Kitsune Sage -> Flight; Hill Giant
  = Hill Giant has flying
  = Autumn-Tail, Kitsune Sage lacks flying
- Liliana, Defiant Necromancer
  me: Liliana, Heretical Healer (transformed) (loyalty 5)
  me graveyard: Hill Giant; Runeclaw Bear; Isamaru, Hound of Konda
  activate Liliana, Defiant Necromancer #2 -> 2; Runeclaw Bear
  = me board has Runeclaw Bear
  = Liliana, Defiant Necromancer loyalty 3
- Liliana's emblem
  me: Liliana, Heretical Healer (transformed) (loyalty 8)
  me hand: Doom Blade
  opp: Hill Giant
  activate Liliana, Defiant Necromancer #2
  cast Doom Blade -> Hill Giant
  = opp graveyard Hill Giant
  to end
  = me board Hill Giant
- Nighteyes the Desecrator
  me: Nezumi Graverobber
  opp graveyard: Hill Giant
  me graveyard: Craw Wurm
  activate Nezumi Graverobber -> Hill Giant
  = me board Nighteyes the Desecrator
  activate Nighteyes the Desecrator -> Craw Wurm
  = me board has Craw Wurm
- Nezumi Graverobber, two cards
  me: Nezumi Graverobber
  opp graveyard: Hill Giant; Shock
  activate Nezumi Graverobber -> Hill Giant
  = me board Nezumi Graverobber
- Temple of Power
  me: Ojer Axonil, Deepest Might (transformed)
  me hand: 2 Shock
  cast Shock -> opp
  = me cant activate Temple of Power #2
  cast Shock -> opp
  activate Temple of Power
  = me board Ojer Axonil, Deepest Might
- Temple of Cyclical Time
  me: Ojer Pakpatiq, Deepest Epoch
  me hand: Doom Blade
  cast Doom Blade -> Ojer Pakpatiq, Deepest Epoch
  = me board Temple of Cyclical Time
  = Temple of Cyclical Time time 3
  = Temple of Cyclical Time tapped
- Temple of Cyclical Time, no counters
  me: Ojer Pakpatiq, Deepest Epoch (transformed)
  activate Temple of Cyclical Time
  = me board Ojer Pakpatiq, Deepest Epoch
- Temple of Cyclical Time, one counter
  me: Ojer Pakpatiq, Deepest Epoch (transformed) (time 1)
  = me cant activate Temple of Cyclical Time #2
- Temple of Civilization
  me: Ojer Taq, Deepest Foundation (transformed); 3 Hill Giant
  = me cant activate Temple of Civilization #2
  attack Hill Giant; Hill Giant; Hill Giant
  activate Temple of Civilization
  = me board has Ojer Taq, Deepest Foundation
- Temple of Civilization, two
  me: Ojer Taq, Deepest Foundation (transformed); 3 Hill Giant
  attack Hill Giant; Hill Giant
  = me cant activate Temple of Civilization #2
- Oko, Shadowmoor Scion
  me lands: 5 Forest
  me: Oko, Lorwyn Liege (transformed) (loyalty 7); Hill Giant; Runeclaw Bear
  to main2
  activate Oko, Shadowmoor Scion #3 -> Giant
  = Hill Giant 6/6
  = Hill Giant has hexproof
  = Runeclaw Bear 2/2
- Frenzied Trapbreaker
  me: Outland Liberator (transformed)
  opp: Mind Stone; Glorious Anthem
  attack Frenzied Trapbreaker -> Mind Stone
  = opp board Glorious Anthem
  activate Frenzied Trapbreaker -> Glorious Anthem
  = opp board none
- Tomb of the Dusk Rose
  me lands: 20 Swamp; 8 Plains
  me: Profane Procession; Runeclaw Bear
  opp: Hill Giant; Craw Wurm
  activate Profane Procession -> Hill Giant
  activate Profane Procession -> Runeclaw Bear
  = me board Profane Procession
  activate Profane Procession -> Craw Wurm
  = me board Tomb of the Dusk Rose
  activate Tomb of the Dusk Rose -> Craw Wurm
  = me board has Craw Wurm
- Will, Scholar of Frost
  me hand: Rowan, Scholar of Sparks
  cast Will, Scholar of Frost
  activate Will, Scholar of Frost #2
  = me hand 2 Wastes
- Sorin, Ravenous Neonate
  me: Sorin of House Markov (transformed) (loyalty 6)
  opp: Hill Giant
  activate Sorin, Ravenous Neonate #3 -> Hill Giant
  = me board has Hill Giant
  = Hill Giant is Vampire
  = Hill Giant is Giant
  = Hill Giant lifelink 0
- Sorin, Ravenous Neonate, a white permanent
  me: Sorin of House Markov (transformed) (loyalty 6); Glorious Anthem
  opp: Hill Giant
  activate Sorin, Ravenous Neonate #3 -> Hill Giant
  = Hill Giant lifelink 1
- Sorin of House Markov
  me: Sorin of House Markov
  me hand: Healing Salve
  cast Healing Salve -> mode 1; me; no
  to main2
  = me board Sorin, Ravenous Neonate
- Sorin of House Markov, nothing gained
  me: Sorin of House Markov
  to main2
  = me board Sorin of House Markov
- Valki, God of Lies
  me hand: Valki, God of Lies
  opp hand: Hill Giant; Shock
  cast Valki, God of Lies
  = opp hand Shock
  = opp exile Hill Giant
  activate Valki, God of Lies -> 4
  = me board Hill Giant
- Tibalt, Cosmic Impostor
  me hand: Valki, God of Lies
  opp: Runeclaw Bear
  opp library: Hill Giant
  me library: Shock
  cast Tibalt, Cosmic Impostor
  activate Tibalt, Cosmic Impostor #2 -> Runeclaw Bear
  = opp exile Runeclaw Bear
  cast Runeclaw Bear
  = me board Tibalt, Cosmic Impostor; Runeclaw Bear
- Hakka, Whispering Raven
  me hand: Alrund, God of the Cosmos; Lightning Greaves
  cast Hakka, Whispering Raven
  cast Lightning Greaves
  activate Lightning Greaves -> Hakka, Whispering Raven
  attack Hakka, Whispering Raven
  = me hand Alrund, God of the Cosmos
- Lunarch Inquisitors
  me: Avacynian Missionaries; Bonesplitter (on Avacynian Missionaries)
  opp: Hill Giant
  to end -> Hill Giant; yes
  = me board Lunarch Inquisitors; Bonesplitter
  = opp exile Hill Giant
- Avacynian Missionaries, not equipped
  me: Avacynian Missionaries; Bonesplitter
  to end
  = me board Avacynian Missionaries; Bonesplitter
- Cadaver Lab
  me hand: Defiled Crypt
  me graveyard: Hill Giant
  cast Cadaver Lab -> Hill Giant
  = me hand Hill Giant
  activate Cadaver Lab
  = me count Horror 0
- Dollmaker's Shop
  me hand: Dollmaker's Shop
  me: Hill Giant; Runeclaw Bear
  cast Dollmaker's Shop
  attack Hill Giant; Runeclaw Bear
  = me count Toy 1
  activate Dollmaker's Shop
  = Hill Giant 3/3
  = Runeclaw Bear 3/3
- Withengar Unbound
  me: Hill Giant; Elbrus, the Binding Blade (on Hill Giant)
  attack Hill Giant
  = me board Hill Giant; Withengar Unbound
  = Hill Giant 3/3
  = Withengar Unbound 13/13
- Awakening Hall
  me hand: Funeral Room
  me lands: 20 Swamp
  me graveyard: Hill Giant; Shock; Craw Wurm
  cast Awakening Hall
  = me board has Hill Giant; Craw Wurm
  = me graveyard Shock
- Elegant Rotunda
  me hand: Grand Entryway
  me: Hill Giant
  cast Grand Entryway
  = me count Glimmer 1
  activate Grand Entryway -> Hill Giant
  = Hill Giant +1/+1 1
  = me count Glimmer 1
- Rickety Gazebo
  me hand: Greenhouse
  me library: Hill Giant; Shock; Island; Craw Wurm; Opt
  cast Rickety Gazebo -> Hill Giant; Island
  = me hand Hill Giant; Island
  = me graveyard Shock; Craw Wurm
- Sword of the Realms
  me hand: Halvar, God of Battle; Doom Blade
  me: Hill Giant
  cast Sword of the Realms
  activate Sword of the Realms -> Hill Giant
  = Hill Giant 5/3
  cast Doom Blade -> Hill Giant
  = me hand Hill Giant
- Howlpack Avenger
  me: Ill-Tempered Loner (transformed); Craw Wurm
  opp hand: Shock
  start: opp main
  opp cast Shock -> Craw Wurm; opp
  = opp life 18
- Lord of the Ulvenwald
  me: Kessig Naturalist (transformed); Outland Liberator (transformed)
  = Frenzied Trapbreaker 4/4
  = Lord of the Ulvenwald 3/3
  attack Lord of the Ulvenwald
- Drowned Diner
  me hand: Meat Locker
  me library: Hill Giant; Shock; Island; Opt
  cast Drowned Diner -> Shock
  = me hand Hill Giant; Island
- Weight Room
  me hand: Moldering Gym
  me library: Hill Giant; Shock
  me lands: 10 Forest
  cast Weight Room -> Hill Giant
  = Hill Giant 5/5
  = me graveyard Shock
- Neglected Heirloom
  me: Avacynian Missionaries; Neglected Heirloom (on Avacynian Missionaries)
  to end
  = me board Lunarch Inquisitors; Ashmouth Blade
  = Lunarch Inquisitors 7/7
- Polluted Cistern
  me hand: Polluted Cistern; Tome Scour
  me library: Hill Giant; Ornithopter; Shock; Island; Forest
  cast Polluted Cistern
  cast Tome Scour -> me
  = opp life 16
- Dim Oubliette
  me hand: Polluted Cistern
  me library: Hill Giant; Shock; Opt
  cast Dim Oubliette -> Hill Giant
  = me board has Hill Giant
  = me graveyard Shock; Opt
- Sasaya, Orochi Ascendant
  me: Sasaya, Orochi Ascendant
  me lands: 3 Forest
  me hand: 7 Island; Craw Wurm
  activate Sasaya, Orochi Ascendant
  = me board Sasaya's Essence
  cast Craw Wurm
  = me board has Craw Wurm
- Sasaya, Orochi Ascendant, six
  me: Sasaya, Orochi Ascendant
  me hand: 6 Island; Craw Wurm
  activate Sasaya, Orochi Ascendant
  = me board Sasaya, Orochi Ascendant
- Spellrune Howler
  me: Spellrune Painter (transformed)
  me hand: Shock
  cast Shock -> opp
  = Spellrune Howler 5/6
- Student of Elements
  me: Student of Elements; Hill Giant
  me hand: Flight
  cast Flight -> Student of Elements
  = me board has Tobita, Master of Winds
  = Hill Giant has flying
- Fire Lord Sozin
  me: The Rise of Sozin (transformed)
  opp graveyard: Hill Giant; Runeclaw Bear; Craw Wurm; Shock
  attack Fire Lord Sozin -> yes; 6; Hill Giant; Runeclaw Bear
  = me board Fire Lord Sozin; Hill Giant; Runeclaw Bear
- Tunnel of Hate
  me hand: Ticket Booth
  me: Hill Giant
  me lands: 6 Mountain
  cast Tunnel of Hate
  attack Hill Giant -> Hill Giant
  = opp life 14
- Toralf, God of Fury
  me: Toralf, God of Fury
  me hand: Lightning Bolt
  opp: Mons's Goblin Raiders
  cast Lightning Bolt -> Mons's Goblin Raiders; opp
  = opp life 18
- Toralf, God of Fury, nothing left
  me: Toralf, God of Fury
  me hand: Lightning Bolt
  opp: Hill Giant
  cast Lightning Bolt -> Hill Giant
  = opp life 20
- Slimy Aquarium
  me hand: Underwater Tunnel
  me library: Hill Giant; Shock
  cast Slimy Aquarium -> Hill Giant
  = Hill Giant 3/3
- Ritual Chamber
  me hand: Unholy Annex
  me lands: 20 Swamp
  cast Unholy Annex
  activate Unholy Annex
  = me count Demon 1
  to end
  = opp life 18
  = me life 22
- Dire-Strain Anarchist
  me: Volatile Arsonist (transformed)
  opp: Runeclaw Bear; Jace Beleren (loyalty 5)
  attack Dire-Strain Anarchist -> Runeclaw Bear; opp; Jace Beleren
  = opp life 13
  = opp graveyard Runeclaw Bear
  = Jace Beleren loyalty 3
- Forgotten Cellar
  me hand: Walk-In Closet
  me graveyard: Shock; Island
  cast Forgotten Cellar
  cast Shock -> opp
  = me exile Shock
  = opp life 18
- Zenos yae Galvus
  me hand: Zenos yae Galvus; Doom Blade
  me: Runeclaw Bear
  opp: Craw Wurm; Hill Giant; Coral Merfolk
  cast Zenos yae Galvus -> Hill Giant
  = opp graveyard Coral Merfolk
  = me graveyard Runeclaw Bear
  = Hill Giant 3/3
  = Craw Wurm 4/2
  cast Doom Blade -> Hill Giant
  = me board Shinryu, Transcendent Rival
- Marchesa, Resolute Monarch
  me: Invasion of Fiora (transformed)
  opp: Hill Giant (+1/+1 3) (tapped)
  attack Marchesa, Resolute Monarch -> Hill Giant
  = Hill Giant +1/+1 0
  to opp main
  to my upkeep
  = me hand Wastes
  = me life 19
- Marchesa, Resolute Monarch, hit
  me: Invasion of Fiora (transformed)
  opp: Hill Giant
  start: opp main
  opp attack Hill Giant
  to my upkeep
  = me life 17
- Purging Stormbrood
  me hand: Purging Stormbrood
  opp: Hill Giant (+1/+1 3)
  cast Purging Stormbrood -> Hill Giant
  = Hill Giant +1/+1 0
- Ultimecia, Omnipotent
  me lands: 4 Island; 4 Swamp
  me: Ultimecia, Time Sorceress
  me graveyard: 8 Shock
  to end -> yes
  = me board Ultimecia, Omnipotent
  = me exile 8 Shock
  to upkeep
  = me untapped 8
- Cosmium Catalyst
  me: Ore-Rich Stalactite
  me graveyard: 4 Lightning Bolt
  activate Ore-Rich Stalactite
  = me board Cosmium Catalyst
  activate Cosmium Catalyst -> Lightning Bolt; opp
  = opp life 17
- Metzali, Tower of Triumph
  me: Path of Mettle (transformed); Hill Giant
  opp: Runeclaw Bear
  attack Hill Giant
  activate Metzali, Tower of Triumph #2
  = me graveyard Hill Giant
- Path of Mettle
  me: Path of Mettle; Serra Angel; 2 Vampire Nighthawk
  attack Serra Angel; Vampire Nighthawk
  = me board has Path of Mettle
- Path of Mettle, two
  me: Path of Mettle; Serra Angel; Savannah Lions; White Knight
  attack Serra Angel; White Knight
  = me board has Metzali, Tower of Triumph
- Lukka's emblem
  me lands: 5 Mountain
  me: Mila, Crafty Companion (transformed) (loyalty 8)
  me hand: Raging Goblin
  opp: Mind Stone
  activate Lukka, Wayward Bonder #2
  cast Raging Goblin -> opp
  = opp life 19
- Nicol Bolas, the Arisen
  me: Nicol Bolas, the Ravager (transformed) (loyalty 13)
  activate Nicol Bolas, the Arisen #3 -> opp
  = opp library 1
- Will, Scholar of Frost, the last
  me: Rowan, Scholar of Sparks (transformed) (loyalty 8); Ornithopter
  opp: Hill Giant; Craw Wurm; Mind Stone
  activate Will, Scholar of Frost #3 -> Hill Giant; Craw Wurm; Ornithopter
  = opp board Mind Stone; 2 Elemental
  = me count Elemental 1
- Tibalt, Cosmic Impostor, the last
  me lands: none
  me: Valki, God of Lies (transformed) (loyalty 9)
  me hand: Lightning Bolt
  me graveyard: Hill Giant; Shock
  opp graveyard: Craw Wurm
  activate Tibalt, Cosmic Impostor #2
  = me graveyard none
  = opp graveyard none
  = opp exile Craw Wurm
  cast Lightning Bolt -> opp
  = opp life 17
- Misty Salon
  me hand: Smoky Lounge
  me lands: 10 Island; 10 Mountain
  cast Misty Salon
  = Spirit 1/1
  = Spirit has flying
- Misty Salon, both doors
  me hand: Smoky Lounge
  me lands: 10 Island; 10 Mountain
  cast Smoky Lounge
  activate Smoky Lounge
  = Spirit 2/2
// Cards without any play.
- Whirlpool Rider
  me hand: Whirlpool Rider; 3 Shock
  me library: 30 Island
  cast Whirlpool Rider
  = me library 60
- Whirlpool Rider, an empty hand
  me hand: Whirlpool Rider
  cast Whirlpool Rider
  = me hand none
- Power Depot
  me hand: Power Depot; Stone Rain
  me: Ornithopter; Hill Giant
  play Power Depot
  = Power Depot tapped
  = Power Depot +1/+1 1
  cast Stone Rain -> Power Depot
  = Ornithopter +1/+1 1
- Power Depot, mana for artifacts
  me lands: none
  me: Power Depot; Bonesplitter; Hill Giant
  me hand: Court Homunculus; Savannah Lions
  = me cant cast Savannah Lions
  = me can cast Court Homunculus
  = me can activate Bonesplitter
- Stubborn Burrowfiend
  me lands: 10 Swamp
  me: Stubborn Burrowfiend; Craw Wurm; Serra Angel
  me hand: Doom Blade
  me graveyard: Runeclaw Bear
  me library: Hill Giant; Shock; Coral Merfolk; Ornithopter
  activate Stubborn Burrowfiend -> Craw Wurm
  = Stubborn Burrowfiend 4/4
  = me graveyard Runeclaw Bear; Hill Giant; Shock
  activate Stubborn Burrowfiend -> Serra Angel
  = Stubborn Burrowfiend 4/4
  = me graveyard Runeclaw Bear; Hill Giant; Shock
  cast Doom Blade -> Serra Angel
  = Stubborn Burrowfiend 4/4

- Baneclaw Marauder, and whoever blocks it dies
  me hand: Baneblade Scoundrel
  opp: Wall of Wood; Ornithopter
  cast Baneblade Scoundrel
  to my main
  attack Baneclaw Marauder | Wall of Wood blocks Baneclaw Marauder
  = opp graveyard Wall of Wood
  = opp life 19
// Read again after a change of the parser, and played by no test.
- Barishi
  me: Barishi
  me hand: Doom Blade
  me graveyard: Hill Giant; Shock
  cast Doom Blade -> Barishi
  = me graveyard Shock; Doom Blade
  = me exile Barishi
- Rooting Kavu
  me: Rooting Kavu
  me hand: Doom Blade
  me graveyard: Hill Giant; Shock
  cast Doom Blade -> Rooting Kavu; yes
  = me graveyard Shock; Doom Blade
  = me exile Rooting Kavu
- Rooting Kavu, no
  me: Rooting Kavu
  me hand: Doom Blade
  me graveyard: Hill Giant; Shock
  cast Doom Blade -> Rooting Kavu; no
  = me graveyard Hill Giant; Rooting Kavu; Shock; Doom Blade
- Dense Foliage
  me: Dense Foliage; Hill Giant; Prodigal Sorcerer
  opp: Craw Wurm
  me hand: Shock
  = me cast Shock targets me; opp
  = me activate Prodigal Sorcerer targets me; opp; Hill Giant; Prodigal Sorcerer; Craw Wurm
- Display of Dominance
  me: Hill Giant; Mind Stone
  opp: Phyrexian Arena; Glorious Anthem; Coral Merfolk; Jace Beleren
  me hand: Display of Dominance
  cast Display of Dominance -> mode 1; Phyrexian Arena
  = opp board Glorious Anthem; Coral Merfolk; Jace Beleren
- Display of Dominance, no targets
  me: Hill Giant
  opp: Craw Wurm; Prodigal Sorcerer
  me hand: Display of Dominance
  opp hand: Doom Blade; Shock
  start: opp main
  = opp cast Doom Blade targets Hill Giant; Craw Wurm; Prodigal Sorcerer
  cast Display of Dominance
  = opp cast Doom Blade targets Craw Wurm; Prodigal Sorcerer
  = opp cast Shock targets me; opp; Hill Giant; Craw Wurm; Prodigal Sorcerer
  = opp activate Prodigal Sorcerer targets me; opp; Hill Giant; Craw Wurm; Prodigal Sorcerer
- Spellbane Centaur
  me: Spellbane Centaur; Hill Giant
  opp: Craw Wurm; Prodigal Sorcerer
  opp hand: Unsummon; Shock
  start: opp main
  = opp cast Unsummon targets Craw Wurm; Prodigal Sorcerer
  = opp activate Prodigal Sorcerer targets me; opp; Craw Wurm; Prodigal Sorcerer
  = opp cast Shock targets me; opp; Spellbane Centaur; Hill Giant; Craw Wurm; Prodigal Sorcerer
- Tomik, Distinguished Advokist
  me: Tomik, Distinguished Advokist; Darksteel Citadel
  opp: Reliquary Tower; Crucible of Worlds
  opp hand: Stone Rain
  opp graveyard: Evolving Wilds
  start: opp main
  = opp cant cast Stone Rain
  = opp cant play Evolving Wilds
- Tomik, Distinguished Advokist, what is mine
  me: Tomik, Distinguished Advokist; Darksteel Citadel; Crucible of Worlds
  opp: Reliquary Tower
  me hand: Stone Rain
  me graveyard: Evolving Wilds
  = me cast Stone Rain targets Darksteel Citadel; Reliquary Tower
  = me can play Evolving Wilds
- Veilstone Amulet
  me: Veilstone Amulet; Hill Giant
  opp: Craw Wurm; Prodigal Sorcerer
  me hand: Ornithopter; Giant Growth; Shock
  opp hand: Shock
  cast Giant Growth -> Hill Giant ...
  = opp cast Shock targets me; opp; Hill Giant; Craw Wurm; Prodigal Sorcerer
  resolve
  cast Ornithopter
  cast Shock -> opp ...
  = opp cast Shock targets me; opp; Craw Wurm; Prodigal Sorcerer
- The Fall of Lord Konda
  me hand: The Fall of Lord Konda
  opp: Runeclaw Bear; Craw Wurm
  cast The Fall of Lord Konda
  = opp board Runeclaw Bear
  = opp exile Craw Wurm
// Backs and halves that random play never saw working, and that no test had.
- Conduit of Storms
  me lands: none
  me: Conduit of Storms
  me hand: Shock
  attack Conduit of Storms
  cast Shock -> opp
  = opp life 16
- Conduit of Storms, without an attack
  me lands: none
  me: Conduit of Storms
  me hand: Shock
  to main2
  = me cant cast Shock
- Bearer of Overwhelming Truths
  me: Daring Sleuth (transformed)
  attack Bearer of Overwhelming Truths
  = me count Clue 1
- Bearer of Overwhelming Truths, blocked
  me: Daring Sleuth (transformed)
  opp: Wall of Stone
  attack Bearer of Overwhelming Truths | Wall of Stone blocks Bearer of Overwhelming Truths
  = me count Clue 0
- Widow's Walk
  me hand: Derelict Attic
  me lands: 8 Swamp
  me: Hill Giant; Craw Wurm
  cast Widow's Walk
  attack Hill Giant
  = opp life 16
  = Hill Giant has deathtouch
- Widow's Walk, two attackers
  me hand: Derelict Attic
  me lands: 8 Swamp
  me: Hill Giant; Craw Wurm
  cast Widow's Walk
  attack Hill Giant; Craw Wurm
  = opp life 11
  = Hill Giant lacks deathtouch
- Defaced Gallery
  me hand: Painter's Studio
  me lands: 8 Mountain
  me: Hill Giant; Craw Wurm; Memnite
  cast Defaced Gallery
  attack Hill Giant; Craw Wurm
  = opp life 9
  = Memnite 1/1
- Tovolar's Packleader
  me: Tovolar's Huntmaster (transformed); Russet Wolves
  opp: Runeclaw Bear
  = me activate Tovolar's Packleader targets Russet Wolves
  activate Tovolar's Packleader
  = opp graveyard Runeclaw Bear
  = me board Tovolar's Packleader; Russet Wolves
  attack Tovolar's Packleader
  = me count Wolf 3
- Wedding Crasher
  me: Wolfkin Outcast (transformed); Russet Wolves; Hill Giant
  me hand: 2 Doom Blade
  cast Doom Blade -> Hill Giant
  = me hand Doom Blade
  cast Doom Blade -> Russet Wolves
  = me hand Wastes
- Ballista Wielder
  me: Ballista Watcher (transformed)
  opp: Hill Giant; Craw Wurm
  activate Ballista Wielder -> Hill Giant
  = Hill Giant damage 1
  attack Ballista Wielder | Hill Giant cant block Ballista Wielder
  = opp life 15
- Ballista Wielder, a player
  me: Ballista Watcher (transformed)
  opp: Hill Giant
  activate Ballista Wielder -> opp
  attack Ballista Wielder | Hill Giant blocks Ballista Wielder
  = opp life 19
- Ghost-Spider
  me: Gwen Stacy (transformed) (+1/+1 2)
  me library: Shock; Memnite
  activate Ghost-Spider
  = Ghost-Spider +1/+1 0
  = me exile Shock
  cast Shock -> opp
  = opp life 18
  = Ghost-Spider +1/+1 1
  = me cant activate Ghost-Spider
- Cooking Campsite
  me: Sidequest: Catch a Fish (transformed); Ornithopter; Hill Giant; Mind Stone
  opp: Craw Wurm
  activate Cooking Campsite -> Mind Stone
  = me graveyard Mind Stone
  = Hill Giant 4/4
  = Ornithopter 1/3
  = Craw Wurm 6/4
- Spires of Orazca
  me: Thaumatic Compass (transformed); Memnite
  opp: Hill Giant; Craw Wurm
  start: opp main
  opp attack Hill Giant ...
  activate Spires of Orazca
  to opp main2
  = me life 20
  = Hill Giant untapped
- The First Doctor, a spell with cascade
  me: The First Doctor; Hill Giant
  me lands: 2 Mountain; 2 Forest
  me hand: Bloodbraid Elf
  me library: Memnite
  cast Bloodbraid Elf -> Hill Giant
  = Hill Giant +1/+1 1
- The First Doctor, a spell without cascade
  me: The First Doctor; Hill Giant
  me lands: 2 Mountain; 2 Forest
  me hand: Hill Giant
  cast Hill Giant
  = Hill Giant +1/+1 0
// The last single cards, together with others than in their own plays.
- Rumbling Aftershocks, kicked twice
  me: Rumbling Aftershocks
  me lands: 8 Plains
  me hand: Apex Hawks
  cast Apex Hawks -> Optional cost 2; Optional cost 2; opp; yes
  = Apex Hawks +1/+1 2
  = opp life 18
- Seraph, stolen for good
  me: Seraph
  me hand: Murder; Murder
  opp: Giant Spider
  opp hand: Control Magic
  attack Seraph | Giant Spider blocks Seraph
  to my end
  resolve
  = me board Giant Spider; Seraph
  to opp main
  opp cast Control Magic -> Seraph
  = me board none
  = opp graveyard Giant Spider
- Krovikan Vampire, two at once
  me: Krovikan Vampire
  opp: Grizzly Bears; Runeclaw Bear
  attack Krovikan Vampire | Grizzly Bears blocks Krovikan Vampire; Runeclaw Bear blocks Krovikan Vampire
  = me graveyard Krovikan Vampire
  to my end
  resolve
  = me board none
- Rain of Gore, and a spell with lifelink
  me: Rain of Gore; Firesong and Sunspeaker
  me hand: Shock
  cast Shock -> opp
  = opp life 18
  = me life 18
- Rain of Gore, for an opponent too
  me: Rain of Gore
  opp hand: Chaplain's Blessing
  start: opp main
  opp cast Chaplain's Blessing
  = opp life 15
- Firesong and Sunspeaker, a white spell that is red too
  me: Firesong and Sunspeaker
  me hand: Lightning Helix
  cast Lightning Helix -> opp; opp; opp
  = me life 26
  = opp life 11
- Firesong and Sunspeaker, life from a creature
  me: Firesong and Sunspeaker; Soul Warden
  me hand: Memnite
  cast Memnite
  = me life 21
  = opp life 20
- Zilortha, in a fight of equals
  me: Zilortha, Strength Incarnate; Hill Giant
  opp: Craw Wurm
  attack Hill Giant | Craw Wurm blocks Hill Giant
  = me board Zilortha, Strength Incarnate
  = Craw Wurm damage 3
- Zilortha and deathtouch
  me: Zilortha, Strength Incarnate
  opp: Deadly Recluse
  attack Zilortha, Strength Incarnate | Deadly Recluse blocks Zilortha, Strength Incarnate
  = me board none
- Titania's Song, a Mox without mana value
  me: Titania's Song; Mox Pearl; Sol Ring
  = me board Titania's Song; Sol Ring
  = Sol Ring 1/1
  = me graveyard Mox Pearl
- Drought, a hybrid symbol is black
  me: Drought
  me lands: 4 Swamp
  me hand: Rakdos Guildmage
  cast Rakdos Guildmage
  = me graveyard 2 Swamp
- Overwhelming Splendor, not for mine
  me: Serra Angel; Rod of Ruin
  me hand: Overwhelming Splendor
  opp: Llanowar Elves
  cast Overwhelming Splendor -> opp
  = Serra Angel 4/4
  = Serra Angel has flying
  = me can activate Rod of Ruin
  = opp cant activate Llanowar Elves
- Yurlok, what is kept isn't lost
  me: Yurlok of Scorch Thrash; Upwelling
  activate Yurlok of Scorch Thrash
  to my main2
  = me life 20
  = opp life 20
- Thijarian Witness, it attacked alone and was shot
  me: Thijarian Witness; Hill Giant; Memnite
  opp hand: Lightning Bolt
  attack Hill Giant ...
  opp cast Lightning Bolt -> Hill Giant
  = me exile Hill Giant
  = me count Clue 1
// Cast from a graveyard or exile, by cards that were read anew.
- Mission Briefing, in the turn of an opponent
  me hand: Mission Briefing
  me graveyard: Shock
  me library: Memnite; Ornithopter
  start: opp main
  cast Mission Briefing -> Shock
  cast Shock -> opp
  = opp life 18
  = me exile Shock
  = me cant cast Shock
- Mission Briefing, only this turn
  me hand: Mission Briefing
  me graveyard: Shock
  me library: Memnite; Ornithopter
  start: opp main
  cast Mission Briefing -> Shock
  to my main
  = me cant cast Shock
- Havengul Lich, a creature of an opponent
  me: Havengul Lich
  opp graveyard: Prodigal Pyromancer
  activate Havengul Lich -> Prodigal Pyromancer
  cast Prodigal Pyromancer
  = me board Havengul Lich; Prodigal Pyromancer
  activate Havengul Lich -> opp
  = opp life 19
- Havengul Lich, that card only
  me: Havengul Lich
  me graveyard: Hill Giant; Craw Wurm
  activate Havengul Lich -> Hill Giant
  = me can cast Hill Giant
  = me cant cast Craw Wurm
- Zul Ashur, only a Zombie, and only this turn
  me: Zul Ashur, Lich Lord
  me graveyard: Scathe Zombies; Hill Giant
  = me activate Zul Ashur, Lich Lord targets Scathe Zombies
  activate Zul Ashur, Lich Lord
  = me can cast Scathe Zombies
  to opp main
  to my main
  = me cant cast Scathe Zombies
- Mavinda, a spell for my own creature with no more mana than that
  me: Mavinda, Students' Advocate; Memnite
  me lands: Mountain; Forest
  me graveyard: Giant Growth; Shock
  activate Mavinda, Students' Advocate -> Giant Growth
  cast Giant Growth -> Memnite
  = Memnite 4/4
  = me exile Giant Growth
  = me cant activate Mavinda, Students' Advocate
- Mavinda, eight more than there are
  me: Mavinda, Students' Advocate
  me lands: 8 Mountain
  me graveyard: Lava Spike
  activate Mavinda, Students' Advocate
  cast Lava Spike -> opp
  = opp life 20
  = me untapped 8
- Leyline of Combustion, two targets of one spell
  me: Leyline of Combustion; Memnite; Ornithopter
  opp hand: Electrolyze
  opp cast Electrolyze -> Memnite; Ornithopter
  = opp life 18
- Kav Landseeker, made in my turn
  me hand: Kav Landseeker
  cast Kav Landseeker
  to opp main
  = me count Lander 1
  to my main
  = me count Lander 1
  to opp main
  = me count Lander 0
- Mavinda, theirs for nine
  me: Mavinda, Students' Advocate; Memnite
  opp: Hill Giant
  me lands: 12 Forest
  me graveyard: Giant Growth
  activate Mavinda, Students' Advocate
  cast Giant Growth -> Hill Giant
  = Hill Giant 6/6
  = me untapped 3
- Mavinda, not for theirs with too little mana
  me: Mavinda, Students' Advocate; Memnite
  opp: Hill Giant
  me lands: 8 Forest
  me graveyard: Giant Growth
  activate Mavinda, Students' Advocate
  cast Giant Growth -> Hill Giant
  = me untapped 8
  = Hill Giant 3/3
- Mavinda, the same card from the hand
  me: Mavinda, Students' Advocate
  opp: Hill Giant
  me lands: 2 Forest
  me hand: Giant Growth
  me graveyard: Giant Growth
  activate Mavinda, Students' Advocate
  cast Giant Growth -> Hill Giant
  = Hill Giant 6/6
  = me untapped 1
// Abilities whose effect no other play would miss.
- Baneclaw Marauder, blocked
  me hand: Baneblade Scoundrel
  opp: Wall of Stone; Hill Giant
  cast Baneblade Scoundrel
  to my main
  attack Baneclaw Marauder | Wall of Stone blocks Baneclaw Marauder
  = Wall of Stone -1/7
  = Hill Giant 3/3
- Callow Jushi, spells
  me: Callow Jushi
  me hand: Shock; Reach Through Mists; Kami of Fire's Roar
  cast Shock -> opp
  = Callow Jushi ki 0
  cast Reach Through Mists -> yes
  = Callow Jushi ki 1
  cast Kami of Fire's Roar -> no
  = Callow Jushi ki 1
- Vessel of the All-Consuming, ten
  me: Hidetsugu Consumes All (transformed) (+1/+1 7)
  opp life: 30
  attack Vessel of the All-Consuming
  = opp life 20
  = opp lost
- Vessel of the All-Consuming, nine
  me: Hidetsugu Consumes All (transformed) (+1/+1 6)
  opp life: 30
  attack Vessel of the All-Consuming
  = opp life 21
  = Vessel of the All-Consuming +1/+1 7
  to end
  = opp life 21
- Goka the Unjust, four damage
  me: Initiate of Blood
  me hand: 2 Shock
  opp: Hill Giant; Craw Wurm
  cast Shock -> Hill Giant
  activate Initiate of Blood -> Hill Giant
  to my main
  = me cant activate Goka the Unjust
  cast Shock -> Craw Wurm
  activate Goka the Unjust -> Craw Wurm
  = opp graveyard Hill Giant; Craw Wurm
- Defiled Crypt
  me hand: Defiled Crypt; 2 Raise Dead
  me graveyard: Hill Giant; Runeclaw Bear
  cast Defiled Crypt
  = me count Horror 0
  cast Raise Dead -> Hill Giant
  = me count Horror 1
  = Horror 2/2
  cast Raise Dead -> Runeclaw Bear
  = me count Horror 1
- Howlpack Avenger, more power
  me: Ill-Tempered Loner (transformed)
  activate Howlpack Avenger
  = Howlpack Avenger 6/4
- Smoky Lounge, mana for Rooms
  me lands: 3 Mountain
  me hand: Smoky Lounge; Glassworks; Fire Elemental
  cast Smoky Lounge
  to my main
  resolve
  = me cant cast Fire Elemental
  cast Shattered Yard
  = me board Smoky Lounge; Shattered Yard
- Thelon's Chant asks who puts the Swamp there, not who gets it
  me: Thelon's Chant
  me hand: Yavimaya Dryad
  me library: Bayou
  opp: Hill Giant
  cast Yavimaya Dryad -> opp; yes; Bayou; no
  = opp board has Bayou
  = me life 17
  = opp life 20
- Thelon's Chant, a counter on one of their own
  me: Thelon's Chant; Hill Giant
  opp hand: Yavimaya Dryad
  opp library: Bayou
  start: opp main
  opp cast Yavimaya Dryad -> me; yes; Bayou; yes
  = me board has Bayou
  = opp graveyard Yavimaya Dryad
  = Hill Giant -1/-1 0
  = me life 20
  = opp life 20
- Land Equilibrium, a land put under the control of another
  me: Land Equilibrium
  me lands: 2 Island
  opp hand: Yavimaya Dryad
  opp library: Bayou
  start: opp main
  opp cast Yavimaya Dryad -> me; yes; Bayou; Mountain
  = me board has Bayou
  = opp graveyard Mountain
  = opp count land 19
- Land Equilibrium, its own controller gives a land away
  me: Land Equilibrium
  me lands: 3 Forest
  me hand: Yavimaya Dryad
  me library: Bayou
  cast Yavimaya Dryad -> opp; yes; Bayou
  = opp board has Bayou
  = opp count land 21
  = me count land 3
// "Its controller may search": they put it there.
- Ghost Quarter and Thelon's Chant
  me: Thelon's Chant; Ghost Quarter
  opp: Maze of Ith
  opp lands: none
  opp library: Swamp
  activate Ghost Quarter -> Maze of Ith; yes; Swamp
  = opp count Swamp 1
  = opp life 17
  = me life 20
// "Each other player may put".
- Hunted Wumpus and Overburden
  me: Overburden
  me hand: Hunted Wumpus
  opp hand: Hill Giant
  cast Hunted Wumpus -> Overburden; Hill Giant; Mountain; Forest
  = me hand Forest
  = opp hand Mountain
  = opp board Hill Giant
// "That player puts this card onto the battlefield under their control".
- Endless Whispers and Overburden
  me: Overburden; Endless Whispers; Runeclaw Bear
  me hand: Shock
  cast Shock -> Runeclaw Bear; opp
  to end
  = opp board Runeclaw Bear
  = opp count land 19
  = me count land 20
// One player chooses and puts one, and you put the rest.
- Dubious Challenge and Overburden
  me: Overburden
  me hand: Dubious Challenge
  me library: Hill Giant; Runeclaw Bear
  cast Dubious Challenge -> opp; Hill Giant; Runeclaw Bear; Hill Giant
  = opp board Hill Giant
  = me board Overburden; Runeclaw Bear
  = opp count land 19
  = me count land 19
// "Target opponent puts target creature card from your graveyard".
- The Beamtown Bullies and Overburden
  me: Overburden; The Beamtown Bullies
  me graveyard: Hill Giant
  start: opp main
  activate The Beamtown Bullies -> opp; Hill Giant
  = opp board Hill Giant
  = opp count land 19
  = me count land 20
// "Each player returns to the battlefield all cards they own".
- Parallax Wave and Overburden
  me: Overburden; Parallax Wave (fade 2); Runeclaw Bear
  me hand: Disenchant
  opp: Hill Giant
  activate Parallax Wave -> Runeclaw Bear
  activate Parallax Wave -> Hill Giant
  cast Disenchant -> Parallax Wave
  = me board Overburden; Runeclaw Bear
  = opp board Hill Giant
  = me count land 19
  = opp count land 19
// "The first player puts that card onto the battlefield".
- Oath of Druids and Overburden
  me: Overburden; Oath of Druids; Runeclaw Bear
  opp library: Hill Giant
  to opp upkeep -> yes; Forest
  = opp board Hill Giant
  = opp hand Forest
  = me count land 20
// "Named" means the name that is written there, also on a copy that is called something else.
- Akron Legionnaire, copied by Sakashima
  me: Akron Legionnaire; Hill Giant
  me hand: Sakashima the Impostor
  cast Sakashima the Impostor -> Akron Legionnaire
  to my main
  = me can attack Akron Legionnaire
  = me cant attack Sakashima the Impostor
  = me cant attack Hill Giant
- Burning-Rune Demon, copied by Sakashima
  me: Burning-Rune Demon
  me hand: Sakashima the Impostor
  me library: Burning-Rune Demon; Hill Giant; Runeclaw Bear
  cast Sakashima the Impostor -> Burning-Rune Demon; yes; Hill Giant; Runeclaw Bear; Hill Giant
  = me hand Hill Giant
  = me graveyard Runeclaw Bear
// Without being able to search a library, only the graveyard is searched, and nothing is shuffled.
- Agency Outfitter and Leonin Arbiter
  opp: Leonin Arbiter
  me lands: 6 Island
  me hand: Agency Outfitter
  me graveyard: Thinking Cap
  me library: Magnifying Glass
  cast Agency Outfitter -> yes; graveyard
  = me board Agency Outfitter; Thinking Cap
  = me top Magnifying Glass
"""


@pytest.mark.parametrize("test", script.tests_in(PLAYS), ids=lambda test: test.title)
def test_it_does_something_when_it_must(test: script.Test) -> None:
    assert script.run(test) is None


def test_no_line_is_forgotten() -> None:
    """A line of a single card that gives nothing would be lost without a word, as one of Adipose
    Offspring's was. Contraptions are only assembled where there are any."""
    modules = [import_module(f"{rules.__name__}.{m.name}") for m in pkgutil.iter_modules(rules.__path__)]  # fmt: skip
    tables = [t for m in modules if isinstance(t := getattr(m, "LINES", None), dict)]
    lines = [(line, made) for t in tables for line, made in t.items()]
    # Some tables say what a line is about, too.
    empty = [line for line, made in lines if not (made[1] if isinstance(made, tuple) else made)]
    assert len(lines) > 500
    empty = [line for line in empty if "Contraption" not in line]
    assert empty == []


@pytest.mark.parametrize(
    ("name", "words"),
    [
        ("Truth or Consequences", ["Truth", "Consequences"]),
        ("Elrond of the White Council", ["Fellowship", "Aid"]),
        # Not in secret, as before.
        ("Coercive Portal", ["Carnage", "Homage"]),
    ],
)
def test_a_vote_says_what_it_is_for(name: str, words: list[str]) -> None:
    """A secret one was for "Mode 1" or "Mode 2"."""
    side = Side(
        ["Island"] * 4 + ["Mountain"] * 4 + ["Forest"] * 4, hand=[name], library="20 Island"
    )
    if name == "Coercive Portal":
        side = Side([name], library="20 Island")
    s = Session(
        Imported(),
        ("human", "human"),
        seed=1,
        position=Position([side, Side([], library="20 Island")]),
    )
    for _ in range(40):
        decision = s._decision()
        assert decision is not None
        who = decision["decider"]
        options = [o["text"] for o in s.view(who)["question"]["options"]]
        if decision["reason"] == "Vote":
            assert sorted(options) == sorted(words)
            return
        wanted = [i for i, o in enumerate(options) if name in o]
        s.pick(who, wanted[0] if wanted else 0)
    raise AssertionError("nobody voted")


@pytest.mark.parametrize("name", ["Become Anonymous", "Ghastly Conscription"])
def test_a_shuffled_pile_is_in_no_known_order(name: str) -> None:
    """The first of the face-down creatures was always the one that everybody had seen."""
    dead = ["Hill Giant", "Runeclaw Bear", "Craw Wurm"]
    places = set()
    for seed in range(12):
        mine = Side(
            [*["Island"] * 4, *["Swamp"] * 7, "Serra Angel"], hand=[name], library="9 Shock"
        )
        at = Position([mine, Side([], graveyard=dead, library="9 Shock")])
        s = Session(Imported(), ("human", "human"), seed=seed, position=at)
        s.pick(0, next(i for i, o in enumerate(texts(s, 0)) if name in o))
        while (d := s._decision()) is not None and (d["reason"] == "Targets" or s.view(0)["stack"]):
            wanted = "Serra Angel" if name == "Become Anonymous" else "opponent"
            options = texts(s, d["decider"])
            s.pick(d["decider"], next((i for i, o in enumerate(options) if wanted in o), 0))
        down = [c["name"] for c in s.view(0)["battlefield"] if "face down" in c["state"]]
        assert len(down) == 3
        places.add(down.index("Serra Angel" if "Serra Angel" in down else "Hill Giant"))
    assert places == {0, 1, 2}


def texts(s: Session, player: int) -> list[str]:
    return [o["text"] for o in s.view(player)["question"]["options"]]


# ---- With more players ----


def test_phyrexian_atlas() -> None:
    """Only opponents with three poison counters, also when it is tapped for mana."""
    poison = {"poison": 3}
    t = Several(side("Phyrexian Atlas", counters=poison), side(counters=poison), side(counters={"poison": 2}))  # fmt: skip
    t.activate("Phyrexian Atlas")
    assert t.life() == [20, 19, 20]


def test_exterminator_magmarch() -> None:
    """The third player's only permanents that Doom Blade can destroy are chosen among."""
    theirs = side("Runeclaw Bear; Typhoid Rats")
    t = Several(side("Exterminator Magmarch", hand="Doom Blade"), side("Hill Giant"), theirs)
    t.cast("Doom Blade", "Hill Giant")
    assert [t.names(player=p) for p in (1, 2)] == [[], ["Typhoid Rats"]]


def test_exterminator_magmarch_has_nothing_to_choose() -> None:
    t = Several(side("Exterminator Magmarch", hand="Doom Blade"), side("Hill Giant"), side("Typhoid Rats"))  # fmt: skip
    t.cast("Doom Blade", "Hill Giant")
    assert [t.names(player=p) for p in (1, 2)] == [[], ["Typhoid Rats"]]


def test_exterminator_magmarch_and_my_own() -> None:
    t = Several(side("Exterminator Magmarch; Coral Merfolk", hand="Doom Blade"), side("Hill Giant"), side())  # fmt: skip
    t.cast("Doom Blade", "Coral Merfolk")
    assert t.names(player=1) == ["Hill Giant"]


@pytest.mark.parametrize("entered", [True, False])
def test_park_bleater(entered: bool) -> None:
    """Only a creature that entered this turn gets a sticker, and it is mine."""
    t = Fair(["Park Bleater", "Hill Giant"], ["Craw Wurm"], hands=[["Runeclaw Bear"]], libraries=[fair({"Forest": 20})])  # fmt: skip
    if entered:
        t.cast("Runeclaw Bear")
    t.activate("Park Bleater")
    on = [s.on for s in t.game.observe(0).players[0].stickers if s.on is not None]
    assert on == [c.id for c in t.cards() if entered and c.power == 2 and "Bear" in c.subtypes]


def test_tidal_flats() -> None:
    """Creatures that block one whose controller doesn't pay, and none that has flying."""
    [test] = script.tests_in("""- flats
      me: Tidal Flats; Runeclaw Bear; Wind Drake
      opp: Hill Giant; Serra Angel (tapped); Air Elemental
      start: opp main
      opp attack Hill Giant; Air Elemental ...
    """)
    t = script.Table(test)
    t.do(t.lines[0])
    while t.decision()["reason"] != "Blockers":
        t.passes()
    pairs = [[t.the(a)["id"], t.the(b)["id"]] for a, b in (("Runeclaw Bear", "Hill Giant"), ("Wind Drake", "Air Elemental"))]  # fmt: skip
    t.answer_exactly({"Block": pairs}, "block")
    t.do("activate Tidal Flats -> no")
    t.check("Runeclaw Bear has first strike")
    t.check("Wind Drake lacks first strike")
    t.do("activate Tidal Flats -> yes")
    assert (
        len([o for o in t.zone(1, "board") if o["tapped"] and "Land" in o["chars"]["types"]]) == 1
    )


def three(name: str, step: str = "main") -> Several:
    """The third player has a creature that nobody else ever controls."""
    mine = side(name, hand="Control Magic")
    return Several(mine, side("Hill Giant"), side("Craw Wurm"), step=step)


@pytest.mark.parametrize("name", ["Alicia Masters, Skilled Sculptor", "Trostani Discordant", "Brooding Saurian"])  # fmt: skip
def test_everybody_gets_back_what_they_own(name: str) -> None:
    t = three(name)
    t.cast("Control Magic", "Hill Giant")
    assert t.names(player=1) == []
    t.until("end")
    assert [t.names(player=p) for p in (1, 2)] == [["Hill Giant"], ["Craw Wurm"]]


@pytest.mark.parametrize(("name", "back"), [("Trostani Discordant", False), ("Brooding Saurian", True)])  # fmt: skip
def test_at_whose_end_step(name: str, back: bool) -> None:
    """Trostani waits for its controller's, and Brooding Saurian for anybody's."""
    t = Several(side(hand="Control Magic"), side(name), side("Hill Giant"))
    t.cast("Control Magic", "Hill Giant")
    t.until("end")
    assert t.names(player=2) == ["Hill Giant"] * back


def test_the_fall_of_lord_konda() -> None:
    """The second chapter gives all back, and the third turns it over."""
    t = three("The Fall of Lord Konda (lore 1)", "main2")
    t.cast("Control Magic", "Hill Giant")
    t.until("main", active=0)
    assert [t.names(player=p) for p in (1, 2)] == [["Hill Giant"], ["Craw Wurm"]]
    t.until("main", active=0)
    assert "Fragment of Konda" in t.names()


@pytest.mark.parametrize(("life", "made"), [(20, 2), (21, 0)])
def test_veteran_soldier(life: int, made: int) -> None:
    """One token for each opponent, unless one of them has more life than the attacked player."""
    mine = side("Veteran Soldier; Hill Giant (commander)", life=20)
    t = Several(mine, side(life=20), side(life=life), commander="Commander")
    t.attacks({"Hill Giant": "p1"})
    assert t.names().count("Soldier") == made
    assert t.life() == [20, 17 - (made > 0), life - (made > 0)]


@pytest.mark.parametrize(("name", "picks"), [("Agency Outfitter", "yes; graveyard"), ("Ajani's Aid", "yes")])  # fmt: skip
def test_a_library_that_cannot_be_searched_is_not_offered(name: str, picks: str) -> None:
    """[CR 608.2d]"""
    lines = f"me hand: {name}\nopp: Leonin Arbiter\ncast {name} -> {picks}"
    [test] = script.tests_in(f"- game\n{lines}")
    t = script.Table(test)
    for line in t.lines:
        t.do(line)
    assert t.asked and not any("library" in a for a in t.asked)
