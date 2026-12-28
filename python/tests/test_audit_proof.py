"""Abilities that did nothing in thousands of random games, each in the situation in which it must
work, and in the nearest one in which it must not. What is expected was written from the cards'
text and the rules."""

import pytest
from combat_texts import new
from several_players import Several, side

from mtg_cards.parse import Refused
from mtg_playtest import script

BIG = "Isamaru, Hound of Konda (commander)"


def play(lines: str) -> None:
    [test] = script.tests_in(f"- game\n{lines}")
    assert script.run(test) is None


PLAYS = """\
// Conditions to win or lose.
- Battle of Wits, no
  me: Battle of Wits
  to my upkeep
  = opp life 20
- Battle of Wits, yes
  me: Battle of Wits
  me library: 200 Island
  start: opp main
  to my upkeep
  = opp lost
- Barren Glory
  me lands: none
  me: Barren Glory
  start: opp main
  to my upkeep
  = opp lost
- Barren Glory, a card in hand
  me lands: none
  me: Barren Glory
  me hand: Shock
  start: opp main
  to my upkeep
  = me life 20
- Biovisionary
  me: 4 Biovisionary
  to end
  = opp lost
- Biovisionary, three
  me: 3 Biovisionary
  to end
  = me life 20
- Darksteel Reactor
  me: Darksteel Reactor (charge 19)
  start: opp main
  to my upkeep
  = opp lost
- Darksteel Reactor, 18
  me: Darksteel Reactor (charge 18)
  start: opp main
  to my upkeep
  = Darksteel Reactor charge 19
- Liliana's Contract
  me: Liliana's Contract; Bloodgift Demon; Rune-Scarred Demon; Reaper from the Abyss; Doom Whisperer
  start: opp main
  to my upkeep
  = opp lost
- Liliana's Contract, the same names
  me: Liliana's Contract; Bloodgift Demon; Rune-Scarred Demon; 2 Doom Whisperer
  start: opp main
  to my upkeep -> me
  = me life 19
- Happily Ever After
  me: Happily Ever After; Sol Ring; Jace Beleren (loyalty 3); Runeclaw Bear; Doom Whisperer; Hill Giant; Coral Merfolk
  me graveyard: Shock
  start: opp main
  to my upkeep
  = opp lost
- Happily Ever After, five types
  me: Happily Ever After; Sol Ring; Runeclaw Bear; Doom Whisperer; Hill Giant; Coral Merfolk
  me graveyard: Shock
  start: opp main
  to my upkeep
  = me life 20
- Phage the Untouchable, cast
  me hand: Phage the Untouchable
  cast Phage the Untouchable
  = me life 20
  to my main
  attack Phage the Untouchable
  = opp lost
- Phage the Untouchable, not cast
  me hand: Zombify
  me graveyard: Phage the Untouchable
  cast Zombify -> Phage the Untouchable
  = me lost
- Twenty-Toed Toad
  me: Twenty-Toed Toad (+1/+1 20)
  attack Twenty-Toed Toad
  = opp lost
- Ezio Auditore da Firenze
  me: Ezio Auditore da Firenze
  opp life: 13
  attack Ezio Auditore da Firenze -> yes
  = opp lost
- Ezio, too much life
  me: Ezio Auditore da Firenze
  opp life: 14
  attack Ezio Auditore da Firenze
  = me untapped 20
- Atemsis, All-Seeing
  me: Atemsis, All-Seeing
  me hand: Island; Shock; Divination; Mind Stone; Hill Giant; Craw Wurm
  attack Atemsis, All-Seeing -> yes
  = opp lost
- Atemsis, All-Seeing, five
  me: Atemsis, All-Seeing
  me hand: Island; Shock; Opt; Divination; Mind Stone; Hill Giant
  attack Atemsis, All-Seeing -> yes
  = opp life 16
- Angel of Destiny
  me: Angel of Destiny
  me life: 33
  attack Angel of Destiny
  = me life 37
  = opp life 20
  to end
  = opp lost
- Angel of Destiny, another attacked
  me: Angel of Destiny; Hill Giant
  me life: 40
  attack Hill Giant
  to end
  = me life 43
// What it takes to trigger.
- Agent of Treachery
  me: Agent of Treachery
  me hand: Agent of Treachery; Confiscate
  opp: Hill Giant; Mind Stone; Sol Ring; Runeclaw Bear
  me lands: 13 Island
  cast Agent of Treachery -> Hill Giant
  to end
  = me hand Confiscate
- Agent of Treachery, three
  me lands: 20 Island
  me: Agent of Treachery
  me hand: Agent of Treachery; Confiscate; Control Magic
  opp: Hill Giant; Mind Stone; Sol Ring; Runeclaw Bear
  cast Agent of Treachery -> Hill Giant
  cast Confiscate -> Mind Stone
  cast Control Magic -> Runeclaw Bear
  = me hand none
  to end
  = me hand 6 Wastes
- Ajani's Last Stand
  me: Snow-Covered Plains
  me hand: Ajani's Last Stand; Shock
  opp hand: Mind Rot
  start: opp main
  opp cast Mind Rot -> me
  = me count Avatar 1
- Ajani's Last Stand, no Plains
  me lands: Swamp
  me hand: Ajani's Last Stand; Shock
  opp hand: Mind Rot
  start: opp main
  opp cast Mind Rot -> me
  = me count Avatar 0
- Arahbo, Roar of the World
  me: Arahbo, Roar of the World; Savannah Lions
  attack Savannah Lions
  = opp life 10
- Arahbo, only one payment
  me: Arahbo, Roar of the World; Savannah Lions
  to combat -> Savannah Lions
  attack Savannah Lions -> no
  = opp life 15
- Archfiend's Vessel, cast
  me hand: Archfiend's Vessel
  cast Archfiend's Vessel
  = me board Archfiend's Vessel
- Archfiend's Vessel, reanimated
  me hand: Zombify
  me graveyard: Archfiend's Vessel
  cast Zombify -> Archfiend's Vessel
  = me board Demon
  = me exile Archfiend's Vessel
- Balthier and Fran
  me: Balthier and Fran; Smuggler's Copter; Hill Giant
  activate Smuggler's Copter -> Balthier and Fran
  attack Smuggler's Copter
  = opp life 16
- Balthier and Fran, crewed by another
  me: Balthier and Fran; Smuggler's Copter; Hill Giant
  activate Smuggler's Copter -> Hill Giant
  attack Smuggler's Copter
  = opp life 16
  = me untapped 20
- Breathless Knight, returned
  me: Breathless Knight
  me hand: Zombify; Hill Giant
  me graveyard: Runeclaw Bear
  cast Zombify -> Runeclaw Bear
  = Breathless Knight +1/+1 1
  cast Hill Giant
  = Breathless Knight +1/+1 1
- Breathless Knight, itself
  me hand: Zombify
  me graveyard: Breathless Knight
  cast Zombify -> Breathless Knight
  = Breathless Knight +1/+1 1
- Desert Warfare
  me: Desert Warfare; 5 Desert
  to combat
  = me count Warrior 5
- Desert Warfare, four
  me: Desert Warfare; 4 Desert
  to combat
  = me count Warrior 0
- Fearless Swashbuckler
  me: Fearless Swashbuckler; Smuggler's Copter; Hill Giant
  activate Smuggler's Copter -> Hill Giant
  attack Smuggler's Copter; Fearless Swashbuckler
  = me hand Wastes
- Fearless Swashbuckler, no Vehicle
  me: Fearless Swashbuckler
  attack Fearless Swashbuckler
  = me hand none
- Invader Parasite
  me hand: Invader Parasite
  opp: 2 Bayou
  opp hand: Bayou; Island
  cast Invader Parasite -> Bayou
  to opp main
  opp play Bayou
  = opp life 18
- Invader Parasite, another name
  me hand: Invader Parasite
  opp: 2 Bayou
  opp hand: Bayou; Island
  cast Invader Parasite -> Bayou
  to opp main
  opp play Island
  = opp life 20
- Jerren, Corrupted Bishop
  me life: 13
  me: Jerren, Corrupted Bishop
  to end
  = me board Ormendahl, the Corrupter
- Jerren, twelve
  me life: 12
  me: Jerren, Corrupted Bishop
  to end
  = me board Jerren, Corrupted Bishop
- Kitsune Mystic
  me: Kitsune Mystic; Holy Strength (on Kitsune Mystic); Flight (on Kitsune Mystic)
  to end
  = me board has Autumn-Tail, Kitsune Sage
- Kitsune Mystic, one Aura
  me: Kitsune Mystic; Holy Strength (on Kitsune Mystic)
  to end
  = me board has Kitsune Mystic
- Klaw, Master of Sound
  me: Klaw, Master of Sound
  me hand: Act on Impulse; Doom Blade
  me library: Shock; Mountain; Hill Giant
  opp hand: Doom Blade
  cast Act on Impulse
  cast Shock -> opp
  = Klaw, Master of Sound has indestructible
- Klaw, a land
  me: Klaw, Master of Sound
  me hand: Act on Impulse; Forest
  me library: Shock; Mountain; Hill Giant
  cast Act on Impulse
  play Mountain
  = Klaw, Master of Sound has indestructible
- Klaw, from the hand
  me: Klaw, Master of Sound
  me hand: Act on Impulse; Forest
  me library: Shock; Mountain; Hill Giant
  cast Act on Impulse
  play Forest
  = Klaw, Master of Sound lacks indestructible
- Metrognome
  me hand: Metrognome; Shock
  opp hand: Mind Rot
  start: opp main
  opp cast Mind Rot -> me
  = me count Gnome 4
- Metrognome, my own spell
  me hand: Metrognome; Shock; Mind Rot
  cast Mind Rot -> me
  = me count Gnome 0
- Nether Spirit
  me graveyard: Nether Spirit; Shock
  start: opp main
  to my upkeep
  = me board Nether Spirit
- Nether Spirit, not alone
  me graveyard: Nether Spirit; Hill Giant
  start: opp main
  to my upkeep
  = me board none
- Rose Tyler
  me: Rose Tyler; Mind Stone (time 1); Hill Giant (time 2)
  attack Rose Tyler
  = Rose Tyler time 2
- Rose Tyler, none
  me: Rose Tyler; Mind Stone
  attack Rose Tyler
  = Rose Tyler time 0
- Selvala, Heart of the Wilds
  me: Selvala, Heart of the Wilds
  me hand: Hill Giant
  cast Hill Giant -> yes
  = me hand Wastes
- Selvala, Heart of the Wilds, not greater
  me: Selvala, Heart of the Wilds; Hill Giant
  me hand: Hill Giant
  cast Hill Giant
  = me hand none
- Spellpyre Phoenix, two cycled
  me graveyard: Spellpyre Phoenix
  me hand: 2 Censor
  activate Censor
  activate Censor
  to end
  = me hand has Spellpyre Phoenix
- Spellpyre Phoenix, one cycled
  me graveyard: Spellpyre Phoenix
  me hand: 2 Censor
  activate Censor
  to end
  = me hand lacks Spellpyre Phoenix
- Tenuous Truce
  me: Tenuous Truce (on opp)
  to end
  = me hand none
  to opp end
  = me hand Wastes
  = opp hand 2 Wastes
- Tenuous Truce, attacked
  me: Tenuous Truce (on opp); Hill Giant
  attack Hill Giant
  = me graveyard Tenuous Truce
- Quest for the Nihil Stone
  me: Quest for the Nihil Stone (quest 2)
  to opp upkeep -> yes
  = opp life 15
- Quest for the Nihil Stone, one
  me: Quest for the Nihil Stone (quest 1)
  to opp upkeep
  = opp life 20
- Ghost of Ramirez DePietro
  me: Ghost of Ramirez DePietro
  me hand: Tome Scour
  me graveyard: Opt
  me library: Shock; Duress; Hill Giant; Island; Forest
  cast Tome Scour -> me
  attack Ghost of Ramirez DePietro -> Hill Giant
  = me hand Hill Giant
- Ghost of Ramirez DePietro, earlier
  me: Ghost of Ramirez DePietro
  me graveyard: Opt
  attack Ghost of Ramirez DePietro
  = me graveyard Opt
- Valakut, the Molten Pinnacle
  me lands: 5 Mountain
  me: Valakut, the Molten Pinnacle
  me hand: Mountain
  play Mountain -> opp
  = opp life 17
- Valakut, four others
  me lands: 4 Mountain
  me: Valakut, the Molten Pinnacle
  me hand: Mountain
  play Mountain
  = opp life 20
- Entangling Trap
  me: Entangling Trap
  opp: Hill Giant; Runeclaw Bear
  me library: Craw Wurm; Craw Wurm
  me hand: Lash Out
  cast Lash Out -> Runeclaw Bear; Hill Giant
  = opp life 17
  = Hill Giant tapped
  to opp main
  = Hill Giant tapped
  to my main
  to opp main
  = Hill Giant untapped
- Entangling Trap, lost
  me: Entangling Trap
  opp: Hill Giant; Runeclaw Bear
  opp library: Craw Wurm
  me library: Island; Island
  me hand: Lash Out
  cast Lash Out -> Runeclaw Bear; Hill Giant
  = opp life 20
  = Hill Giant tapped
  to opp main
  = Hill Giant untapped
// A dungeon, the initiative and a commander.
- Barrowin of Clan Undurr
  me lands: 16 Plains
  me: Barrowin of Clan Undurr
  me hand: 4 Veteran Dungeoneer
  me graveyard: Runeclaw Bear
  cast Veteran Dungeoneer -> Lost Mine of Phandelver
  cast Veteran Dungeoneer
  cast Veteran Dungeoneer
  cast Veteran Dungeoneer
  attack Barrowin of Clan Undurr -> Runeclaw Bear
  = me board has Runeclaw Bear
- Barrowin of Clan Undurr, no dungeon
  me: Barrowin of Clan Undurr
  me graveyard: Runeclaw Bear
  attack Barrowin of Clan Undurr
  = me graveyard Runeclaw Bear
- Ravenloft Adventurer
  me lands: 16 Plains; 4 Swamp
  me: Ravenloft Adventurer
  opp: Hill Giant; Runeclaw Bear
  me hand: 4 Veteran Dungeoneer; Doom Blade
  cast Doom Blade -> Hill Giant
  cast Veteran Dungeoneer -> Lost Mine of Phandelver
  cast Veteran Dungeoneer
  cast Veteran Dungeoneer
  attack Ravenloft Adventurer
  = opp life 16
- Ravenloft Adventurer, completed
  me lands: 16 Plains; 4 Swamp
  me: Ravenloft Adventurer
  opp: Hill Giant
  me hand: 4 Veteran Dungeoneer; Doom Blade
  cast Doom Blade -> Hill Giant
  cast Veteran Dungeoneer -> Lost Mine of Phandelver
  cast Veteran Dungeoneer
  cast Veteran Dungeoneer
  cast Veteran Dungeoneer
  attack Ravenloft Adventurer
  = opp exile Hill Giant
  = Ravenloft Adventurer hit 0
  = opp life 15
- Sarevok's Tome
  me lands: 19 Plains
  me: Sarevok's Tome
  me hand: 4 Veteran Dungeoneer
  me library: Island; Hill Giant; Island
  = me cant activate Sarevok's Tome #2
  cast Veteran Dungeoneer -> Lost Mine of Phandelver
  cast Veteran Dungeoneer
  cast Veteran Dungeoneer
  cast Veteran Dungeoneer
  activate Sarevok's Tome -> Hill Giant
  = me board has Hill Giant
- Rasaad yn Bashir
  me: Rasaad yn Bashir; Hill Giant
  me hand: White Plume Adventurer
  cast White Plume Adventurer
  attack Rasaad yn Bashir; Hill Giant ...
  = Hill Giant 3/6
  to main2
  = opp life 8
- Safana, Calimport Cutthroat
  me: Safana, Calimport Cutthroat
  me hand: White Plume Adventurer
  cast White Plume Adventurer
  to end
  = me count Treasure 1
- Echo Storm
  me lands: 4 Island; 4 Swamp; 8 Plains
  me: Isamaru, Hound of Konda (commander); Mind Stone
  me hand: Doom Blade; Echo Storm
  cast Doom Blade -> Isamaru, Hound of Konda; Isamaru, Hound of Konda
  cast Isamaru, Hound of Konda
  cast Echo Storm -> Mind Stone
  = me count Artifact 3
- Jirina
  me lands: 4 Swamp; 8 Plains; 4 Mountain
  me: Isamaru, Hound of Konda (commander)
  me hand: Doom Blade; Jirina Kudro
  cast Doom Blade -> Isamaru, Hound of Konda; Isamaru, Hound of Konda
  cast Isamaru, Hound of Konda
  cast Jirina Kudro
  = me count Soldier 2
- Jirina, never cast
  me: Isamaru, Hound of Konda (commander)
  me hand: Jirina Kudro
  cast Jirina Kudro
  = me count Soldier 1
- Siege-Gang Lieutenant
  me: Siege-Gang Lieutenant; Isamaru, Hound of Konda (commander)
  to combat
  = me count Goblin 3
- Siege-Gang Lieutenant, none
  me: Siege-Gang Lieutenant; Isamaru, Hound of Konda
  to combat
  = me count Goblin 1
// Costs that are seldom paid.
- Skeleton Scavengers, regenerates
  me: Skeleton Scavengers (+1/+1 2)
  me hand: Lightning Bolt
  activate Skeleton Scavengers
  cast Lightning Bolt -> Skeleton Scavengers
  = Skeleton Scavengers +1/+1 3
  = Skeleton Scavengers tapped
- Lathril, Blade of the Elves
  me: Lathril, Blade of the Elves; 10 Llanowar Elves
  activate Lathril, Blade of the Elves
  = opp life 10
  = me life 30
- Lathril, nine
  me: Lathril, Blade of the Elves; 9 Llanowar Elves
  = me cant activate Lathril, Blade of the Elves
- Quest for the Holy Relic
  me: Quest for the Holy Relic (quest 5); Hill Giant
  me library: Island; Bonesplitter
  activate Quest for the Holy Relic -> Bonesplitter
  = Hill Giant 5/3
- Quest for the Holy Relic, four
  me: Quest for the Holy Relic (quest 4); Hill Giant
  = me cant activate Quest for the Holy Relic
- The Filigree Sylex
  me: The Filigree Sylex (oil 2); Mind Stone (oil 8)
  activate The Filigree Sylex #3 -> opp
  = opp life 10
- The Filigree Sylex, nine
  me: The Filigree Sylex (oil 1); Mind Stone (oil 8)
  = me cant activate The Filigree Sylex #3
- Shadowborn Apostle
  me: 6 Shadowborn Apostle
  me library: Island; Lord of the Pit
  activate Shadowborn Apostle -> Lord of the Pit
  = me board Lord of the Pit
- Shadowborn Apostle, five
  me: 5 Shadowborn Apostle
  = me cant activate Shadowborn Apostle
- Rift Elemental
  me: Rift Elemental; Mind Stone (time 1)
  activate Rift Elemental
  = Rift Elemental 3/1
  = Mind Stone time 0
- Rift Elemental, none
  me: Rift Elemental; Mind Stone
  opp: Mind Stone (time 1)
  = me cant activate Rift Elemental
- Rift Elemental, suspended
  me: Rift Elemental
  me hand: Rift Bolt
  activate Rift Bolt
  activate Rift Elemental
  = Rift Elemental 3/1
- Templar Knight
  me: 5 Templar Knight
  me library: Island; Mox Amber
  attack Templar Knight; Templar Knight; Templar Knight; Templar Knight; Templar Knight ...
  activate Templar Knight -> Mox Amber
  = me board has Mox Amber
- Trenzalore Clocktower
  me: Trenzalore Clocktower (time 12); The Tenth Doctor
  me hand: Opt
  me graveyard: Shock
  activate Trenzalore Clocktower
  = me library 25
  = me graveyard none
  = me exile Trenzalore Clocktower
- Deathless Behemoth
  me hand: Call the Scions
  me graveyard: Deathless Behemoth
  cast Call the Scions
  activate Deathless Behemoth
  = me hand Deathless Behemoth
- Ulamog's Nullifier
  me hand: Ulamog's Nullifier
  opp hand: Divination
  opp exile: Shock; Duress
  start: opp main
  opp cast Divination ...
  cast Ulamog's Nullifier -> Divination; yes
  = opp graveyard Shock; Duress; Divination
- Ulamog's Nullifier, one card
  me hand: Ulamog's Nullifier
  opp hand: Divination
  opp exile: Shock
  start: opp main
  opp cast Divination ...
  cast Ulamog's Nullifier -> Divination
  = opp graveyard Divination
  = opp hand 2 Wastes
- Gravestorm
  me: Gravestorm
  opp graveyard: Shock
  start: opp main
  to my upkeep -> no
  = me hand Wastes
- Gravestorm, exiled
  me: Gravestorm
  opp graveyard: Shock
  start: opp main
  to my upkeep -> yes
  = opp exile Shock
  = me hand none
- Thelon's Chant, theirs
  me: Thelon's Chant
  opp: Hill Giant
  opp hand: Swamp
  start: opp main
  opp play Swamp -> yes
  = Hill Giant -1/-1 1
  = opp life 20
- Tourach's Chant, declined
  me: Tourach's Chant
  opp: Hill Giant
  opp hand: Forest
  start: opp main
  opp play Forest -> no
  = opp life 17
- Kaervek's Spite
  me hand: Kaervek's Spite; Opt
  me: Hill Giant
  me lands: 3 Swamp
  cast Kaervek's Spite -> opp
  = opp life 15
  = me hand none
  = me board none
- Perplex
  me hand: Perplex
  opp hand: Shock; Divination
  start: opp main
  opp cast Divination ...
  cast Perplex -> Divination
  = opp hand 2 Wastes
  = opp graveyard Shock; Divination
// Abilities with a condition or a rare target.
- Dreadlight Monstrosity
  me: Dreadlight Monstrosity
  = me cant activate Dreadlight Monstrosity
- Dreadlight Monstrosity, exiled
  me: Dreadlight Monstrosity
  me exile: Shock
  opp: Hill Giant
  activate Dreadlight Monstrosity
  attack Dreadlight Monstrosity
  = opp life 15
- Declaration of Naught
  me hand: Declaration of Naught
  opp hand: Shock; Opt
  cast Declaration of Naught -> Shock
  to opp main
  opp cast Shock -> me ...
  activate Declaration of Naught -> Shock
  = me life 20
  = opp graveyard Shock
- Kitsa, Otterball Elite
  me: Kitsa, Otterball Elite (+1/+1 2)
  me hand: Shock
  cast Shock -> opp ...
  activate Kitsa, Otterball Elite #2 -> Shock; opp
  = opp life 16
- Kitsa, Otterball Elite, too weak
  me: Kitsa, Otterball Elite
  me hand: Shock
  cast Shock -> opp ...
  = me cant activate Kitsa, Otterball Elite #2
- Merfolk Assassin
  me: Merfolk Assassin
  opp: Hill Giant; Segovian Leviathan
  activate Merfolk Assassin -> Segovian Leviathan
  = opp graveyard Segovian Leviathan
- Merfolk Assassin, none
  me: Merfolk Assassin
  opp: Hill Giant
  = me cant activate Merfolk Assassin
- Savaen Elves
  me: Savaen Elves
  opp: Strip Mine; Wild Growth (on Strip Mine)
  activate Savaen Elves -> Wild Growth
  = opp graveyard Wild Growth
- Savaen Elves, a creature's
  me: Savaen Elves
  opp: Hill Giant; Pacifism (on Hill Giant)
  = me cant activate Savaen Elves
- Maze of Shadows
  me: Maze of Shadows; Dauthi Horror
  attack Dauthi Horror ...
  activate Maze of Shadows #1 -> Dauthi Horror
  = Dauthi Horror untapped
  to main2
  = opp life 20
- Nature's Chosen, white
  me: Savannah Lions; Nature's Chosen (on Savannah Lions); Hill Giant (tapped)
  activate Nature's Chosen #2 -> Hill Giant
  = Hill Giant untapped
  = Savannah Lions tapped
- Nature's Chosen, red
  me: Hill Giant; Nature's Chosen (on Hill Giant)
  = me cant activate Nature's Chosen #2
- Vigilant Martyr
  me: Vigilant Martyr; Glorious Anthem
  opp hand: Disenchant
  start: opp main
  opp cast Disenchant -> Glorious Anthem ...
  activate Vigilant Martyr #2 -> Disenchant
  = me board has Glorious Anthem
- Spinerock Knoll
  me hand: Spinerock Knoll; 3 Lightning Bolt
  me library: Craw Wurm; Shock; Opt; Island
  play Spinerock Knoll -> Craw Wurm
  cast Lightning Bolt -> opp
  cast Lightning Bolt -> opp
  cast Lightning Bolt -> opp
  to my main
  activate Spinerock Knoll
  = me count Wurm 0
- Spinerock Knoll, seven
  me hand: Spinerock Knoll; 3 Lightning Bolt
  me library: Craw Wurm; Shock; Opt; Island
  play Spinerock Knoll -> Craw Wurm
  to my main
  cast Lightning Bolt -> opp
  cast Lightning Bolt -> opp
  cast Lightning Bolt -> opp
  activate Spinerock Knoll -> Craw Wurm
  = me count Wurm 1
- Bubbling Cauldron
  me: Bubbling Cauldron; Festering Newt
  activate Bubbling Cauldron #2
  = opp life 16
  = me life 24
- Bubbling Cauldron, other
  me: Bubbling Cauldron; Hill Giant
  = me cant activate Bubbling Cauldron #2
- Feast of Blood
  me hand: Feast of Blood
  me: 2 Vampire Nighthawk
  opp: Hill Giant
  cast Feast of Blood -> Hill Giant
  = opp graveyard Hill Giant
  = me life 24
- Feast of Blood, one
  me hand: Feast of Blood
  me: Vampire Nighthawk
  opp: Hill Giant
  = me cant cast Feast of Blood
- Resounding Silence
  me hand: Resounding Silence
  opp: Hill Giant
  start: opp main
  opp attack Hill Giant ...
  cast Resounding Silence -> Hill Giant
  = opp exile Hill Giant
- Resounding Silence, none attacks
  me hand: Resounding Silence
  opp: Hill Giant
  = me cant cast Resounding Silence
- Resounding Silence, cycled
  me hand: Resounding Silence
  me lands: 3 Forest; 3 Plains; 3 Island
  opp: Hill Giant; Craw Wurm
  start: opp main
  opp attack Hill Giant; Craw Wurm ...
  activate Resounding Silence -> Hill Giant; Craw Wurm
  = opp exile Hill Giant; Craw Wurm
  = me hand Wastes
- Living End, suspended
  me hand: Living End
  me: Hill Giant
  me graveyard: Craw Wurm
  activate Living End
  to opp main
  to my main
  to opp main
  to my main
  to opp main
  to my main -> Living End
  = me board has Craw Wurm
  = me graveyard has Hill Giant
- Don Andres
  me: Don Andres, the Renegade
  me hand: Dire Fleet Daredevil; Divination
  opp graveyard: Mind Rot
  cast Divination
  = me count Treasure 0
  cast Dire Fleet Daredevil -> Mind Rot
  cast Mind Rot -> opp
  = me count Treasure 2
"""


@pytest.mark.parametrize("test", script.tests_in(PLAYS), ids=lambda test: test.title)
def test_it_does_something_when_it_must(test: script.Test) -> None:
    assert script.run(test) is None


# ---- What never worked ----


def test_an_artifact_they_control() -> None:
    """Who "they" are is known only once the ability is activated."""
    play("""
      me: Avalanche of Sector 7
      opp: Mind Stone
      opp activate Mind Stone
      = opp life 19
    """)
    play("""
      me: Avalanche of Sector 7; Mind Stone
      activate Mind Stone
      = opp life 20
      = me life 20
    """)


@pytest.mark.parametrize("whose", ["me", "opp"])
@pytest.mark.parametrize(
    ("text", "picks", "left"),
    [
        ("Remove a counter from target creature.", 0, 2),
        ("You may remove a counter from target creature.", 1, 2),
        ("Remove up to two counters from target creature.", 2, 1),
        ("Remove up to two counters from target creature.", 0, 3),
        ("Remove any number of counters from target creature.", 3, 0),
    ],
)
def test_counters_on_what_anybody_controls(whose: str, text: str, picks: int, left: int) -> None:
    """[CR 122.1, 118.3]"""
    name = new(f"Proof Solvent {len(text)}", text, "Sorcery", mana_cost="{B}")
    answers = ["yes"] if text.startswith("You may") else ["Hill Giant"] * picks
    play(f"""
      me hand: {name}
      {whose}: Hill Giant (+1/+1 3); Runeclaw Bear
      cast {name} -> {"; ".join(["Hill Giant", *answers])}
      = Hill Giant +1/+1 {left}
    """)


@pytest.mark.parametrize(
    "lines",
    [
        """
        me: Thrull Parasite
        opp: Hill Giant (+1/+1 3)
        activate Thrull Parasite -> Hill Giant
        = Hill Giant +1/+1 2
        """,
        """
        me hand: Heartless Act
        opp: Hill Giant (+1/+1 3) (flying 1)
        cast Heartless Act -> Hill Giant; Hill Giant; Hill Giant; Hill Giant
        = Hill Giant 3/3
        """,
        """
        me: Hex Parasite
        opp: Jace Beleren (loyalty 3)
        activate Hex Parasite -> 2; Jace Beleren; Jace Beleren; Jace Beleren
        = Jace Beleren loyalty 1
        = Hex Parasite 3/1
        """,
        """
        me: Ferropede
        opp: Hill Giant (+1/+1 3)
        attack Ferropede -> Hill Giant
        = Hill Giant +1/+1 2
        """,
    ],
)
def test_cards_that_remove_counters(lines: str) -> None:
    play(lines)


def test_as_much_mana_as_there_are_counters() -> None:
    """It could never be activated. [CR 602.2b]"""
    play("""
      me: Skeleton Scavengers (+1/+1 2)
      me lands: Swamp
      = me cant activate Skeleton Scavengers
    """)
    play("""
      me: Skeleton Scavengers (+1/+1 2)
      me lands: 3 Swamp
      activate Skeleton Scavengers
      = me untapped 1
    """)


@pytest.mark.parametrize(
    "text",
    [
        # The engine doesn't say which card was explored.
        "Whenever a creature you control explores a land card, draw a card.",
        "Whenever a creature you control explores a nonland card, draw a card.",
        # It looks for these only among what the payer controls.
        "Cumulative upkeep—Put a +1/+1 counter on a creature an opponent controls.",
        # Nothing but an amount can depend on something in the cost of an ability.
        "Pay {B} for each +1/+1 counter on this creature: Draw a card.",
    ],
)
def test_what_could_never_happen_is_refused(text: str) -> None:
    with pytest.raises(Refused):
        new(f"Proof Refused {len(text)}", text)


# ---- With more players ----


@pytest.mark.parametrize(
    ("board", "who", "dealt"),
    [
        ("Hydra Omnivore", "Hydra Omnivore", 8),
        ("Amarant Coral", "Amarant Coral", 5),
        ("Hill Giant; Super State (on Hill Giant)", "Hill Giant", 9),
        (f"Kediss, Emberclaw Familiar; {BIG}", "Isamaru, Hound of Konda", 2),
        ("Vincent, Vengeful Atoner (+1/+1 4)", "Vincent, Vengeful Atoner", 7),
    ],
)
def test_that_much_to_each_other_opponent(board: str, who: str, dealt: int) -> None:
    t = Several(side(board, life=20), side(life=20), side(life=20), commander="Commander")
    t.attacks({who: "p1"})
    assert t.life() == [20, 20 - dealt, 20 - dealt]


def test_not_to_each_other_opponent() -> None:
    """Vincent's power has to be 7."""
    t = Several(side("Vincent, Vengeful Atoner (+1/+1 3)"), side(), side())
    t.attacks({"Vincent, Vengeful Atoner": "p1"})
    assert t.life()[2] == 20


@pytest.mark.parametrize(
    ("mine", "life", "whom", "hands"),
    [
        ("Breena, the Demagogue", 30, "p2", [0, 1, 0, 0]),
        ("Breena, the Demagogue", 20, "p2", [0, 0, 0, 0]),
        ("Karazikar, the Eye Tyrant", 20, "p2", [1, 1, 0, 0]),
        ("Karazikar, the Eye Tyrant", 20, "p0", [0, 0, 0, 0]),
        ("Nelly Borca, Impulsive Accuser", 20, "p2", [1, 1, 0, 0]),
        ("Nelly Borca, Impulsive Accuser", 20, "p0", [0, 0, 0, 0]),
    ],
)
def test_an_opponent_attacks_another(mine: str, life: int, whom: str, hands: list[int]) -> None:
    t = Several(side(mine), side("Hill Giant"), side(life=life), side(), active=1)
    t.attacks({"Hill Giant": whom})
    assert t.sizes("hand") == hands


@pytest.mark.parametrize(("other", "drawn"), [("p2", 1), ("p0", 0)])
def test_firemane_commando(other: str, drawn: int) -> None:
    """They draw only if none of those creatures attacked me."""
    t = Several(side("Firemane Commando"), side("Hill Giant; Runeclaw Bear"), side(), active=1)
    t.attacks({"Hill Giant": "p2", "Runeclaw Bear": other})
    assert t.sizes("hand") == [0, drawn, 0]


@pytest.mark.parametrize(("bear", "life"), [("p2", [17, 20, 18]), (None, [20, 20, 20])])
def test_suppressor_skyguard(bear: str | None, life: list[int]) -> None:
    """Only if another opponent of theirs isn't attacked."""
    t = Several(side("Suppressor Skyguard"), side("Hill Giant; Runeclaw Bear"), side(), active=1)
    t.attacks({"Hill Giant": "p0"} | ({"Runeclaw Bear": bear} if bear else {}))
    assert t.life() == life


def test_archnemesis_moves_to_who_attacks() -> None:
    t = Several(side("Runeclaw Bear", hand="Archnemesis"), side(), side("Hill Giant"))
    t.cast("Archnemesis", "p1")
    t.until("main", active=2)
    t.attacks({"Hill Giant": "p0"}, "0:yes")
    t.until("main", active=0)
    before = t.life()
    t.attacks({"Runeclaw Bear": "p2"})
    assert [b - a for a, b in zip(before, t.life(), strict=True)] == [2, 0, -4]


def test_ramses_wins_when_who_he_attacked_loses() -> None:
    t = Several(side("Ramses, Assassin Lord"), side(life=3), side())
    t.attacks({"Ramses, Assassin Lord": "p1"})
    assert t.decision() is None
    t = Several(side("Ramses, Assassin Lord", hand="Shock"), side(life=2), side())
    t.cast("Shock", "p1")
    assert t.decision() is not None


def test_curse_of_vengeance() -> None:
    hand = "Curse of Vengeance; Shock"
    t = Several(side(hand=hand), side(life=2, hand="Shock"), side())
    t.cast("Curse of Vengeance", "p1")
    t.cast("Shock", "p2", by=1)
    t.cast("Shock", "p1")
    assert (t.life()[0], t.sizes("hand")[0]) == (21, 1)


@pytest.mark.parametrize("poison", [2, 3])
def test_corrupted(poison: int) -> None:
    """Three poison counters, in a graveyard as on the battlefield."""
    them = side(counters={"poison": poison})
    t = Several(side("The Seedcore; Llanowar Elves", graveyard="Fleshless Gladiator"), them)
    assert bool(t.options(0, "activate", "Fleshless Gladiator")) == (poison == 3)
    if poison == 3:
        t.activate("The Seedcore", "Llanowar Elves")
        t.activate("Fleshless Gladiator")
        assert t.life()[0] == 19 and t.size("Llanowar Elves") == (3, 2)
