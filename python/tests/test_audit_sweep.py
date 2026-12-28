"""Forms of words that many cards share, each played by three on one or two of the cards: what must
happen to each player, and what must not; what lasts, when its source leaves or changes hands; and
players who have lost. What is expected comes from the Oracle text and the rules."""

from __future__ import annotations

import re

import pytest
from test_audit_read12 import Play

from mtg_playtest.script import Wrong


class Sweep(Play):
    """Also `next -> picks`: what is on top of the stack resolves, and what triggers then stays there."""

    def do(self, line: str) -> None:
        what, _, given = line.partition(" -> ")
        if what != "next":
            return super().do(line)
        self.asked = []
        picks = [p.strip() for p in given.split(";") if p.strip()]
        top = self.view()["stack"][-1]["id"]
        while (stack := self.view()["stack"]) and stack[-1]["id"] == top:
            self.passes()
            self.announce(picks)
        assert not picks, f"never asked for: {picks}; {self.asked}"


PLAYS = """\
## Bloodtithe Collector
p0 hand: Shock; Bloodtithe Collector
p1 hand: Memnite
p2 hand: Hill Giant
p0 cast Shock -> p2
p0 cast Bloodtithe Collector
= p1 hand none
= p2 hand none
---
p0 hand: Bloodtithe Collector
p1 hand: Memnite
p2 hand: Hill Giant
p0 cast Bloodtithe Collector
= p1 hand Memnite
= p2 hand Hill Giant
## Zealous Persecution
p0: Memnite
p0 hand: Zealous Persecution; Ornithopter
p1: Hill Giant
p2: Serra Angel
p0 cast Zealous Persecution
p0 cast Ornithopter
= Memnite 2/2
= Ornithopter 0/2
= Hill Giant 2/2
= Serra Angel 3/3
to p1 upkeep
= Serra Angel 4/4
## Ajani, Nacatl Pariah
p0: Savannah Lions
p0 hand: Ajani, Nacatl Pariah; Shock
p1: Hill Giant; Memnite; Glorious Anthem; Sol Ring
p2: Serra Angel; Wastes
p0 cast Ajani, Nacatl Pariah
p0 cast Shock -> Savannah Lions; yes
= Ajani, Nacatl Avenger loyalty 3
p0 activate Ajani, Nacatl Avenger #1
to p1 main
to p0 main
p0 activate Ajani, Nacatl Avenger #3 -> Sol Ring; Hill Giant
= p1 board Glorious Anthem; Hill Giant; Sol Ring
= p2 board Serra Angel; Wastes
= p0 board has Ajani, Nacatl Avenger
## Teysa, Opulent Oligarch
p0: Teysa, Opulent Oligarch
p0 hand: Shock; Lava Spike
p1: Hill Giant
p2:
p0 cast Shock -> p1
p0 cast Lava Spike -> p2
to end
= p0 count Clue 2
---
p0: Teysa, Opulent Oligarch
p0 hand: Shock; Lava Spike
p1:
p2:
p0 cast Shock -> p1
p0 cast Lava Spike -> p0
to end
= p0 count Clue 1
---
p0: Teysa, Opulent Oligarch
p0 hand: Shock; Lava Spike
p1:
p2 life: 2
p0 cast Shock -> p2
p0 cast Lava Spike -> p1
to end
= p0 count Clue 1
## Dandân
p0: Dandân
p1 lands: 2 Island
p2 lands: 2 Mountain
attack Dandân at p1
= life 20 16 20
---
p0: Dandân; Hill Giant
p1 lands: 2 Mountain
p2 lands: 2 Mountain
= p0 can attack Hill Giant
= p0 cant attack Dandân
## Grand Abolisher
p0: Grand Abolisher
p1: Prodigal Pyromancer; Sol Ring
p1 hand: Shock
p2: Prodigal Pyromancer
p2 hand: Shock
= p1 cant cast Shock
= p1 cant activate Prodigal Pyromancer
= p1 cant activate Sol Ring
= p2 cant cast Shock
to p1 main
= p2 can cast Shock
= p1 can activate Prodigal Pyromancer
## Gonti, Lord of Luxury
p0 hand: Gonti, Lord of Luxury; Murder
p1 library: Hill Giant; Shock; Memnite; Serra Angel; Craw Wurm
p2:
p0 cast Gonti, Lord of Luxury -> p1; Hill Giant
= p1 exile face-down
= p1 top Craw Wurm
p0 cast Murder -> Gonti, Lord of Luxury
to p1 main
= p1 cant cast Hill Giant
to p0 main
p0 cast Hill Giant
= p0 board Hill Giant
## Eluge, the Shoreless Sea
p0 hand: Eluge, the Shoreless Sea; Stone Rain
p0 lands: 10 Island; 4 Mountain
p1 lands: Plains
p2: 
p0 cast Eluge, the Shoreless Sea -> Plains
= Plains is Island
= Plains is Plains
= Eluge, the Shoreless Sea 10/10
---
p0 hand: Eluge, the Shoreless Sea; Boomerang
p0 lands: 10 Island; 4 Mountain
p1 lands: Plains
p2: 
p0 cast Eluge, the Shoreless Sea -> Plains
p0 cast Boomerang -> Plains
to p1 main
p1 play Plains
= Plains isnt Island
## Garruk, Veiled Butcher
p0: Garruk, Veiled Butcher (loyalty 5); Memnite
p1: Llanowar Elves
p2: Runeclaw Bear; Ornithopter
p0 activate Garruk, Veiled Butcher #2 -> Ornithopter
= p0 graveyard Memnite
= p1 exile Llanowar Elves
= p2 exile Ornithopter
= p0 count Beast 1
---
p0: Garruk, Veiled Butcher (loyalty 5)
p1 hand: Memnite; Ornithopter; Shock
p2 hand: Forest; Shock; Island
p0 activate Garruk, Veiled Butcher #3 -> Memnite; Ornithopter; Forest; Shock
= p0 hand Wastes
= p1 hand Shock
= p2 hand Island
## Icefall Regent
p0 hand: Icefall Regent
p1: Hill Giant
p1 hand: Shock; Murder
p2 hand: Shock
p2 lands: 3 Mountain
p0 cast Icefall Regent
= Hill Giant tapped
= p2 can cast Shock
to p1 main
= Hill Giant tapped
p1 cast Murder -> Icefall Regent
= p0 board none
to p2 main
to p0 main
to p1 main
= Hill Giant untapped
---
p0 hand: Icefall Regent
p1: Hill Giant
p2 hand: Shock; Shock
p2 lands: 4 Mountain
p0 cast Icefall Regent
p2 cast Shock -> Icefall Regent
= Icefall Regent damage 2
p2 cast Shock -> p1
= life 20 18 20
---
p0 hand: Icefall Regent
p1: Hill Giant
p2 hand: Control Magic
p0 cast Icefall Regent
to p1 main
= Hill Giant tapped
to p2 main
p2 cast Control Magic -> Icefall Regent
to p0 main
to p1 main
= Hill Giant untapped
## Kumano Faces Kakkazan
p0 hand: Kumano Faces Kakkazan
p1: Jace Beleren (loyalty 3); Hill Giant
p2: Chandra Nalaar (loyalty 6)
p0: Garruk Wildspeaker (loyalty 3)
p0 cast Kumano Faces Kakkazan
= life 20 19 19
= Jace Beleren loyalty 2
= Chandra Nalaar loyalty 5
= Garruk Wildspeaker loyalty 3
= Hill Giant damage 0
## Sheoldred
p0 hand: Sheoldred
p1: Hill Giant; Jace Beleren (loyalty 3)
p1 graveyard: Craw Wurm
p2: Serra Angel
p2 graveyard: 7 Shock
p0 cast Sheoldred -> Jace Beleren
= p1 board Hill Giant
= p2 board none
p0 activate Sheoldred -> Hill Giant
= p1 board none
= p1 graveyard Craw Wurm; Hill Giant; Jace Beleren
---
p0: Sheoldred
p1 graveyard: 7 Shock
p2 graveyard: 7 Shock
p0 graveyard: 9 Shock
= p0 cant activate Sheoldred
## Valki, God of Lies
p0 hand: Valki, God of Lies; Shock
p1 hand: Hill Giant; Memnite
p2 hand: Serra Angel; Shock
p0 cast Valki, God of Lies -> Hill Giant
= p1 exile Hill Giant
= p1 hand Memnite
= p2 exile Serra Angel
= p2 hand Shock
p0 cast Shock -> Valki, God of Lies
= p1 hand Hill Giant; Memnite
= p2 hand Serra Angel; Shock
= p1 exile none
## Liliana of the Veil
p0: Liliana of the Veil (loyalty 6)
p1: Hill Giant; Memnite
p2: Serra Angel
p0 activate Liliana of the Veil #2 -> p1; Memnite
= p1 board Hill Giant
= p2 board Serra Angel
---
p0: Liliana of the Veil (loyalty 3)
p0 hand: Shock
p1 hand: Memnite; Ornithopter
p2 hand: Forest
p0 activate Liliana of the Veil #1 -> Memnite
= p0 hand none
= p1 hand Ornithopter
= p2 hand none
## Hazardous Blast
p0: Hill Giant
p0 hand: Hazardous Blast
p1: Craw Wurm; Memnite
p2: Runeclaw Bear
p0 cast Hazardous Blast
= p1 board Craw Wurm
= Craw Wurm damage 1
= Runeclaw Bear damage 1
= Hill Giant damage 0
attack Hill Giant at p1 | Craw Wurm blocks Hill Giant
= life 20 17 20
## Pendant of Prosperity
p0 hand: Pendant of Prosperity
p0 library: Shock; Mountain
p1 library: Island; Forest
p2 library: Swamp; Memnite
p0 cast Pendant of Prosperity -> p2
= p2 board Pendant of Prosperity
to p1 main
to p2 main
p2 activate Pendant of Prosperity -> Swamp
= p0 hand Shock
= p2 hand Memnite
= p1 hand Island
## Archfiend of Despair
p0: Archfiend of Despair; Prodigal Pyromancer
p0 hand: Lava Spike; Shock
p1: 
p2: 
p0 cast Lava Spike -> p1
p0 cast Shock -> p2
to end
to p1 upkeep
= life 20 14 16
---
p0: Archfiend of Despair
p1 hand: Healing Salve
p2 hand: Healing Salve
p0 hand: Healing Salve
p1 cast Healing Salve -> mode 1; p1
p2 cast Healing Salve -> mode 1; p0
= life 23 20 20
## Steal the Show
p0 hand: Steal the Show
p1 hand: Shock; Memnite; Forest
p1 library: 3 Island; Craw Wurm
p2 hand: Shock
p0 cast Steal the Show -> p1; Shock; Memnite
= p1 hand Forest; Island; Island
= p2 hand Shock
## Wild Dogs
p0: Wild Dogs
p0 life: 15
p1 life: 20
p2 life: 21
start: p2 main
to p0 upkeep
= p2 board Wild Dogs
---
p0: Wild Dogs
p0 life: 15
p1 life: 21
p2 life: 21
start: p2 main
to p0 upkeep
= p0 board Wild Dogs
## Reins of Power
p0: Memnite (tapped)
p0 hand: Reins of Power
p1: Hill Giant (tapped)
p2: Serra Angel (tapped)
p0 cast Reins of Power -> p1
= p0 board Hill Giant
= p1 board Memnite
= Hill Giant untapped
= Memnite has haste
= Serra Angel tapped
to p1 upkeep
= p0 board Memnite
= p1 board Hill Giant
## Frost Titan
p0: Frost Titan
p0 hand: Shock
p1: Hill Giant
p1 hand: Shock
p2 hand: Shock
p2 lands: Mountain
p1 cast Shock -> Frost Titan; yes
= Frost Titan damage 2
p2 cast Shock -> Frost Titan
= Frost Titan damage 2
p0 cast Shock -> Frost Titan
= Frost Titan damage 4
---
p0: Frost Titan
p1: Hill Giant
p2: 
attack Frost Titan at p2 -> Hill Giant
= Hill Giant tapped
to p1 main
= Hill Giant tapped
to p2 main
to p0 main
to p1 main
= Hill Giant untapped
## Courageous Resolve
p0: Memnite
p0 hand: Courageous Resolve
p1 hand: Shock
p2 hand: Shock
p0 cast Courageous Resolve -> Memnite
= p1 cast Shock targets p0; p1; p2
= p2 cast Shock targets p0; p1; p2
---
p0: Memnite
p0 life: 5
p0 hand: Courageous Resolve; Shock
p1 hand: Lightning Bolt; Lightning Bolt
p2:
p0 cast Courageous Resolve -> none
p1 cast Lightning Bolt -> p0
p1 cast Lightning Bolt -> p0
p0 cast Shock -> p2
= life 5 20 18
## Arcane Artisan
p0: Arcane Artisan
p0 hand: Murder
p1 hand: Hill Giant
p2: 
p0 activate Arcane Artisan -> p1; Hill Giant
= p1 board Hill Giant
= p1 exile Hill Giant
p0 cast Murder -> Arcane Artisan
= p1 board Hill Giant
to end
= p1 board none
## Rankle's Prank
p0: 3 Memnite
p0 hand: Rankle's Prank
p1: Hill Giant
p2: Hill Giant; Craw Wurm; Memnite
p2 hand: Shock
p0 cast Rankle's Prank -> mode 1; mode 2; mode 3; Memnite; Memnite; Hill Giant; Craw Wurm
= life 16 16 16
= p0 board Memnite
= p1 board none
= p2 board Memnite
= p2 hand none
## Ravenous Rotbelly
p0: 3 Walking Corpse
p0 hand: Ravenous Rotbelly
p1: Hill Giant; Memnite; Craw Wurm
p2: Serra Angel
p0 cast Ravenous Rotbelly -> yes; Walking Corpse; Walking Corpse; Hill Giant; Memnite
= p1 board Craw Wurm
= p2 board none
= p0 board Ravenous Rotbelly; Walking Corpse
## Ranger-Captain of Eos
p0: Ranger-Captain of Eos
p1 hand: Shock
p2 hand: Shock; Raise the Alarm
p0 hand: Shock
p0 activate Ranger-Captain of Eos
= p1 cant cast Shock
= p2 cant cast Raise the Alarm
= p0 can cast Shock
to p1 main
= p2 can cast Shock
## Arcum Dagsson
p0: Arcum Dagsson
p1: Ornithopter; Memnite
p1 library: Sol Ring; Forest
p2: 
p0 activate Arcum Dagsson -> Memnite; Sol Ring
= p1 board Ornithopter; Sol Ring
= p1 graveyard Memnite
= p0 board Arcum Dagsson
## Sphinx of Clear Skies
p0: Sphinx of Clear Skies
p0 library: Shock; Hill Giant; Memnite; Craw Wurm; Ornithopter; Serra Angel
p1:
p2:
attack Sphinx of Clear Skies at p2 -> p1; Shock; Hill Giant
= p0 hand Hill Giant; Shock
= p0 graveyard Craw Wurm; Memnite; Ornithopter
= p0 top Serra Angel
## Beza, the Bounding Spring
p0 hand: Beza, the Bounding Spring
p0 life: 10
p1: 
p2: 
p0 cast Beza, the Bounding Spring
= life 14 20 20
= p0 board Beza, the Bounding Spring
---
p0 hand: Beza, the Bounding Spring
p1: Memnite; Ornithopter
p2 lands: 21 Forest
p2 hand: Shock
p0 cast Beza, the Bounding Spring
= life 20 20 20
= p0 count Treasure 1
= p0 count Fish 2
= p0 hand Wastes
## Tunnel Ignus
p0: Tunnel Ignus
p1 hand: Forest; Rampant Growth
p1 library: Island
p2: 
start: p1 main
p1 play Forest
= life 20 20 20
p1 cast Rampant Growth -> Island
= life 20 17 20
---
p0: Tunnel Ignus
p1 hand: Forest
p2 hand: Wastes; Forest
start: p1 main
p1 play Forest
to p2 main
p2 play Forest
= life 20 20 20
## Unification
p0 hand: Unification
p1: Hill Giant (tapped)
p2:
p0 cast Unification -> Hill Giant
= p1 board none
= p1 hand Wastes; Wastes
= p1 library 19
= p2 hand none
## Sivvi's Ruse
p0: Memnite
p0 lands: Plains
p0 hand: Sivvi's Ruse; Shock
p1 lands: Forest
p2 lands: Mountain
= p0 can cast Sivvi's Ruse
---
p0 lands: Plains; Mountain
p0 hand: Sivvi's Ruse
p1 lands: Forest
p2 lands: Forest
= p0 cant cast Sivvi's Ruse
## Brainstealer Dragon
p0: Brainstealer Dragon
p0 hand: Murder
p1 library: Hill Giant
p2 library: Forest
to end
= p1 exile Hill Giant
= p2 exile Forest
to p1 main
= p1 cant cast Hill Giant
to p2 main
to p0 main
p0 cast Murder -> Brainstealer Dragon
p0 play Forest
p0 cast Hill Giant
= p0 board Hill Giant
= life 20 20 20
---
p0: Brainstealer Dragon
p1 library: Hill Giant
p2:
to end
to p0 main
p0 cast Hill Giant
= life 20 16 20
## Aether Revolt
p0: Aether Revolt; Memnite; Prodigal Pyromancer
p0 hand: Shock; Unsummon; Lightning Bolt
p1: Hill Giant
p2: Craw Wurm
p0 cast Shock -> p1
= life 20 18 20
p0 cast Unsummon -> Memnite
p0 activate Prodigal Pyromancer -> p2
= life 20 18 17
p0 cast Lightning Bolt -> Craw Wurm
= p2 board none
---
p0: Aether Revolt; Memnite
p0 hand: Shock
p1: Ornithopter
p1 hand: Unsummon
p2:
p1 cast Unsummon -> Ornithopter
p0 cast Shock -> p2
= life 20 20 18
## Invasion of Gobakhan
p0 hand: Invasion of Gobakhan
p1 hand: Hill Giant; Shock
p1 lands: 5 Mountain
p2: 
p0 cast Invasion of Gobakhan -> p2; p1; Hill Giant
= p1 exile Hill Giant
to p1 main
= p1 cant cast Hill Giant
---
p0 hand: Invasion of Gobakhan
p1 hand: Hill Giant; Shock
p1 lands: 6 Mountain
p2:
p0 cast Invasion of Gobakhan -> p2; p1; Hill Giant
to p1 main
p1 cast Hill Giant
= p1 board Hill Giant
= p1 cant cast Shock
## Sangromancer
p0: Sangromancer; Memnite
p0 hand: Shock; Shock; Shock
p1: Runeclaw Bear
p1 hand: Shock
p2: Llanowar Elves
p2 hand: Mind Rot
p0 cast Shock -> Runeclaw Bear; yes
p0 cast Shock -> Llanowar Elves; yes
= life 26 20 20
p0 cast Shock -> Memnite
= life 26 20 20
to p1 main
to p2 main
p2 cast Mind Rot -> p1; Wastes; Shock; yes; yes
= p1 hand none
= life 32 20 20
## Knowledge Pool
p0 hand: Knowledge Pool; Shock
p0 library: Memnite; 2 Wastes
p1 library: Hill Giant; 2 Wastes
p2 library: Serra Angel; 2 Wastes
p0 cast Knowledge Pool
= p1 exile Hill Giant; Wastes; Wastes
p0 cast Shock -> p1; Serra Angel
= p0 board Knowledge Pool; Serra Angel
= p0 exile Memnite; Shock; Wastes; Wastes
= life 20 20 20
## Ob Nixilis of the Black Oath
p0: Ob Nixilis of the Black Oath (loyalty 3)
p1: 
p2: 
p0 activate Ob Nixilis of the Black Oath #1
= life 22 19 19
## Diminishing Returns
p0 hand: Diminishing Returns; Shock
p0 library: 40 Wastes
p1 hand: Hill Giant
p1 graveyard: Memnite
p2:
p0 cast Diminishing Returns -> 7; 3; 0
= p0 library 44
= p1 library 19
= p1 exile none
= p1 graveyard none
= p2 library 20
= p2 hand none
## Compelling Deterrence
p0: Walking Corpse
p0 hand: Compelling Deterrence
p1: Hill Giant
p1 hand: Shock
p2: Memnite; Control Magic (on Memnite)
p2 hand: Forest
p0 cast Compelling Deterrence -> Hill Giant; Shock
= p1 hand Hill Giant
= p2 hand Forest
---
p0: Walking Corpse
p0 hand: Compelling Deterrence
p1: Hill Giant
p1 hand: Shock
p2 hand: Threaten
p2: 
start: p2 main
p2 cast Threaten -> Hill Giant
p0 cast Compelling Deterrence -> Hill Giant; Shock
= p1 hand Hill Giant
## Angrath, Minotaur Pirate
p0: Angrath, Minotaur Pirate (loyalty 11)
p1: Hill Giant; Memnite; Jace Beleren (loyalty 3)
p2: Memnite; Serra Angel
p0 activate Angrath, Minotaur Pirate #1 -> Jace Beleren
= Jace Beleren loyalty 2
= p1 board Hill Giant; Jace Beleren
= Hill Giant damage 1
= p2 board Memnite; Serra Angel
---
p0: Angrath, Minotaur Pirate (loyalty 11)
p1: Hill Giant; Memnite
p2: Memnite; Serra Angel
p0 activate Angrath, Minotaur Pirate #2 -> p2
= life 20 20 15
= p2 board none
= p1 board Hill Giant; Memnite
## Bident of Thassa
p0: Bident of Thassa
p1: Hill Giant
p2: Craw Wurm
start: p1 main
p0 activate Bident of Thassa
to p1 main2 -> p0
= Hill Giant tapped
## Deafening Silence
p0: Deafening Silence
p0 hand: Shock; Shock; Memnite
p1 hand: Shock; Shock
p2: 
p0 cast Shock -> p1
= p0 cant cast Shock
= p0 can cast Memnite
p1 cast Shock -> p2
= p1 cant cast Shock
to p1 main
= p0 can cast Shock
## Turnabout
p0 hand: Turnabout
p1: Hill Giant; Memnite (tapped); Sol Ring
p2: Serra Angel
p0 cast Turnabout -> p1; Creature; Tap
= Hill Giant tapped
= Sol Ring untapped
= Serra Angel untapped
## Visions of Dread
p0 hand: Visions of Dread
p1 graveyard: Hill Giant; Memnite; Shock
p2 graveyard: Craw Wurm
p0 cast Visions of Dread -> p1; Memnite
= p0 board Memnite
= p1 graveyard Hill Giant; Shock
## Gix, Yawgmoth Praetor
p0: Gix, Yawgmoth Praetor; Hill Giant
p1: Memnite
p2: Runeclaw Bear
start: p1 main
attack Memnite at p2 -> yes
= life 20 19 19
= p1 hand Wastes
---
p0: Gix, Yawgmoth Praetor
p1: Memnite
p2: 
start: p1 main
attack Memnite at p0
= life 19 20 20
= unasked Pay
## Vaan, Street Thief
p0: Vaan, Street Thief
p1:
p2 library: Hill Giant
attack Vaan, Street Thief at p2 -> Hill Giant
= p0 board has Hill Giant
= Vaan, Street Thief +1/+1 1
= p1 library 20
---
p0: Vaan, Street Thief
p1:
p2 library: Hill Giant
attack Vaan, Street Thief at p2 -> none
= p0 count Treasure 1
= p2 exile Hill Giant
= p0 cant cast Hill Giant
## Fast Forward
p0: Memnite; Hill Giant
p0 hand: Fast Forward
p1: Craw Wurm
p2: Memnite (tapped)
attack Memnite at p1; Hill Giant at p2
= life 20 19 17
p0 cast Fast Forward
to p1 main2
= life 20 19 11
## Heartfire Hero
p0: Heartfire Hero
p0 hand: Giant Growth; Shock; Shock
p1: 
p2: 
p0 cast Giant Growth -> Heartfire Hero
= Heartfire Hero 5/5
p0 cast Shock -> Heartfire Hero
= Heartfire Hero 5/5
to p1 main
p0 cast Shock -> Heartfire Hero
= Heartfire Hero 3/3
## Elephant-Mandrill
p0 hand: Elephant-Mandrill
p1: Sol Ring
p2: Memnite
p0 cast Elephant-Mandrill
= p0 count Food 1
= p1 count Food 1
= p2 count Food 1
to combat
= Elephant-Mandrill 7/6
## Ice Floe
p0: Ice Floe
p1: Hill Giant
p2: Runeclaw Bear
start: p1 main
attack Hill Giant at p2 ...
= p0 cant activate Ice Floe
---
p0: Ice Floe
p0 hand: Boomerang
p1: Hill Giant
p2:
start: p1 main
attack Hill Giant at p0 ...
p0 activate Ice Floe -> Hill Giant
to p2 main
to p0 main -> Ice Floe
= Ice Floe tapped
to p1 main
= Hill Giant tapped
p0 cast Boomerang -> Ice Floe
to p2 main
to p0 main
to p1 main
= Hill Giant untapped
## Zulaport Cutthroat
p0: Zulaport Cutthroat; Memnite
p0 hand: Pyroclasm
p1: Runeclaw Bear
p2: 
p0 cast Pyroclasm
= life 22 18 18
## The Eternal Wanderer
p0: The Eternal Wanderer (loyalty 5); Hill Giant; Memnite
p1: Craw Wurm; Runeclaw Bear
p2: Serra Angel; Ornithopter
p0 activate The Eternal Wanderer #3 -> Memnite; Runeclaw Bear; Serra Angel
= p0 board Memnite; The Eternal Wanderer
= p1 board Runeclaw Bear
= p2 board Serra Angel
---
p0: The Eternal Wanderer (loyalty 5)
p1: Craw Wurm
p2: 
p0 activate The Eternal Wanderer #1 -> Craw Wurm
to end
= p1 board none
to p1 main
= p1 board none
to p1 end
= p1 board Craw Wurm
## Rite of the Raging Storm
p0: Rite of the Raging Storm
p1: 
p2: 
to p1 main
= p1 board Lightning Rager
= Lightning Rager has haste
attack Lightning Rager at p2
= life 20 20 15
to p1 end
to p2 main
= p1 board none
= p2 board Lightning Rager
= p2 can attack Lightning Rager
## Xyris, the Writhing Storm
p0: Xyris, the Writhing Storm
p1:
p2:
attack Xyris, the Writhing Storm at p1
= p0 hand Wastes; Wastes; Wastes
= p1 hand Wastes; Wastes; Wastes
= p2 hand none
= p0 board Snake; Snake; Snake; Xyris, the Writhing Storm
to p1 main
= p0 board Snake; Snake; Snake; Xyris, the Writhing Storm
## Riveteers Charm
p0 hand: Riveteers Charm
p1: Hill Giant; Serra Angel; Jace Beleren (loyalty 3)
p2: Craw Wurm
p0 cast Riveteers Charm -> mode 1; p1
= p1 board Hill Giant; Jace Beleren
= p2 board Craw Wurm
---
p0 hand: Riveteers Charm
p0 library: Shock; Memnite; Forest
p1:
p2:
start: p1 main
p0 cast Riveteers Charm -> mode 2
to p2 main
p0 cast Shock -> p1
to p0 main
p0 cast Memnite
to p1 main
= life 20 18 20
= p0 exile Forest
to p2 main
to p0 main
= p0 cant play Forest
## Ori, Plate Stacker
p0: Sol Ring
p0 hand: Ori, Plate Stacker
p1: Darksteel Ingot; Memnite
p2: Glorious Anthem; Hill Giant
p0 cast Ori, Plate Stacker
= p0 board Ori, Plate Stacker; Sol Ring
= p1 board Darksteel Ingot
= p2 board Hill Giant
= life 22 20 20
## Wilt-Leaf Liege
p0 hand: Mind Rot
p1 hand: Wilt-Leaf Liege; Shock
p2: 
p0 cast Mind Rot -> p1
= p1 board Wilt-Leaf Liege
## Heart-Shaped Herb
p0: Heart-Shaped Herb
p1 hand: Shock
p2: Prodigal Pyromancer
p0 hand: Shock
p1 cast Shock -> p0
= life 19 20 20
p2 activate Prodigal Pyromancer -> p0
= life 19 20 20
p0 cast Shock -> p0
= life 17 20 20
---
p0: Heart-Shaped Herb; Memnite
p1:
p2:
p0 activate Heart-Shaped Herb -> yes
= Memnite +1/+1 3
to end
= p0 hand Wastes
## Tezzeret, Master of Metal
p0: Tezzeret, Master of Metal (loyalty 8); Sol Ring
p1: Hill Giant; Memnite; Jace Beleren (loyalty 3)
p2: Serra Angel
p0 activate Tezzeret, Master of Metal #3 -> p1
= p0 board Hill Giant; Memnite; Sol Ring
= p1 board Jace Beleren
---
p0: Tezzeret, Master of Metal (loyalty 8); 2 Sol Ring
p1: 
p2: Sol Ring
p0 activate Tezzeret, Master of Metal #2 -> p2
= life 20 20 18
## Illicit Auction
p0 hand: Illicit Auction
p1: Hill Giant
p2:
p0 cast Illicit Auction -> Hill Giant; 1:2; 2:2; 0:0; 1:0
= p2 board Hill Giant
= life 20 20 16
## Megatron, Tyrant
p0: Megatron, Tyrant
p1 hand: Shock
p2 hand: Shock
attack Megatron, Tyrant at p1 ...
= p1 cant cast Shock
= p2 cant cast Shock
to main2 -> no
= life 20 13 20
= p2 can cast Shock
## Hidetsugu and Kairi
p0: Hidetsugu and Kairi
p0 hand: Murder
p0 library: Hill Giant
p1: 
p2: 
p0 cast Murder -> Hidetsugu and Kairi; p2
= life 20 20 16
= p0 exile Hill Giant
## Quest for Ancient Secrets
p0: Quest for Ancient Secrets (quest 5)
p1 graveyard: 3 Shock
p2 graveyard: Shock
p0 activate Quest for Ancient Secrets -> p1
= p1 graveyard none
= p1 library 23
= p2 graveyard Shock
## Bamboozle
p0 hand: Bamboozle
p1 library: Shock; Memnite; Forest; Hill Giant; Craw Wurm
p2: 
p0 cast Bamboozle -> p1; Shock; Memnite; Hill Giant
= p1 graveyard Memnite; Shock
= p1 top Hill Giant
= p1 library 23
## Mind Flayer
p0 hand: Mind Flayer; Murder
p1: Hill Giant
p2:
p0 cast Mind Flayer -> Hill Giant
= p0 board Hill Giant; Mind Flayer
p0 cast Murder -> Mind Flayer
= p1 board Hill Giant
---
p0 hand: Mind Flayer
p1: Hill Giant
p2 hand: Control Magic
p0 cast Mind Flayer -> Hill Giant
to p1 main
to p2 main
p2 cast Control Magic -> Mind Flayer
= p1 board Hill Giant
= p2 board Control Magic; Mind Flayer
---
p0 hand: Mind Flayer; Murder
p1: Hill Giant
p2:
p0 cast Mind Flayer ...
next -> Hill Giant
p0 cast Murder -> Mind Flayer
= p1 board Hill Giant
---
p0 hand: Mind Flayer
p0 life: 2
p1: Hill Giant
p1 hand: Shock
p2:
p0 cast Mind Flayer -> Hill Giant
p1 cast Shock -> p0
= life 0 20 20
= p1 board Hill Giant
---
p0 hand: Mind Flayer
p1: Hill Giant
p1 life: 2
p1 hand: Memnite
p2 hand: Shock
p0 cast Mind Flayer -> Hill Giant
p2 cast Shock -> p1
= life 20 0 20
= p0 board Mind Flayer
## Roil Elemental
p0: Roil Elemental
p0 hand: Forest; Boomerang
p1: Hill Giant
p2: Serra Angel
p0 play Forest -> Serra Angel; yes
= p0 board Roil Elemental; Serra Angel
p0 cast Boomerang -> Roil Elemental
= p2 board Serra Angel
## Tishana's Tidebinder
p0 hand: Tishana's Tidebinder; Murder
p1: Prodigal Pyromancer
p2:
p1 activate Prodigal Pyromancer -> p2 ...
p0 cast Tishana's Tidebinder -> Ability
= life 20 20 20
to p1 main
= p1 cant activate Prodigal Pyromancer
p0 cast Murder -> Tishana's Tidebinder
= p1 can activate Prodigal Pyromancer
## Kitesail Larcenist
p0: Memnite
p0 hand: Kitesail Larcenist; Murder
p1: Serra Angel
p2: Sol Ring; Hill Giant
p0 cast Kitesail Larcenist -> Memnite; Serra Angel; Hill Giant
= Memnite is Treasure
= Memnite isnt Creature
= Serra Angel is Treasure
= Hill Giant isnt Creature
= Sol Ring isnt Treasure
= p1 can activate Serra Angel
p0 cast Murder -> Kitesail Larcenist
= Serra Angel 4/4
= Serra Angel has flying
= Hill Giant isnt Treasure
= Memnite 1/1
---
p0 hand: Kitesail Larcenist
p0 life: 2
p1: Serra Angel
p1 hand: Shock
p2:
p0 cast Kitesail Larcenist -> Serra Angel
= Serra Angel isnt Creature
p1 cast Shock -> p0
= Serra Angel 4/4
## Opportunistic Dragon
p0 hand: Opportunistic Dragon; Murder
p1: Sol Ring; Hill Giant
p2: Elite Vanguard
p0 cast Opportunistic Dragon -> Elite Vanguard
= p0 board Elite Vanguard; Opportunistic Dragon
to p1 main
to p2 main
to p0 main
= p0 cant attack Elite Vanguard
p0 cast Murder -> Opportunistic Dragon
= p2 board Elite Vanguard
---
p0 hand: Opportunistic Dragon
p1: Sol Ring
p2 hand: Control Magic
p0 cast Opportunistic Dragon -> Sol Ring
= p0 cant activate Sol Ring
to p1 main
to p2 main
p2 cast Control Magic -> Opportunistic Dragon
= p0 board Sol Ring
= p2 board Control Magic; Opportunistic Dragon
## The Akroan War
p0 hand: The Akroan War
p1: Hill Giant; Craw Wurm
p2: Serra Angel
p0 cast The Akroan War -> Hill Giant
= p0 board Hill Giant; The Akroan War
to p1 main
to p2 main
to p0 main
to p1 main2 -> p2
= life 20 20 14
to p2 main2 -> p1
= life 20 16 14
to p0 main
= p1 graveyard Craw Wurm
= p1 board Hill Giant
= p2 board Serra Angel
---
p0 hand: The Akroan War; Disenchant
p1: Hill Giant; Craw Wurm
p2:
p0 cast The Akroan War -> Hill Giant
p0 cast Disenchant -> The Akroan War
= p1 board Craw Wurm; Hill Giant
## The Horus Heresy
p0 hand: The Horus Heresy; Disenchant
p1: Hill Giant; Isamaru, Hound of Konda
p2: Serra Angel
p0 cast The Horus Heresy -> Hill Giant; Serra Angel
= p0 board Hill Giant; Serra Angel; The Horus Heresy
to p1 main
to p2 main
to p0 main
= p0 hand Disenchant; Wastes; Wastes; Wastes
p0 cast Disenchant -> The Horus Heresy
= p0 board none
= p1 board Hill Giant; Isamaru, Hound of Konda
= p2 board Serra Angel
## Vedalken Shackles
p0: Vedalken Shackles
p1: Hill Giant; Craw Wurm
p2: Runeclaw Bear
= p0 activate Vedalken Shackles targets Hill Giant; Runeclaw Bear
p0 activate Vedalken Shackles -> Hill Giant
= p0 board Hill Giant; Vedalken Shackles
to p1 main
to p2 main
to p0 upkeep -> Vedalken Shackles
= p0 board Hill Giant; Vedalken Shackles
to p1 main
to p2 main
to p0 upkeep -> none
= p1 board Craw Wurm; Hill Giant
---
p0: Vedalken Shackles
p1: Hill Giant
p1 hand: Smash to Smithereens
p2:
p0 activate Vedalken Shackles -> Hill Giant
p1 cast Smash to Smithereens -> Vedalken Shackles
= p1 board Hill Giant
---
p0: Vedalken Shackles
p1: Hill Giant
p2 hand: Steal Artifact
p0 activate Vedalken Shackles -> Hill Giant
to p1 main
to p2 main
p2 cast Steal Artifact -> Vedalken Shackles
= p0 board Hill Giant
to p0 main
to p1 main
to p2 main -> none
= p1 board Hill Giant
## Helm of Possession
p0: Helm of Possession; Memnite
p1: Hill Giant
p2 hand: Steal Artifact
p0 activate Helm of Possession -> Hill Giant
= p0 board Helm of Possession; Hill Giant
to p1 main
to p2 main
p2 cast Steal Artifact -> Helm of Possession
= p1 board Hill Giant
## Willow Satyr
p0: Willow Satyr
p0 hand: Murder
p1: Isamaru, Hound of Konda; Memnite
p2:
p0 activate Willow Satyr -> Isamaru, Hound of Konda
= p0 board Isamaru, Hound of Konda; Willow Satyr
p0 cast Murder -> Willow Satyr
= p1 board Isamaru, Hound of Konda; Memnite
## Callous Oppressor
p0 hand: Callous Oppressor
p1: Hill Giant
p2: Serra Angel
p0 cast Callous Oppressor -> p2; Angel
to p1 main
to p2 main
to p0 main
p0 activate Callous Oppressor -> Hill Giant
= p0 board Callous Oppressor; Hill Giant
= p2 board Serra Angel
## Immovable Rod
p0: Immovable Rod
p0 hand: Disenchant
p1: Serra Angel
p2:
p0 activate Immovable Rod -> Serra Angel
= Serra Angel lacks flying
to p1 main
= p1 cant attack Serra Angel
p0 cast Disenchant -> Immovable Rod
= p1 can attack Serra Angel
= Serra Angel has flying
## Old Man of the Sea
p0: Old Man of the Sea
p0 hand: Giant Growth
p1: Runeclaw Bear; Hill Giant
p2:
= p0 activate Old Man of the Sea targets Old Man of the Sea; Runeclaw Bear
p0 activate Old Man of the Sea -> Runeclaw Bear
= p0 board Old Man of the Sea; Runeclaw Bear
p0 cast Giant Growth -> Runeclaw Bear
= p1 board Hill Giant; Runeclaw Bear
to p1 main
= p1 board Hill Giant; Runeclaw Bear
---
p0: Old Man of the Sea
p0 hand: Murder
p1: Runeclaw Bear
p2:
p0 activate Old Man of the Sea -> Runeclaw Bear
p0 cast Murder -> Old Man of the Sea
= p1 board Runeclaw Bear
## Rootwater Matriarch
p0: Rootwater Matriarch
p0 hand: Disenchant
p1: Hill Giant; Pacifism (on Hill Giant); Memnite
p2:
p0 activate Rootwater Matriarch -> Hill Giant
= p0 board Hill Giant; Rootwater Matriarch
p0 cast Disenchant -> Pacifism
= p1 board Hill Giant; Memnite
---
p0: Rootwater Matriarch
p1: Hill Giant; Pacifism (on Hill Giant); Memnite
p2:
p0 activate Rootwater Matriarch -> Memnite
= p0 board Rootwater Matriarch
## Seasinger
p0: Seasinger
p1: Hill Giant
p2: Memnite
p2 lands: Forest
p0 hand: Boomerang
= p0 activate Seasinger targets Hill Giant; Seasinger
p0 activate Seasinger -> Hill Giant
= p0 board Hill Giant; Seasinger
p0 cast Boomerang -> Seasinger
= p1 board Hill Giant
## Shield Broker
p0 hand: Shield Broker; Murder
p1: Hill Giant
p2:
p0 cast Shield Broker -> Hill Giant
= p0 board Hill Giant; Shield Broker
p0 cast Murder -> Shield Broker
= p0 board Hill Giant
---
p0 hand: Shield Broker; Boomerang
p1: Hill Giant
p1 lands: 4 Mountain
p2:
p0 cast Shield Broker -> Hill Giant
p0 cast Boomerang -> Hill Giant
to p1 main
p1 cast Hill Giant
= p1 board Hill Giant
## Garland, Royal Kidnapper
p0 hand: Garland, Royal Kidnapper
p1: Hill Giant
p2: Serra Angel
p0 cast Garland, Royal Kidnapper -> p1; Hill Giant
= p0 board Garland, Royal Kidnapper; Hill Giant
= Hill Giant 5/5
to p1 main
to p2 main
attack Serra Angel at p1 -> Serra Angel
= p1 board Hill Giant
= p0 board Garland, Royal Kidnapper; Serra Angel
= Hill Giant 3/3
## Vislor Turlough
p0 hand: Vislor Turlough
p1:
p2 hand: Threaten
p0 cast Vislor Turlough -> yes; p1
= p1 board Vislor Turlough
to p1 main2
= life 20 20 18
to p2 main
p2 cast Threaten -> Vislor Turlough
to p0 main
= p1 board Vislor Turlough
## Promise of Loyalty
p0: Memnite; Ornithopter
p0 hand: Promise of Loyalty
p1: Hill Giant; Runeclaw Bear
p2: Serra Angel; Craw Wurm
p0 cast Promise of Loyalty -> Memnite; Hill Giant; Craw Wurm
= p0 board Memnite
= p1 board Hill Giant
= p2 board Craw Wurm
to p1 main
attack Hill Giant at p2
= life 20 20 17
## Grasp of Fate
p0: Memnite
p0 hand: Grasp of Fate; Disenchant
p1: Hill Giant; Sol Ring
p2: Serra Angel
p0 cast Grasp of Fate -> Sol Ring; Serra Angel
= p1 board Hill Giant
= p2 board none
p0 cast Disenchant -> Grasp of Fate
= p1 board Hill Giant; Sol Ring
= p2 board Serra Angel
---
p0 hand: Grasp of Fate; Disenchant
p1: Hill Giant
p2: Serra Angel
p0 cast Grasp of Fate ...
next -> Hill Giant; Serra Angel
p0 cast Disenchant -> Grasp of Fate
= p1 board Hill Giant
= p2 board Serra Angel
---
p0 hand: Grasp of Fate
p0 life: 2
p1: Hill Giant
p1 hand: Shock
p2: Serra Angel
p0 cast Grasp of Fate -> Hill Giant; Serra Angel
p1 cast Shock -> p0
= life 0 20 20
to p1 main
= p1 board Hill Giant
= p2 board Serra Angel
---
p0 hand: Grasp of Fate
p1: Hill Giant
p1 life: 2
p2: Serra Angel; Prodigal Pyromancer
p2 hand: Disenchant; Shock
p0 cast Grasp of Fate -> Hill Giant; Serra Angel
p2 cast Shock -> p1
= life 20 0 20
p2 cast Disenchant -> Grasp of Fate
= p2 board Prodigal Pyromancer; Serra Angel
## Lagrella, the Magpie
p0: Memnite
p0 hand: Lagrella, the Magpie; Murder
p1: Hill Giant
p2: Serra Angel
p0 cast Lagrella, the Magpie -> Memnite; Hill Giant
= p0 board Lagrella, the Magpie
= p1 board none
= p2 board Serra Angel
p0 cast Murder -> Lagrella, the Magpie
= Memnite +1/+1 2
= Hill Giant +1/+1 0
= p1 board Hill Giant
## Abdel Adrian, Gorion's Ward
p0: Memnite; Sol Ring
p0 hand: Abdel Adrian, Gorion's Ward; Murder
p1: Hill Giant
p2:
p0 cast Abdel Adrian, Gorion's Ward -> Memnite; Sol Ring
= p0 count Soldier 2
= p0 exile Memnite; Sol Ring
p0 cast Murder -> Abdel Adrian, Gorion's Ward
= p0 count Memnite 1
= p0 exile none
## Yannik, Scavenging Sentinel
p0: Hill Giant; Memnite
p0 hand: Yannik, Scavenging Sentinel; Murder
p1:
p2:
p0 cast Yannik, Scavenging Sentinel -> p0; Hill Giant; Memnite; no
= Memnite +1/+1 3
p0 cast Murder -> Yannik, Scavenging Sentinel
= p0 board Hill Giant; Memnite
## Colossal Whale
p0: Colossal Whale
p0 hand: Boomerang
p1: Hill Giant
p2: Serra Angel; Memnite
p2 lands: Forest
attack Colossal Whale at p2 -> Serra Angel; yes
= p2 board Memnite
= p2 exile Serra Angel
p0 cast Boomerang -> Colossal Whale
= p2 board Memnite; Serra Angel
## Aligned Hedron Network
p0: Craw Wurm; Memnite
p0 hand: Aligned Hedron Network; Disenchant
p1: Craw Wurm
p2: Serra Angel
p0 cast Aligned Hedron Network
= p0 board Aligned Hedron Network; Memnite
= p1 board none
= p2 board Serra Angel
p0 cast Disenchant -> Aligned Hedron Network
= p0 board Craw Wurm; Memnite
= p1 board Craw Wurm
## Deputy of Detention
p0: Memnite
p0 hand: Deputy of Detention; Murder
p1: 2 Memnite; Hill Giant
p2: Memnite
p0 cast Deputy of Detention -> 0:Memnite
## Out of Time
p0: Hill Giant (tapped)
p0 hand: Out of Time; Disenchant
p1: Memnite
p2: Serra Angel (tapped)
p0 cast Out of Time
= p0 board Out of Time
= p1 board none
= p2 board none
= Out of Time time 3
to p1 main
= p1 board none
p0 cast Disenchant -> Out of Time
= p1 board Memnite
= p2 board Serra Angel
= p0 board Hill Giant
= Serra Angel untapped
## Temporary Lockdown
p0: Memnite
p0 hand: Temporary Lockdown; Disenchant
p1: Sol Ring; Hill Giant
p2: Runeclaw Bear
p0 cast Temporary Lockdown
= p0 board Temporary Lockdown
= p1 board Hill Giant
= p2 board none
p0 cast Disenchant -> Temporary Lockdown
= p0 board Memnite
= p1 board Hill Giant; Sol Ring
= p2 board Runeclaw Bear
## Bishop of Binding
p0: Vampire Interloper
p0 hand: Bishop of Binding
p1: Hill Giant
p2:
p0 cast Bishop of Binding -> Hill Giant
to p1 main
to p2 main
to p0 main
attack Bishop of Binding at p2 -> Vampire Interloper
= Vampire Interloper 5/4
## Foreboding Steamboat
p0: Memnite; Ornithopter
p0 hand: Foreboding Steamboat; Disenchant
p1: Hill Giant; Craw Wurm; Runeclaw Bear
p2: Serra Angel
p0 cast Foreboding Steamboat -> Hill Giant; Craw Wurm
= p0 board Foreboding Steamboat
= p1 board Runeclaw Bear
= p2 board none
p0 cast Disenchant -> Foreboding Steamboat
= p0 board Memnite; Ornithopter
= p1 board Craw Wurm; Hill Giant; Runeclaw Bear
= p2 board Serra Angel
## Grasping Giant
p0: Grasping Giant
p0 hand: Murder
p1: Hill Giant; Memnite
p2: Runeclaw Bear
attack Grasping Giant at p1 | Hill Giant blocks Grasping Giant
= p1 board Memnite
= life 20 20 20
p0 cast Murder -> Grasping Giant
= p1 board Hill Giant; Memnite
## Hixus, Prison Warden
p0 hand: Hixus, Prison Warden; Murder
p1: Hill Giant
p2:
start: p1 main
attack Hill Giant at p0 ...
p0 cast Hixus, Prison Warden
to main2
= p1 board none
= life 17 20 20
p0 cast Murder -> Hixus, Prison Warden
= p1 board Hill Giant
## Intellect Devourer
p0 hand: Intellect Devourer; Murder
p1 hand: Hill Giant; Shock
p2 hand: Memnite
p0 cast Intellect Devourer -> Hill Giant
= p1 hand Shock
= p2 hand none
p0 cast Hill Giant
= p0 board Hill Giant; Intellect Devourer
p0 cast Murder -> Intellect Devourer
= p2 hand Memnite
= p0 board Hill Giant
= p1 hand Shock
## Trial of a Time Lord
p0 hand: Trial of a Time Lord; Disenchant
p1: Hill Giant
p2: Serra Angel
p0 cast Trial of a Time Lord -> Hill Giant
to p1 main
to p2 main
to p0 main -> Serra Angel
= p2 board none
p0 cast Disenchant -> Trial of a Time Lord
= p1 board Hill Giant
= p2 board Serra Angel
## War Barge
p0: War Barge
p0 hand: Disenchant
p1: Hill Giant
p2: Memnite
p0 activate War Barge -> Hill Giant
p0 cast Disenchant -> War Barge
= p1 graveyard Hill Giant
= p2 board Memnite
---
p0: War Barge
p0 hand: Disenchant
p1: Hill Giant
p2:
p0 activate War Barge -> Hill Giant
to p1 main
p0 cast Disenchant -> War Barge
= p1 board Hill Giant
## Dimensional Breach
p0: Memnite
p0 lands: 14 Plains
p0 hand: Dimensional Breach
p1: Hill Giant
p1 lands: Forest
p2: Serra Angel
p2 lands: none
p0 cast Dimensional Breach
= p0 board none
= p1 board none
= p2 board none
to p1 main -> Hill Giant
= p1 board Hill Giant
to p2 main
= p2 board Serra Angel
to p0 main -> Memnite
= p0 board Memnite
to p1 main
to p2 main
= p2 board Serra Angel
## Dread Wight
p0: Dread Wight
p1: Wall of Stone
p2:
attack Dread Wight at p1 | Wall of Stone blocks Dread Wight
= Wall of Stone tapped
= Wall of Stone paralyzation 1
to p1 main
= Wall of Stone tapped
p1 activate Wall of Stone
= Wall of Stone paralyzation 0
to p2 main
to p0 main
to p1 main
= Wall of Stone untapped
## Quicksilver Fountain
p0: Quicksilver Fountain
p0 lands: none
p1 lands: Forest; Plains
p2 lands: Mountain
start: p0 main
to p1 main -> Forest
= Forest is Island
= Forest isnt Forest
= Plains isnt Island
to p2 main
= Mountain is Island
to p0 main
to p1 main
= Plains is Island
to p1 end
= Forest isnt Island
= Mountain isnt Island
## Mathas, Fiend Seeker
p0: Mathas, Fiend Seeker
p1: Hill Giant
p1 hand: Murder
p2:
to p0 end -> Hill Giant
to p1 main
p1 cast Murder -> Hill Giant
= life 22 20 22
= p0 hand Wastes
= p2 hand Wastes
## Immortal Obligation
p0 hand: Immortal Obligation
p0: Jace Beleren (loyalty 3)
p1 graveyard: Hill Giant
p2:
p0 cast Immortal Obligation -> Hill Giant
= p1 board Hill Giant
to p1 main2
= life 20 20 17
## Aven Mimeomancer
p0: Aven Mimeomancer
p0 hand: Murder
p1: Craw Wurm
p2:
start: p2 main
to p0 main -> Craw Wurm; yes
= Craw Wurm 3/1
= Craw Wurm has flying
p0 cast Murder -> Aven Mimeomancer
= Craw Wurm 3/1
## Braided Net
p0 hand: Braided Net
p1: Prodigal Pyromancer; Llanowar Elves
p2:
p0 cast Braided Net
p0 activate Braided Net -> Llanowar Elves
= Llanowar Elves tapped
= Braided Net net 2
## Thief of Sanity
p0: Thief of Sanity
p0 hand: Murder
p1:
p2 library: Hill Giant; Shock; Memnite
attack Thief of Sanity at p2 -> Hill Giant
= p2 graveyard Memnite; Shock
p0 cast Murder -> Thief of Sanity
p0 cast Hill Giant
= p0 board Hill Giant
---
p0: Thief of Sanity
p0 hand: Shock; Shock
p1:
p2 library: Hill Giant; Shock; Memnite
p2 life: 4
attack Thief of Sanity at p2 -> Hill Giant
= p0 can cast Hill Giant
p0 cast Shock -> p2
= p0 cant cast Hill Giant
## Court of Locthwain
p0: Court of Locthwain
p0 lands: 4 Swamp
p0 hand: Prodigal Pyromancer
p1 library: Hill Giant
p2:
start: p2 main
to p0 main -> p1
= p1 exile Hill Giant
p0 cast Hill Giant
= p0 board Court of Locthwain; Hill Giant
## Psychic Intrusion
p0 hand: Psychic Intrusion
p1 hand: Shock; Forest
p1 graveyard: Hill Giant
p2 hand: Memnite
p0 cast Psychic Intrusion -> p1; Hill Giant
= p1 hand Forest; Shock
= p1 exile Hill Giant
p0 cast Hill Giant
= p0 board Hill Giant
## Outrageous Robbery
p0 hand: Outrageous Robbery
p1 library: Forest; Hill Giant; Memnite
p2:
p0 cast Outrageous Robbery -> 2; p1
= p1 top Memnite
p0 play Forest
to p1 main
to p2 main
to p0 main
p0 cast Hill Giant
= p0 board Hill Giant
## Valakut Exploration
p0: Valakut Exploration
p0 hand: Forest
p0 library: Shock
p1:
p2:
p0 play Forest
= p0 exile Shock
to end
= p0 graveyard Shock
= life 20 19 19
## Arvinox, the Mind Flail
p0: Arvinox, the Mind Flail
p1:
p2:
= Arvinox, the Mind Flail isnt Creature
to p0 end
to p1 main
to p2 main
to p0 main
p0 play Wastes
= p0 board has Arvinox, the Mind Flail
## Vivien, Champion of the Wilds
p0: Vivien, Champion of the Wilds (loyalty 4)
p0 hand: Hill Giant
p0 library: Memnite; Shock; Craw Wurm
p1:
p2 hand: Memnite
p0 activate Vivien, Champion of the Wilds #2 -> Craw Wurm
to p1 main
p0 cast Craw Wurm
p0 cast Hill Giant
= p0 board Craw Wurm; Hill Giant; Vivien, Champion of the Wilds
= p2 cant cast Memnite
## Unstable Amulet
p0 hand: Unstable Amulet
p0: Aether Hub (tapped)
p0 library: Shock; Memnite
p1:
p2:
p0 cast Unstable Amulet
p0 activate Unstable Amulet
to p1 main
p0 cast Shock -> p1
= life 20 17 19
## Strongarm Tactics
p0 hand: Strongarm Tactics; Memnite
p1 hand: Shock; Hill Giant
p2:
p0 cast Strongarm Tactics -> Shock
= life 20 16 16
= p1 hand Hill Giant
= p0 hand none
## Ashnod's Cylix
p0: Ashnod's Cylix
p1 library: Shock; Memnite; Hill Giant; Forest
p2:
p0 activate Ashnod's Cylix -> p1; Memnite
= p1 top Memnite
= p1 exile Hill Giant; Shock
= p1 library 22
## Ember Gale
p0: Hill Giant
p0 hand: Ember Gale
p1: Elite Vanguard; Craw Wurm; Serra Angel
p2: Elite Vanguard; Craw Wurm
p0 cast Ember Gale -> p1
= p1 board Craw Wurm; Serra Angel
= Serra Angel damage 1
= p2 board Craw Wurm; Elite Vanguard
attack Hill Giant at p1 | Craw Wurm blocks Hill Giant
= life 20 17 20
## Wheel of Misfortune
p0 hand: Wheel of Misfortune; Memnite
p1 hand: Shock
p2 hand: Forest
p0 cast Wheel of Misfortune -> 3; 5; 0
= life 20 15 20
= p2 hand Forest
= p0 graveyard Memnite; Wheel of Misfortune
= p0 library 13
= p1 library 13
---
p0 hand: Wheel of Misfortune; Memnite
p1 hand: Shock
p2 hand: Forest
p0 cast Wheel of Misfortune -> 2; 2; 2
= life 18 18 18
= p0 hand Memnite
= p1 hand Shock
## Quartzwood Crasher
p0: Quartzwood Crasher; Hill Giant; Charging Badger
p1:
p2:
attack Quartzwood Crasher at p1; Hill Giant at p1; Charging Badger at p2
= life 20 11 19
= p0 count Dinosaur 3
## Chandra's Incinerator
p0: Chandra's Incinerator
p0 hand: Shock; Shock
p1: Hill Giant
p2: Serra Angel
p0 cast Shock -> p1; Hill Giant
= Hill Giant damage 2
p0 cast Shock -> p2
= Serra Angel damage 2
= Hill Giant damage 2
---
p0 hand: Chandra's Incinerator; Shock; Lava Spike
p0 lands: 5 Mountain
p1:
p2:
p0 cast Shock -> p1
p0 cast Lava Spike -> p2
p0 cast Chandra's Incinerator
= p0 board Chandra's Incinerator
## Thunderbreak Regent
p0: Thunderbreak Regent; Shivan Dragon; Memnite
p0 hand: Shock
p1 hand: Shock; Shock
p2:
p1 cast Shock -> Shivan Dragon
= life 20 17 20
p1 cast Shock -> Memnite
= life 20 17 20
p0 cast Shock -> Thunderbreak Regent
= life 20 17 20
## The Second Doctor
p0: The Second Doctor; Memnite
p1: Hill Giant
p2: Serra Angel
to p0 end -> 0:no; 1:yes; 2:no
= p1 hand Wastes
= p0 hand none
to p1 main
= p1 can attack Hill Giant
to p1 main2
= life 20 20 20
to p2 main
attack Serra Angel at p0
= life 16 20 20
---
p0: The Second Doctor; Memnite
p1: Hill Giant
p2:
to p0 end -> 0:no; 1:no; 2:yes
to p1 main
attack Hill Giant at p0
= life 17 20 20
## Spear Spewer
p0: Spear Spewer; Memnite
p1:
p2:
p0 activate Spear Spewer
= life 19 19 19
## Goblin Spymaster
p0: Goblin Spymaster
p1:
p2:
to p1 main
= p1 board none
to p1 end
= p1 board Goblin
= p0 board Goblin Spymaster
to p2 end
to p0 end
= p0 board Goblin Spymaster
= p2 board Goblin
## Sin Prodder
p0: Sin Prodder
p0 library: Hill Giant
p1:
p2:
start: p2 main
to p0 upkeep -> 1:no; 2:yes
= life 20 20 16
= p0 graveyard Hill Giant
---
p0: Sin Prodder
p0 library: Hill Giant
p1:
p2:
start: p2 main
to p0 upkeep -> 1:no; 2:no
= life 20 20 20
= p0 hand Hill Giant
## Torment of Hailfire
p0 hand: Torment of Hailfire
p1: Sol Ring
p1 hand: Shock
p2:
p0 cast Torment of Hailfire -> 3; Sol Ring; Shock
= life 20 17 11
= p1 board none
= p1 hand none
## Twinflame Tyrant
p0: Twinflame Tyrant; Memnite
p0 hand: Shock; Shock; Shock
p1: Craw Wurm
p2:
p0 cast Shock -> p2
= life 20 20 16
p0 cast Shock -> Craw Wurm
= p1 board none
p0 cast Shock -> p0
= life 18 20 16
## Volatile Stormdrake
p0 hand: Volatile Stormdrake
p1: Hill Giant
p2: Memnite
p0 cast Volatile Stormdrake -> Hill Giant; yes
= p0 board Hill Giant
= p1 board Volatile Stormdrake
= p0 energy 0
## Oko, Thief of Crowns
p0: Oko, Thief of Crowns (loyalty 5); Memnite
p1: Craw Wurm; Hill Giant
p2: Runeclaw Bear
p0 activate Oko, Thief of Crowns #3 -> Memnite; Hill Giant
= p0 board Hill Giant
= p1 board Craw Wurm; Memnite
## Archon of Emeria
p0: Archon of Emeria
p0 hand: Memnite; Ornithopter; Aether Hub
p1 hand: Memnite; Ornithopter; Aether Hub
p2 hand: Forest
p0 play Aether Hub
= p0 Aether Hub untapped
p0 cast Memnite
= p0 cant cast Ornithopter
to p1 main
p1 play Aether Hub
= p1 Aether Hub tapped
p1 cast Memnite
= p1 cant cast Ornithopter
## Tandem Lookout
p0: Hill Giant
p0 hand: Tandem Lookout
p1:
p2:
p0 cast Tandem Lookout -> Hill Giant
attack Hill Giant at p2
= life 20 20 17
= p0 hand Wastes
## Slaughter the Strong
p0: Memnite; Hill Giant; Craw Wurm
p0 hand: Slaughter the Strong
p1: Serra Angel; Memnite
p2: Craw Wurm
p0 cast Slaughter the Strong -> Memnite; Hill Giant; Serra Angel
= p0 board Hill Giant; Memnite
= p1 board Serra Angel
= p2 board none
## Turbulent Springs
p0 hand: Turbulent Springs
p1 lands: 4 Forest
p2 lands: 4 Forest
p0 play Turbulent Springs
= Turbulent Springs untapped
---
p0 hand: Turbulent Springs
p0 lands: 8 Forest
p1 lands: 4 Forest
p2 lands: 3 Forest
p0 play Turbulent Springs
= Turbulent Springs tapped
## Kopala, Warden of Waves
p0: Kopala, Warden of Waves; Hill Giant
p1 hand: Shock; Shock
p1 lands: 4 Mountain
p2: Prodigal Pyromancer
p2 lands: Mountain
p1 cast Shock -> Kopala, Warden of Waves
= p0 board Hill Giant
= p1 can cast Shock
p1 cast Shock -> Hill Giant
= Hill Giant damage 2
---
p0: Kopala, Warden of Waves; Hill Giant
p1 hand: Shock; Shock
p1 lands: 3 Mountain
p2:
p1 cast Shock -> Kopala, Warden of Waves
= p1 cant cast Shock
## Zenos yae Galvus
p0 hand: Zenos yae Galvus; Murder; Shock
p1: Craw Wurm
p2: Serra Angel; Runeclaw Bear
p2 life: 2
p0: Hill Giant
p0 cast Zenos yae Galvus -> Craw Wurm
= Craw Wurm 6/4
= Serra Angel 2/2
= Hill Giant 1/1
= p2 board Serra Angel
p0 cast Murder -> Craw Wurm; p2
= p0 board Hill Giant; Shinryu, Transcendent Rival
p0 cast Shock -> p2
= p0 lost
## Vampire Socialite
p0: Vampire Interloper; Memnite
p0 hand: Shock; Vampire Socialite; Vampire Interloper
p1:
p2:
p0 cast Shock -> p2
p0 cast Vampire Socialite
= Vampire Interloper +1/+1 1
= Memnite +1/+1 0
= Vampire Socialite +1/+1 0
## Champion of the Path
p0 hand: Champion of the Path; Air Elemental; Murder; Fire Elemental
p1: Hill Giant
p2:
p0 cast Champion of the Path -> Air Elemental
= p0 exile Air Elemental
p0 cast Fire Elemental
= life 20 15 15
p0 cast Murder -> Champion of the Path
= p0 hand Air Elemental
## Gix's Command
p0: Hill Giant
p0 hand: Gix's Command
p1: Craw Wurm; Serra Angel; Memnite
p2: Hill Giant; Runeclaw Bear
p0 cast Gix's Command -> mode 2; mode 4
= p0 board Hill Giant
= p1 board Serra Angel
= p2 board none
## Lord Xander, the Collector
p0 hand: Lord Xander, the Collector; Murder
p1: Memnite; Sol Ring; Ornithopter
p1 hand: Shock; Memnite; Forest
p2:
p0 cast Lord Xander, the Collector -> p1; Shock
= p1 hand Forest; Memnite
p0 cast Murder -> Lord Xander, the Collector; p1; Sol Ring
= p1 board Memnite; Ornithopter
---
p0: Lord Xander, the Collector
p1:
p2 library: Shock
attack Lord Xander, the Collector at p2
= p2 library 11
= p1 library 20
## The Ruinous Powers
p0: The Ruinous Powers
p1 library: Hill Giant
p2 library: Hill Giant
start: p2 main
to p0 main
p0 cast Hill Giant
= p0 board Hill Giant; The Ruinous Powers
to p1 main
= p0 cant cast Hill Giant
## Dakra Mystic
p0: Dakra Mystic
p0 library: Memnite; Ornithopter
p1 library: Shock; Forest
p2 library: Hill Giant; Forest
p0 activate Dakra Mystic -> no
= p0 hand Memnite
= p1 hand Shock
= p2 hand Hill Giant
---
p0: Dakra Mystic
p0 library: Memnite; Ornithopter
p1 library: Shock; Forest
p2 library: Hill Giant; Forest
p0 activate Dakra Mystic -> yes
= p0 graveyard Memnite
= p1 graveyard Shock
= p2 graveyard Hill Giant
= p1 hand none
## The Master, Gallifrey's End
p0: The Master, Gallifrey's End; Memnite; Ornithopter
p0 hand: Shock; Shock
p1: Hill Giant
p1 life: 10
p2:
p0 cast Shock -> Memnite; yes; mode 1
= life 20 10 16
= p0 exile Memnite
## Timesifter
p0: Timesifter
p0 library: Shock
p1 library: Hill Giant
p2 library: Memnite
start: p2 main
to p0 upkeep
= p1 exile Hill Giant
to p1 upkeep
to p0 end
## Whiplash Trap
p0 lands: Island
p0 hand: Whiplash Trap
p1 hand: Memnite; Ornithopter
p2: Hill Giant
start: p1 main
p1 cast Memnite
= p0 cant cast Whiplash Trap
p1 cast Ornithopter
p0 cast Whiplash Trap -> Hill Giant; Memnite
= p2 hand Hill Giant
= p1 hand Memnite
## Bridge from Below
p0: Memnite
p0 graveyard: Bridge from Below
p0 hand: Shock; Shock
p1: Runeclaw Bear
p2:
p0 cast Shock -> Memnite
= p0 board Zombie
p0 cast Shock -> Runeclaw Bear
= p0 exile Bridge from Below
= p0 board Zombie
## Fight or Flight
p0: Fight or Flight
p1: Hill Giant; Memnite
p2: Serra Angel
to p1 main
to p1 combat -> Hill Giant; 1
= p1 can attack Hill Giant
= p1 cant attack Memnite
to p2 main
to p0 main
## Searing Blaze
p0 hand: Searing Blaze; Forest
p1: Craw Wurm
p2: Hill Giant; Craw Wurm
p0 play Forest
p0 cast Searing Blaze -> p2; Hill Giant
= life 20 20 17
= p2 board Craw Wurm
## Unwinding Clock
p0: Unwinding Clock; Sol Ring (tapped); Hill Giant (tapped)
p1: Memnite (tapped)
p2: Sol Ring (tapped)
to p1 upkeep
= p0 Sol Ring untapped
= Hill Giant tapped
= p2 Sol Ring tapped
## Mangara, the Diplomat
p0: Mangara, the Diplomat
p1: Hill Giant; Memnite; Ornithopter
p1 hand: Shock; Shock; Shock
p2:
start: p1 main
attack Memnite at p2; Ornithopter at p0
= p0 hand none
p1 cast Shock -> p2
= p0 hand none
p1 cast Shock -> p2
= p0 hand Wastes
p1 cast Shock -> p2
= p0 hand Wastes
---
p0: Mangara, the Diplomat
p1: Memnite; Ornithopter
p2:
start: p1 main
attack Memnite at p0; Ornithopter at p0
= p0 hand Wastes
## Conqueror's Flail
p0: Hill Giant; Conqueror's Flail (on Hill Giant)
p0 hand: Disenchant
p1 hand: Shock
p2 hand: Shock
= p1 cant cast Shock
= p2 cant cast Shock
p0 cast Disenchant -> Conqueror's Flail
= p1 can cast Shock
= p2 can cast Shock
## Aclazotz, Deepest Betrayal
p0: Aclazotz, Deepest Betrayal
p1 hand: Forest; Shock
p2:
attack Aclazotz, Deepest Betrayal at p2 -> Forest
= p0 hand Wastes
= p0 count Bat 2
= p1 hand Shock
## Verity Circle
p0: Verity Circle
p0 hand: Turnabout
p1: Hill Giant; Memnite; Sol Ring
p2:
p0 cast Turnabout -> p1; Creature; Tap; yes; no
= p0 hand Wastes
to p1 main
attack Memnite at p2
= p0 hand Wastes
## Screeching Scorchbeast
p0: Screeching Scorchbeast
p1 library: Hill Giant; Memnite
p2:
attack Screeching Scorchbeast at p1
= p1 rad 2
= p2 rad 2
= p0 rad 2
## The Raven Man
p0: The Raven Man
p1 hand: Shock
p2 hand: Memnite
p0 activate The Raven Man
= p1 hand none
= p2 hand none
to p0 end
= p0 board Bird; The Raven Man
to p1 end
= p0 board Bird; The Raven Man
## Sylvan Offering
p0 hand: Sylvan Offering
p1:
p2:
p0 lands: 5 Forest
p0 cast Sylvan Offering -> 2; p1; p2
= p0 board Elf Warrior; Elf Warrior; Treefolk
= p1 board Treefolk
= p2 board Elf Warrior; Elf Warrior
= p1 Treefolk 2/2
## Observed Stasis
p0 hand: Observed Stasis
p1: Hill Giant (tapped); Memnite (tapped); Prodigal Pyromancer
p2: Serra Angel (tapped)
p0 cast Observed Stasis -> Prodigal Pyromancer
= p0 hand Wastes; Wastes
to p1 main
= p1 cant activate Prodigal Pyromancer
= p1 can attack Hill Giant
## Temporal Extortion
p0 hand: Temporal Extortion
p1 life: 15
p2:
p0 cast Temporal Extortion -> 0:no; 1:yes; 2:no
= life 20 7 20
= p0 graveyard Temporal Extortion
to upkeep
= p1 cant cast Shock
---
p0 hand: Temporal Extortion
p1:
p2:
p0 cast Temporal Extortion -> no; no; no
to end
to upkeep
to p0 main
= life 20 20 20
= p1 library 20
= p0 library 19
## Caustic Bronco
p0: Caustic Bronco; Hill Giant
p0 library: Craw Wurm
p1:
p2:
p0 activate Caustic Bronco -> Hill Giant
attack Caustic Bronco at p1
= p0 hand Craw Wurm
= life 20 12 14
---
p0: Caustic Bronco
p0 library: Craw Wurm
p1:
p2:
attack Caustic Bronco at p1
= life 14 18 20
## Legate Lanius, Caesar's Ace
p0: Memnite
p0 hand: Legate Lanius, Caesar's Ace; Shock
p1: Hill Giant; Memnite
p2: Serra Angel
p0 cast Legate Lanius, Caesar's Ace -> Memnite
= p1 board Hill Giant
= p2 board none
= Legate Lanius, Caesar's Ace +1/+1 2
## Fortunate Few
p0: Memnite
p0 hand: Fortunate Few
p1: Hill Giant; Sol Ring
p2: Serra Angel; Craw Wurm
p0 cast Fortunate Few -> Hill Giant; Craw Wurm; Memnite
= p0 board Memnite
= p1 board Hill Giant
= p2 board Craw Wurm
## Adeline, Resplendent Cathar
p0: Adeline, Resplendent Cathar
p1:
p2:
attack Adeline, Resplendent Cathar at p1
= life 20 16 19
= p0 count Human 3
## Trouble in Pairs
p0: Trouble in Pairs
p1: Memnite; Ornithopter
p1 hand: Shock; Shock; Time Walk
p2 hand: Shock; Shock
start: p1 main
p1 cast Shock -> p2
p2 cast Shock -> p1
= p0 hand none
p1 cast Shock -> p2
= p0 hand Wastes
p2 cast Shock -> p1
= p0 hand Wastes; Wastes
attack Memnite at p0; Ornithopter at p0
= p0 hand Wastes; Wastes; Wastes
## The Darkness Crystal
p0: The Darkness Crystal; Memnite
p0 hand: Shock; Shock; Shock
p1: Runeclaw Bear
p2:
p0 cast Shock -> Runeclaw Bear
= p1 exile Runeclaw Bear
= life 22 20 20
p0 cast Shock -> Memnite
= p0 graveyard Memnite; Shock; Shock
= life 22 20 20
p0 activate The Darkness Crystal -> Runeclaw Bear
= p0 board Runeclaw Bear; The Darkness Crystal
= Runeclaw Bear 4/4
= Runeclaw Bear tapped
## Soul Shatter
p0: Memnite
p0 hand: Soul Shatter
p1: Hill Giant; Craw Wurm
p2: Jace Beleren (loyalty 3); Memnite
p0 cast Soul Shatter
= p0 board Memnite
= p1 board Hill Giant
= p2 board Memnite
## Obscuring Haze
p0: Isamaru, Hound of Konda (commander); Hill Giant
p0 lands: none
p0 hand: Obscuring Haze
p1: Craw Wurm
p2: Prodigal Pyromancer
start: p1 main
p0 cast Obscuring Haze
p2 activate Prodigal Pyromancer -> p1
attack Craw Wurm at p0 | Hill Giant blocks Craw Wurm
= p0 board Hill Giant; Isamaru, Hound of Konda
= Craw Wurm damage 3
= life 40 40 40
## Coastal Piracy
p0: Coastal Piracy; Memnite; Ornithopter; Hill Giant
p1:
p2:
attack Memnite at p1; Hill Giant at p2; Ornithopter at p2 -> yes; yes
= p0 hand Wastes; Wastes
## Vincent, Vengeful Atoner
p0: Vincent, Vengeful Atoner (+1/+1 5); Memnite
p1:
p2:
attack Vincent, Vengeful Atoner at p1; Memnite at p2
## Sandstone Oracle
p0 hand: Sandstone Oracle
p1 hand: 2 Shock
p2 hand: 3 Shock
p0 cast Sandstone Oracle -> p2
= p0 library 17
---
p0 hand: Sandstone Oracle; Shock
p1 hand: Shock
p2 hand: 3 Shock
p0 cast Sandstone Oracle -> p1
= p0 library 20
## Akroan Horse
p0 hand: Akroan Horse
p1:
p2:
p0 cast Akroan Horse -> p2
= p2 board Akroan Horse
to p1 main
to p2 main
= p0 board Soldier
= p1 board Soldier
= p2 board Akroan Horse
## Chandra, Legacy of Fire
p0: Chandra, Legacy of Fire (loyalty 3); Jace Beleren (loyalty 3)
p1: Jace Beleren (loyalty 3)
p2:
to p0 end
= life 20 18 18
## Hive Mind
p0: Hive Mind
p1 hand: Shock
p2:
start: p1 main
p1 cast Shock -> p0; 2:p1; 0:p2
= life 18 18 18
## Icebreaker Kraken
p0 hand: Icebreaker Kraken
p0 lands: 12 Snow-Covered Island
p1: Hill Giant (tapped); Sol Ring (tapped); Glorious Anthem (tapped)
p2: Hill Giant (tapped)
p0 cast Icebreaker Kraken -> p1
to p1 main
= p1 Hill Giant tapped
= p1 Sol Ring tapped
= Glorious Anthem untapped
to p2 main
= p2 Hill Giant untapped
to p0 main
to p1 main
= p1 Hill Giant untapped
## Dovin, Hand of Control
p0: Dovin, Hand of Control (loyalty 5)
p1: Hill Giant
p1 hand: Shock
p1 lands: Mountain
p2:
= p1 cant cast Shock
p0 activate Dovin, Hand of Control -> Hill Giant
to p1 main
attack Hill Giant at p2
= life 20 20 20
---
p0: Dovin, Hand of Control (loyalty 5)
p0 life: 2
p1: Hill Giant
p1 hand: Shock
p2:
p0 activate Dovin, Hand of Control -> Hill Giant
to p1 main
p1 cast Shock -> p0
= life 0 20 20
attack Hill Giant at p2
= life 0 20 20
to p2 main
to p1 main
attack Hill Giant at p2
= life 0 20 17
## Fishing Gear
p0: Hill Giant; Fishing Gear (on Hill Giant)
p1:
p2 library: Craw Wurm
attack Hill Giant at p2 -> yes
= p0 board Craw Wurm; Fishing Gear; Hill Giant
---
p0: Hill Giant; Fishing Gear (on Hill Giant)
p1:
p2 library: Shock
attack Hill Giant at p2
= p0 count Fish 1
= p2 exile Shock
## Leovold, Emissary of Trest
p0: Leovold, Emissary of Trest; Memnite
p0 hand: Divination
p1 hand: Divination; Shock
p2:
start: p1 main
p1 cast Divination
= p1 library 19
p1 cast Shock -> Memnite; yes
= p0 library 19
## Cabal Interrogator
p0: Cabal Interrogator
p1 hand: Shock; Memnite; Forest
p2:
p0 activate Cabal Interrogator -> 2; p1; Shock; Memnite; Shock
= p1 hand Forest; Memnite
## Guild Feud
p0: Guild Feud
p0 library: Shock; Hill Giant; Shock
p1 library: Memnite; Shock; Shock
p2:
start: p2 main
to p0 upkeep -> p1; Memnite; Hill Giant
= p0 board Guild Feud; Hill Giant
= p1 board none
= p1 graveyard Memnite; Shock; Shock
= Hill Giant damage 1
## Overencumbered
p0 hand: Overencumbered
p1: Hill Giant
p2: Memnite
p0 cast Overencumbered -> p1
= p1 count Clue 1
to p1 combat -> no
= p1 cant attack Hill Giant
to p2 combat
= p2 can attack Memnite
## Karazikar, the Eye Tyrant
p0: Karazikar, the Eye Tyrant; Memnite
p1: Hill Giant; Runeclaw Bear
p2: Craw Wurm
attack Karazikar, the Eye Tyrant at p1 -> Hill Giant
= Hill Giant tapped
= Craw Wurm untapped
= p0 hand none
= life 20 15 20
to p1 main2
= life 19 14 17
= p0 hand Wastes
= p1 hand Wastes; Wastes
to p2 main
attack Craw Wurm at p1
= p0 hand Wastes; Wastes
= p2 hand Wastes; Wastes
= life 18 8 16
---
p0: Karazikar, the Eye Tyrant
p1: Memnite
p2:
start: p1 main
attack Memnite at p0
= p0 hand none
= p1 hand none
## Kitesail Skirmisher
p0: Kitesail Skirmisher; Memnite; Hill Giant
p1: Craw Wurm
p2: Craw Wurm
attack Kitesail Skirmisher at p1; Memnite at p1; Hill Giant at p2 ...
= Memnite has flying
= Hill Giant lacks flying
## Kaalia of the Vast
p0: Kaalia of the Vast
p0 hand: Serra Angel; Hill Giant
p1:
p2:
attack Kaalia of the Vast at p2 -> Serra Angel
= life 20 20 14
= p0 hand Hill Giant
= Serra Angel tapped
---
p0: Kaalia of the Vast
p0 hand: Serra Angel
p1:
p2: Jace Beleren (loyalty 3)
attack Kaalia of the Vast at Jace Beleren
= p0 hand Serra Angel
## Cunning Rhetoric
p0: Cunning Rhetoric; Jace Beleren (loyalty 3)
p1: Hill Giant; Memnite
p1 library: Forest; Shock
p2: Runeclaw Bear
p2 library: Forest; Craw Wurm
start: p1 main
attack Hill Giant at Jace Beleren; Memnite at p0
= p1 exile Forest
to p2 main
attack Runeclaw Bear at p1
= p2 exile none
## Emberwilde Captain
p0 hand: Emberwilde Captain
p1: Memnite
p1 hand: Shock; Forest
p2:
p0 cast Emberwilde Captain
to p1 main
attack Memnite at p0
= life 19 17 20
to p2 main
to p0 main
to p1 main
attack Memnite at p0
= life 18 17 20
## Curse of Opulence
p0: Memnite
p0 hand: Curse of Opulence
p1: Hill Giant
p2: Runeclaw Bear
p0 cast Curse of Opulence -> p2
attack Memnite at p2
= p0 count Gold 1
= p1 count Gold 0
to p1 main
attack Hill Giant at p2
= p0 count Gold 2
= p1 count Gold 1
to p2 main
attack Runeclaw Bear at p1
= p0 count Gold 2
= p2 count Gold 0
---
p0 hand: Curse of Opulence; Shock
p1 life: 2
p2:
p0 cast Curse of Opulence -> p1
= p0 board Curse of Opulence
p0 cast Shock -> p1
= p0 board none
= p0 graveyard Curse of Opulence; Shock
## Breena, the Demagogue
p0: Breena, the Demagogue; Memnite
p1: Hill Giant
p1 life: 5
p2: Ornithopter
attack Memnite at p2 -> Memnite
= p0 hand Wastes
= Memnite +1/+1 2
to p1 main
attack Hill Giant at p2 -> Memnite
= p1 hand Wastes; Wastes
= Memnite +1/+1 4
to p2 main
attack Ornithopter at p1
= p2 hand Wastes
= Memnite +1/+1 4
## Ogre Marauder
p0: Ogre Marauder
p1: Hill Giant
p2: Craw Wurm; Memnite
attack Ogre Marauder at p2 -> yes; Memnite
= p2 board Craw Wurm
= p1 board Hill Giant
---
p0: Ogre Marauder
p1: Hill Giant
p2: Craw Wurm
attack Ogre Marauder at p2 -> no
= life 20 20 17
= p2 board Craw Wurm
## Master of Cruelties
p0: Master of Cruelties
p1: Hill Giant
p2:
attack Master of Cruelties at p2
= life 20 20 1
---
p0: Master of Cruelties
p1: Memnite
p2:
attack Master of Cruelties at p1 | Memnite blocks Master of Cruelties
= life 20 20 20
= p1 graveyard Memnite
## Slate Street Ruffian
p0: Slate Street Ruffian
p1: Hill Giant
p1 hand: Shock
p2 hand: Shock
attack Slate Street Ruffian at p1 | Hill Giant blocks Slate Street Ruffian
= p1 hand none
= p2 hand Shock
## Labyrinth Raptor
p0: Labyrinth Raptor
p1: Hill Giant; Memnite; Craw Wurm
p2: Hill Giant
attack Labyrinth Raptor at p1 | Hill Giant blocks Labyrinth Raptor; Memnite blocks Labyrinth Raptor -> Hill Giant
= p1 board has Craw Wurm
= p1 graveyard has Hill Giant
= p2 board Hill Giant
## Ageless Sentinels
p0: Ageless Sentinels
p1: Hill Giant
p2:
start: p1 main
attack Hill Giant at p0 | Ageless Sentinels blocks Hill Giant
= Ageless Sentinels is Bird
= Ageless Sentinels isnt Wall
= Ageless Sentinels lacks defender
## Nivix Cyclops
p0: Nivix Cyclops
p0 hand: Shock
p1:
p2:
= p0 cant attack Nivix Cyclops
p0 cast Shock -> p1
attack Nivix Cyclops at p2
= life 20 18 16
## Icingdeath, Frost Tyrant
p0: Icingdeath, Frost Tyrant; Hill Giant
p0 hand: Murder
p1: Craw Wurm
p2: Craw Wurm
p0 cast Murder -> Icingdeath, Frost Tyrant
p0 activate Icingdeath, Frost Tongue -> Hill Giant
attack Hill Giant at p2
= life 20 20 15
= p2 Craw Wurm tapped
= p1 Craw Wurm untapped
## Green Dragon
p0: Memnite
p0 hand: Green Dragon; Pyroclasm
p1: Craw Wurm
p2: Serra Angel
p0 cast Green Dragon
p0 cast Pyroclasm
= p1 board none
= p2 board none
= p0 board Green Dragon
## Malcolm, Keen-Eyed Navigator
p0: Malcolm, Keen-Eyed Navigator; Goblin Trailblazer; Memnite
p1:
p2:
attack Malcolm, Keen-Eyed Navigator at p1; Goblin Trailblazer at p2; Memnite at p2
= p0 count Treasure 2
---
p0: Malcolm, Keen-Eyed Navigator; Goblin Trailblazer; Memnite
p1:
p2:
attack Malcolm, Keen-Eyed Navigator at p1; Goblin Trailblazer at p1; Memnite at p2
= p0 count Treasure 1
## Breeches, Brazen Plunderer
p0: Breeches, Brazen Plunderer; Goblin Trailblazer; Memnite
p1 library: Shock
p2 library: Forest
attack Breeches, Brazen Plunderer at p1; Memnite at p2
= p1 exile Shock
= p2 exile none
p0 cast Shock -> p2
to p1 main
## Contested Game Ball
p0: Contested Game Ball (tapped)
p1: Hill Giant
p2: Runeclaw Bear
start: p1 main
attack Hill Giant at p0
= p1 board Contested Game Ball; Hill Giant
= Contested Game Ball untapped
to p2 main
attack Runeclaw Bear at p0
= p1 board Contested Game Ball; Hill Giant
## Souls of the Faultless
p0: Souls of the Faultless
p1: Hill Giant
p2:
start: p1 main
attack Hill Giant at p0 | Souls of the Faultless blocks Hill Giant
= life 23 17 20
## Blightwing Bandit
p0: Blightwing Bandit
p0 hand: Shock; Shock; Shock
p1 library: Hill Giant
p2 library: Craw Wurm
start: p1 main
p0 cast Shock -> p2
= p1 exile face-down
= p2 exile none
p0 cast Shock -> p2
to p2 main
p0 cast Shock -> p1
to p0 main
p0 cast Hill Giant
= p0 board Blightwing Bandit; Hill Giant
## Smothering Tithe
p0: Smothering Tithe
p1 hand: Divination
p2:
start: p1 main
p1 cast Divination -> yes; no
= p0 count Treasure 1
to p2 main -> no
= p0 count Treasure 2
## Mesmeric Orb
p0: Mesmeric Orb
p1: Hill Giant (tapped); Memnite (tapped); Serra Angel
p2: Hill Giant (tapped)
to p1 main
= p1 graveyard Wastes; Wastes
= p2 graveyard none
= p0 graveyard none
## Karmic Justice
p0: Karmic Justice; Sol Ring; Memnite
p1: Hill Giant
p1 hand: Shatter; Murder
p2: Craw Wurm
p2 hand: Shatter
start: p1 main
= p1 can cast Murder
p1 cast Murder -> Memnite
= p1 board Hill Giant
p1 cast Shatter -> Sol Ring; Hill Giant; yes
= p1 board none
= p2 board Craw Wurm
## Mindcrank
p0: Mindcrank
p0 hand: Shock; Lava Spike
p1:
p2:
p0 cast Shock -> p1
p0 cast Lava Spike -> p2
= p1 library 18
= p2 library 17
= p0 library 20
## The Master of Lake-town
p0: The Master of Lake-town
p0 hand: Murder; Shock
p1 graveyard: 7 Forest
p2 graveyard: 5 Forest
p0 cast Shock -> p2
= p2 library 18
p0 cast Murder -> The Master of Lake-town
= p0 hand Wastes; Wastes
## Ob Nixilis, Unshackled
p0: Ob Nixilis, Unshackled
p1 hand: Rampant Growth
p1: Hill Giant
p2: Memnite
start: p1 main
p1 cast Rampant Growth -> none
= life 20 10 20
= p1 board none
= p2 board Memnite
= Ob Nixilis, Unshackled +1/+1 1
## It That Betrays
p0: It That Betrays
p0 hand: Diabolic Edict
p1: Hill Giant; Memnite; Ornithopter
p2: Craw Wurm
attack It That Betrays at p1 -> Hill Giant; Memnite
= p0 board Hill Giant; It That Betrays; Memnite
p0 cast Diabolic Edict -> p2
= p0 board has Craw Wurm
## Tergrid, God of Fright
p0: Tergrid, God of Fright
p0 hand: Mind Rot
p1 hand: Hill Giant; Shock; Memnite
p2:
p0 cast Mind Rot -> p1; Hill Giant; Shock; yes
= p0 board Hill Giant; Tergrid, God of Fright
= p1 graveyard Shock
## Tinybones, Bauble Burglar
p0: Tinybones, Bauble Burglar
p1 hand: Hill Giant; Shock
p2 hand: Forest
p0 activate Tinybones, Bauble Burglar -> Hill Giant
= p1 exile Hill Giant
= p2 exile Forest
p0 play Forest
p0 cast Hill Giant
= p0 board Hill Giant; Tinybones, Bauble Burglar
## Liliana's Caress
p0: Liliana's Caress
p0 hand: Rankle's Prank; Shock; Shock
p1 hand: Shock; Shock; Shock
p2 hand: Shock
p0 cast Rankle's Prank -> mode 1; done
= life 20 16 18
## River Song
p0: River Song
p1 hand: Opt; Rampant Growth
p1 library: Forest
p2:
p1 cast Opt
= River Song 3/3
= life 20 17 20
to p1 main
p1 cast Rampant Growth -> none
= life 20 13 20
## Maddening Hex
p0 hand: Maddening Hex; Shock
p1 hand: Memnite; Shock
p2 hand: Shock
p0 cast Maddening Hex -> p1
p2 cast Shock -> p0
= life 18 20 20
to p1 main
p1 cast Memnite
= life 18 20 20
p1 cast Shock -> p0
= p0 board Maddening Hex
## Curse of Shaken Faith
p0 hand: Curse of Shaken Faith
p1 hand: Shock; Shock
p2 hand: Shock; Shock
p0 cast Curse of Shaken Faith -> p1
p1 cast Shock -> p2
= life 20 20 18
p1 cast Shock -> p2
= life 20 18 16
p2 cast Shock -> p1
p2 cast Shock -> p1
= life 20 14 16
## Curse of Echoes
p0 hand: Curse of Echoes
p1 hand: Shock
p2 hand: Shock
p0 cast Curse of Echoes -> p1
p1 cast Shock -> p0; 0:yes; 0:p2; 2:yes; 2:p1
= life 18 18 18
p2 cast Shock -> p1
= life 18 16 18
## Spiteful Visions
p0: Spiteful Visions
p1: 
p2:
to p1 main
= life 20 18 20
= p1 hand Wastes; Wastes
## Magus of the Vineyard
p0: Magus of the Vineyard
p1 hand: Runeclaw Bear
p1 lands: none
p2:
to p1 main
p1 cast Runeclaw Bear
= p1 board Runeclaw Bear
## Combat Calligrapher
p0: Combat Calligrapher
p1: Hill Giant
p2: Runeclaw Bear
start: p1 main
attack Hill Giant at p2
= p1 count Inkling 1
= life 20 20 15
to p2 main
attack Runeclaw Bear at p0
= p2 count Inkling 0
## Frontier Warmonger
p0: Frontier Warmonger; Memnite
p1: Hill Giant; Craw Wurm; Runeclaw Bear
p2: Memnite
start: p1 main
attack Hill Giant at p2; Craw Wurm at p0 ...
= Hill Giant has menace
= Craw Wurm lacks menace
## Frenzied Gorespawn
p0 hand: Frenzied Gorespawn
p1: Hill Giant; Memnite
p2: Craw Wurm
p0 cast Frenzied Gorespawn -> Hill Giant; Craw Wurm
to p1 main2
= life 20 20 17
to p2 main2
= life 20 14 17
## Echoing Assault
p0: Echoing Assault; Hill Giant; Craw Wurm
p1:
p2:
attack Hill Giant at p1; Craw Wurm at p2
= life 20 16 13
to p1 main
= p0 board Craw Wurm; Echoing Assault; Hill Giant
## Raging River
p0: Raging River; Craw Wurm; Memnite
p1: Hill Giant; Runeclaw Bear
p2:
attack Craw Wurm at p1; Memnite at p2 -> Hill Giant; Left; Left
## Stand or Fall
p0: Stand or Fall; Craw Wurm
p1: Hill Giant; Memnite
p2: Serra Angel
to combat -> Hill Giant; Pile 1
attack Craw Wurm at p1
= life 20 14 20
## Kavu Predator
p0: Kavu Predator
p0 hand: Healing Salve
p1 hand: Healing Salve
p2:
p1 cast Healing Salve -> mode 1; p2
= Kavu Predator +1/+1 3
p0 cast Healing Salve -> mode 1; p0
= Kavu Predator +1/+1 3
## Exquisite Blood
p0: Exquisite Blood
p0 hand: Rankle's Prank
p1:
p2:
p0 cast Rankle's Prank -> mode 2; done
= life 24 16 16
## Kediss, Emberclaw Familiar
p0: Kediss, Emberclaw Familiar; Isamaru, Hound of Konda (commander); Memnite
p1:
p2:
attack Isamaru, Hound of Konda at p1; Memnite at p1
= life 40 37 38
## Harsh Mentor
p0: Harsh Mentor; Prodigal Pyromancer
p1: Prodigal Pyromancer; Sol Ring
p2:
p1 activate Prodigal Pyromancer -> p2
= life 20 18 19
p1 activate Sol Ring
= life 20 18 19
p0 activate Prodigal Pyromancer -> p2
= life 20 18 18
## Horn of Greed
p0: Horn of Greed
p1 hand: Forest
p2:
start: p1 main
p1 play Forest
= p1 hand Wastes
= p0 hand none
## Psychogenic Probe
p0: Psychogenic Probe
p1 hand: Rampant Growth
p1 library: Forest
p2:
start: p1 main
p1 cast Rampant Growth -> Forest
= life 20 18 20
## Soaring Lightbringer
p0: Soaring Lightbringer; Memnite; Hill Giant
p1:
p2:
attack Memnite at p1; Hill Giant at p2; Soaring Lightbringer at p2
= p0 count Glimmer 3
= life 20 18 12
## Wedding Ring
p0 hand: Wedding Ring
p1:
p2:
p0 cast Wedding Ring -> p2
= p2 board Wedding Ring
to p1 main
= p0 hand none
to p2 main
= p0 hand Wastes
= p1 hand Wastes
## Memory Vampire
p0: Memory Vampire
p0 graveyard: 2 Craw Wurm
p1 graveyard: Hill Giant
p2 graveyard: Serra Angel
attack Memory Vampire at p2 -> p1; yes; Craw Wurm; Craw Wurm; Serra Angel; Serra Angel
= p0 board Memory Vampire; Serra Angel
= p1 library 16
= p2 library 20
## Hellrider
p0: Hellrider; Memnite
p1:
p2: Jace Beleren (loyalty 3)
attack Hellrider at p1; Memnite at Jace Beleren
= life 20 16 20
= Jace Beleren loyalty 1
## Mage Slayer
p0: Hill Giant; Mage Slayer (on Hill Giant)
p1:
p2:
attack Hill Giant at p2
= life 20 20 14
## Sheoldred, the Apocalypse
p0: Sheoldred, the Apocalypse
p1 hand: Divination
p2:
start: p1 main
p1 cast Divination
= life 20 16 20
to p2 main
= life 20 16 18
## Wandering Archaic
p0: Wandering Archaic
p1 hand: Shock; Shock
p1 lands: 4 Mountain
p2:
p1 cast Shock -> p2; 1:yes
= life 20 20 18
p1 cast Shock -> p2; 0:yes; 0:p1
= life 20 18 16
## Mana Web
p0: Mana Web
p1 lands: 3 Mountain; Forest
p1 hand: Shock; Shock
p2 lands: Mountain
p2 hand: Shock
p1 cast Shock -> p0
= p1 cant cast Shock
= p2 can cast Shock
## Confusion in the Ranks
p0: Confusion in the Ranks
p1: Hill Giant
p2: Serra Angel
p1 hand: Memnite
start: p1 main
p1 cast Memnite -> Serra Angel
= p1 board Hill Giant; Serra Angel
= p2 board Memnite
## Oath of Druids
p0: Oath of Druids; Memnite
p1 library: Shock; Craw Wurm; Forest
p2: Hill Giant; Runeclaw Bear
to p1 upkeep -> p2; yes
= p1 board Craw Wurm
= p1 graveyard Shock
to p2 main
= p2 board Hill Giant; Runeclaw Bear
## Storm World
p0: Storm World
p1 hand: Shock
p2 hand: 5 Shock
to p1 main
= life 20 17 20
to p2 main
= life 20 17 20
to p0 main
= life 16 17 20
## Black Vise
p0 hand: Black Vise
p1 hand: 6 Shock
p2 hand: 7 Shock
p0 cast Black Vise -> p2
to p1 main
= life 20 20 20
to p2 main
= life 20 20 17
## Forced Fruition
p0: Forced Fruition
p1 hand: Memnite
p2:
start: p1 main
p1 cast Memnite
= p1 library 13
= p0 library 20
## Consecrated Sphinx
p0: Consecrated Sphinx
p1:
p2:
to p1 main -> yes
= p0 library 18
## Heartless Hidetsugu
p0: Heartless Hidetsugu
p0 life: 9
p1 life: 15
p2:
p0 activate Heartless Hidetsugu
= life 5 8 10
## Mogis, God of Slaughter
p0: Mogis, God of Slaughter
p1: Hill Giant
p2:
to p1 main -> yes
= p1 board none
= life 20 20 20
to p2 main
= life 20 20 18
to p0 main
= life 20 20 18
## Archfiend of Depravity
p0: Archfiend of Depravity; Memnite; Ornithopter; Hill Giant
p1: Hill Giant; Memnite; Craw Wurm
p2: Serra Angel
to p1 end -> Hill Giant; Craw Wurm
= p1 board Craw Wurm; Hill Giant
to p2 end -> Serra Angel
to p0 end
= p2 board Serra Angel
= p0 board Archfiend of Depravity; Hill Giant; Memnite; Ornithopter
## Tempt with Vengeance
p0 hand: Tempt with Vengeance
p1:
p2:
p0 cast Tempt with Vengeance -> 2; 1:yes; 2:no
= p0 count Elemental 4
= p1 count Elemental 2
= p2 count Elemental 0
## Tempt with Discovery
p0 hand: Tempt with Discovery
p0 library: Forest; Aether Hub; Island
p1 library: Forest; Aether Hub
p2 library: Aether Hub
p0 cast Tempt with Discovery -> Aether Hub; yes; no; Aether Hub; Island
= p0 library 21
= p1 library 21
= p2 library 21
= p1 board Aether Hub
= p2 board none
## Curse of Predation
p0: Memnite; Hill Giant
p0 hand: Curse of Predation
p1:
p2:
p0 cast Curse of Predation -> p2
attack Memnite at p2; Hill Giant at p1
= Memnite +1/+1 1
= Hill Giant +1/+1 0
= life 20 17 18
## Bloodchief Ascension
p0: Bloodchief Ascension (quest 3); Memnite
p0 hand: Shock; Murder
p1: Hill Giant
p2:
p0 cast Murder -> Hill Giant; yes
= life 22 18 20
p0 cast Shock -> p2
= life 22 18 18
to p0 end -> yes
= Bloodchief Ascension quest 4
## Sire of Insanity
p0: Sire of Insanity
p0 hand: Shock
p1 hand: Shock; Forest
p2 hand: Forest
to p0 end
= p0 hand none
= p1 hand none
= p2 hand none
## Gluntch, the Bestower
p0: Gluntch, the Bestower
p1: Hill Giant
p2:
to p0 end -> p1; p2; p0
= Hill Giant +1/+1 2
= p2 hand Wastes
= p0 count Treasure 2
## Zedruu the Greathearted
p0: Zedruu the Greathearted; Memnite; Sol Ring
p1:
p2:
p0 activate Zedruu the Greathearted -> p1; Memnite
p0 activate Zedruu the Greathearted -> p2; Sol Ring
to p1 main
to p2 main
to p0 upkeep
= life 22 20 20
= p0 hand Wastes; Wastes
---
p0: Zedruu the Greathearted; Memnite
p0 hand: Shock
p1 life: 2
p2:
p0 activate Zedruu the Greathearted -> p1; Memnite
= p0 board Zedruu the Greathearted
p0 cast Shock -> p1
= p0 board Memnite; Zedruu the Greathearted
## Order of Succession
p0: Memnite
p0 hand: Order of Succession
p1: Hill Giant; Runeclaw Bear
p2: Serra Angel
p0 cast Order of Succession -> Left; Hill Giant
= p0 board Hill Giant
= p1 board Runeclaw Bear; Serra Angel
= p2 board Memnite
---
p0: Memnite
p0 hand: Order of Succession
p1: Hill Giant
p2: Serra Angel; Ornithopter
p0 cast Order of Succession -> Right; Serra Angel
= p0 board Serra Angel
= p1 board Memnite
= p2 board Hill Giant; Ornithopter
---
p0: Memnite
p0 hand: Order of Succession; Shock
p1: Hill Giant
p1 life: 2
p2: Serra Angel
p0 cast Shock -> p1
p0 cast Order of Succession -> Left
= p0 board Serra Angel
= p2 board Memnite
## Aminatou, the Fateshifter
p0: Aminatou, the Fateshifter (loyalty 7); Memnite
p1: Hill Giant; Sol Ring
p2: Serra Angel
p0 activate Aminatou, the Fateshifter #3 -> Left
= p0 board Aminatou, the Fateshifter; Hill Giant; Sol Ring
= p1 board Serra Angel
= p2 board Memnite
## Mystic Barrier
p0: Memnite
p0 hand: Mystic Barrier
p1: Hill Giant
p2: Runeclaw Bear
p0 cast Mystic Barrier -> Left
to p1 main
attack Hill Giant at p2
= life 20 20 17
to p2 main
attack Runeclaw Bear at p0
= life 18 20 17
---
p0 hand: Mystic Barrier; Shock
p1: Memnite
p1 life: 2
p2: Hill Giant
p0: Runeclaw Bear
p0 cast Mystic Barrier -> Left
p0 cast Shock -> p1
attack Runeclaw Bear at p2
= life 20 0 18
## Expropriate
p0 hand: Expropriate
p1: Hill Giant; Memnite
p2: Serra Angel
p0 cast Expropriate -> mode 1; mode 2; mode 2; Hill Giant; Serra Angel
= p0 board Hill Giant; Serra Angel
= p0 exile Expropriate
to upkeep
to p0 main
= p1 library 20
---
p0 hand: Expropriate; Shock
p1: Hill Giant
p1 life: 2
p2: Serra Angel
p0 cast Shock -> p1
p0 cast Expropriate -> mode 2; mode 2; Serra Angel
= p0 board has Serra Angel
## Head Games
p0 hand: Head Games
p1 hand: Hill Giant; Shock
p1 library: Forest; Memnite
p2:
p0 cast Head Games -> p1; Forest; Memnite
= p1 hand Forest; Memnite
= p1 library 22
## Possibility Storm
p0: Possibility Storm
p1 hand: Hill Giant
p1 library: Shock; Memnite; Forest
p2:
start: p1 main
p1 cast Hill Giant -> Memnite
= p1 board Memnite
= p1 exile none
= p1 library 23
= p1 top Forest
## Hunted Dragon
p0 hand: Hunted Dragon
p1:
p2:
p0 cast Hunted Dragon -> p2
= p2 count Knight 3
= p1 count Knight 0
## Zurzoth, Chaos Rider
p0: Zurzoth, Chaos Rider
p1:
p2 hand: Opt
start: p1 main
p2 cast Opt
= p0 count Devil 2
to p2 main
= p0 count Devil 2
## Gahiji, Honored One
p0: Gahiji, Honored One; Memnite
p1: Hill Giant
p2: Runeclaw Bear
attack Memnite at p2
= life 20 20 17
to p1 main
attack Hill Giant at p2
= life 20 20 12
to p2 main
attack Runeclaw Bear at p0
= life 18 20 12
## Marchesa's Decree
p0: Marchesa's Decree
p1: Hill Giant; Memnite
p2:
start: p1 main
attack Hill Giant at p0; Memnite at p2
= life 17 19 19
---
p0 hand: Marchesa's Decree
p0 life: 2
p1 hand: Shock
p2:
p0 cast Marchesa's Decree
to p1 main
p1 cast Shock -> p0
to p1 end
= p1 hand Wastes; Wastes
## Entrapment Maneuver
p0 hand: Entrapment Maneuver
p1: Hill Giant; Craw Wurm; Memnite
p2:
start: p1 main
attack Hill Giant at p2; Craw Wurm at p2 ...
p0 cast Entrapment Maneuver -> p1; Craw Wurm
= p0 count Soldier 4
= p1 board Hill Giant; Memnite
## Xantcha, Sleeper Agent
p0 hand: Xantcha, Sleeper Agent
p1:
p2:
p0 cast Xantcha, Sleeper Agent -> p1
= p1 board Xantcha, Sleeper Agent
p0 activate Xantcha, Sleeper Agent
= life 20 18 20
= p0 hand Wastes
p2 activate Xantcha, Sleeper Agent
= life 20 16 20
= p2 hand Wastes
to p1 main2
= life 20 16 15
## Shai-Hulud
p0 hand: Shai-Hulud
p0 library: 4 Forest
p1: Sol Ring; Glorious Anthem
p2: Sol Ring
p0 cast Shai-Hulud -> Forest; Forest
= p1 board none
= p0 library 22
## From the Ashes
p0 hand: From the Ashes
p1 lands: 2 Aether Hub
p1 library: 3 Forest
p2 lands: Aether Hub; Island
p2 library: 2 Island
p0 cast From the Ashes -> Forest; Forest; Island
= p1 library 21
= p2 library 21
= p1 graveyard Aether Hub; Aether Hub
## Curse of Verbosity
p0 hand: Curse of Verbosity
p1: Memnite
p2:
p0 cast Curse of Verbosity -> p2
to p1 main
attack Memnite at p2
= p0 hand Wastes
= p1 hand Wastes; Wastes
## Grenzo's Rebuttal
p0: Hill Giant
p0 lands: 6 Mountain
p0 hand: Grenzo's Rebuttal
p1: Craw Wurm; Sol Ring; Memnite
p1 lands: 2 Forest
p2: Serra Angel
p2 lands: Island
p0 cast Grenzo's Rebuttal -> Sol Ring; Craw Wurm; Hill Giant
= p1 board Memnite
= p2 board none
= p0 board Ogre
## Disciple of Caelus Nin
p0: Memnite
p0 lands: 5 Plains
p0 hand: Disciple of Caelus Nin
p1 lands: 5 Forest
p1: Hill Giant
p2: Serra Angel; Sol Ring
p2 lands: Island
p0 cast Disciple of Caelus Nin -> Memnite; Hill Giant; Serra Angel; Island
= p0 board Disciple of Caelus Nin; Memnite
= p1 board Hill Giant
= p2 board Serra Angel
to p1 main
## Tromokratis
p0: Tromokratis
p1: Hill Giant
p2: Memnite; Ornithopter
attack Tromokratis at p2 | Memnite blocks Tromokratis; Ornithopter blocks Tromokratis
= life 20 20 20
## Arena
p0: Arena; Hill Giant
p1: Memnite; Craw Wurm
p2: Serra Angel
p0 activate Arena -> p1; Hill Giant; Memnite
= p1 board Craw Wurm
= Hill Giant tapped
= Hill Giant damage 1
## Echo Chamber
p0: Echo Chamber
p1: Memnite; Craw Wurm
p2: Serra Angel
p0 activate Echo Chamber -> p1; Memnite
= p0 board Echo Chamber; Memnite
to p0 end
= p0 board Echo Chamber
## Sheltering Prayers
p0: Sheltering Prayers
p0 lands: Forest; Plains
p0 hand: Stone Rain
p1 lands: 3 Island
p2 lands: 4 Swamp
= Island has shroud
= Swamp lacks shroud
= Forest has shroud
## Second Sunrise
p0: Memnite
p0 graveyard: Hill Giant
p0 hand: Second Sunrise; Pyroclasm; Shatter
p1: Runeclaw Bear; Sol Ring
p1 graveyard: Serra Angel
p2: Craw Wurm
p0 cast Pyroclasm
p0 cast Shatter -> Sol Ring
p0 cast Second Sunrise
= p0 board Memnite
= p1 board Runeclaw Bear; Sol Ring
= p2 board Craw Wurm
## Custodi Squire
p0 graveyard: Hill Giant; Sol Ring; Shock; Memnite
p0 hand: Custodi Squire
p1:
p2:
p0 cast Custodi Squire -> Hill Giant; Sol Ring; Memnite
= p0 hand Hill Giant; Memnite; Sol Ring
---
p0 graveyard: Hill Giant; Sol Ring; Shock; Memnite
p0 hand: Custodi Squire
p1:
p2:
p0 cast Custodi Squire -> Hill Giant; Sol Ring; Sol Ring
= p0 hand Sol Ring
## Unstable Glyphbridge
p0: Memnite; Hill Giant
p0 hand: Unstable Glyphbridge
p1: Runeclaw Bear; Ornithopter; Craw Wurm
p2: Serra Angel
p0 cast Unstable Glyphbridge -> Ornithopter
= p0 board Memnite; Unstable Glyphbridge
= p1 board Ornithopter
= p2 board none
## Furygale Flocking
p0 hand: Furygale Flocking
p1:
p2:
p0 cast Furygale Flocking
= p0 count Elemental 4
to main2
= life 20 14 14
## Teyo, Geometric Tactician
p0: Teyo, Geometric Tactician (loyalty 3)
p1: Hill Giant
p2: Runeclaw Bear
p0 activate Teyo, Geometric Tactician #2 -> Left
to p1 main
attack Hill Giant at p2
= life 20 20 17
to p2 main
attack Runeclaw Bear at p0
= life 18 20 17
## Lukka, Coppercoat Outcast
p0: Lukka, Coppercoat Outcast (loyalty 7); Hill Giant; Memnite
p1:
p2:
p0 activate Lukka, Coppercoat Outcast #3
= life 20 16 16
## Smuggler's Share
p0: Smuggler's Share
p1 hand: Divination; Forest; Rampant Growth
p1 library: Wastes; Shock; Shock; Forest
p2:
to p1 main
p1 cast Divination
p1 play Forest
p1 cast Rampant Growth -> Forest
to p1 end
= p0 hand Wastes
= p0 count Treasure 1
to p2 end
= p0 hand Wastes
= p0 count Treasure 1
## Alhammarret, High Arbiter
p0 hand: Alhammarret, High Arbiter; Shock
p1 hand: Shock; Forest
p2 hand: Lightning Bolt
p0 cast Alhammarret, High Arbiter -> Shock
= p1 cant cast Shock
= p2 can cast Lightning Bolt
= p0 can cast Shock
## Giant Oyster
p0: Giant Oyster
p0 hand: Boomerang
p1: Hill Giant (tapped)
p2:
p0 activate Giant Oyster -> Hill Giant
to p1 main
= Hill Giant tapped
to p2 main
to p0 main -> Giant Oyster
= Hill Giant 2/2
p0 cast Boomerang -> Giant Oyster
= Hill Giant 3/3
to p1 main
= Hill Giant untapped
## Memory Vessel
p0: Memory Vessel
p1 hand: Shock
p1 library: Hill Giant
p2 library: Memnite
p2 hand: Shock
p0 activate Memory Vessel
= p1 library 14
= p1 cant cast Shock
to p1 main
p1 cast Hill Giant
= p1 board Hill Giant
= p1 cant cast Shock
to p2 main
to p0 main
= p1 can cast Shock
= p2 cant cast Memnite
## Infernal Offering
p0: Memnite
p0 hand: Infernal Offering
p1: Hill Giant; Ornithopter
p2 graveyard: Serra Angel; Shock
p0 cast Infernal Offering -> p1; Ornithopter; p2
= p0 board Memnite
= p1 board Hill Giant
= p2 board Serra Angel
= p0 hand Wastes; Wastes
= p1 hand Wastes; Wastes
= p2 hand none
## Flamescroll Celebrant
p0 hand: Flamescroll Celebrant; Shock
p1: Jace Beleren (loyalty 3)
p1 hand: Shock
p2 hand: Shock
start: p1 main
p0 cast Revel in Silence
= p1 cant cast Shock
= p2 cant cast Shock
= p1 cant activate Jace Beleren
= p0 can cast Shock
= p0 exile Flamescroll Celebrant
---
p0: Flamescroll Celebrant
p1: Prodigal Pyromancer; Sol Ring
p2:
p1 activate Sol Ring
p1 activate Prodigal Pyromancer -> p2
= life 20 19 19
## Hans Eriksson
p0: Hans Eriksson
p0 library: Hill Giant
p1:
p2: Jace Beleren (loyalty 3)
attack Hans Eriksson at p2 -> Jace Beleren
= life 20 20 19
= p2 graveyard Jace Beleren
= p0 board Hans Eriksson; Hill Giant
---
p0: Hans Eriksson
p0 library: Hill Giant
p1:
p2: Jace Beleren (loyalty 3)
attack Hans Eriksson at p2 -> p2
= life 20 20 16
## Oracle en-Vec
p0: Oracle en-Vec
p1: Hill Giant; Memnite; Ornithopter (tapped)
p2: Craw Wurm
p0 activate Oracle en-Vec -> p1; Hill Giant
to p1 main
= p1 cant attack Memnite
= p1 can attack Hill Giant
to p1 end
= p1 board Hill Giant; Memnite; Ornithopter
to p2 main
= p2 can attack Craw Wurm
to p0 main
to p1 main
= p1 can attack Memnite
## Master of Ceremonies
p0: Master of Ceremonies
p1:
p2:
start: p2 main
to p0 upkeep -> mode 1; mode 2
= p0 count Treasure 1
= p0 count Citizen 1
= p1 count Treasure 1
= p2 count Citizen 1
= p2 count Treasure 0
## Reidane, God of the Worthy
p0: Reidane, God of the Worthy
p1 lands: 5 Plains
p1 hand: Wrath of God; Holy Day; Snow-Covered Plains
p2:
start: p1 main
= p1 cant cast Wrath of God
= p1 can cast Holy Day
p1 play Snow-Covered Plains
= Snow-Covered Plains tapped
## Nathan Drake, Treasure Hunter
p0: Nathan Drake, Treasure Hunter
p0 library: Shock
p1 library: Hill Giant
p2 library: Serra Angel
attack Nathan Drake, Treasure Hunter at p1 -> Serra Angel; Serra Angel
= p0 board Nathan Drake, Treasure Hunter; Serra Angel
= p1 exile Hill Giant
= p0 exile Shock
## Teferi, Who Slows the Sunset
p0: Teferi, Who Slows the Sunset (loyalty 7); Sol Ring (tapped)
p1: Memnite (tapped)
p2: Hill Giant (tapped)
p0 activate Teferi, Who Slows the Sunset #3
to p1 main
= Sol Ring untapped
= Hill Giant tapped
= p0 hand Wastes
to p2 main
= p0 hand Wastes; Wastes
## Midnight Crusader Shuttle
p0: Midnight Crusader Shuttle; Hill Giant
p1: Craw Wurm; Memnite
p2: Serra Angel
p0 activate Midnight Crusader Shuttle -> Hill Giant
attack Midnight Crusader Shuttle at p1 -> mode 1; Memnite
= p1 board Craw Wurm
= p2 board Serra Angel
---
p0: Midnight Crusader Shuttle; Hill Giant
p1: Craw Wurm; Memnite (tapped)
p2: Serra Angel
p0 activate Midnight Crusader Shuttle -> Hill Giant
attack Midnight Crusader Shuttle at p1 -> mode 2; Craw Wurm
= p0 board Craw Wurm; Hill Giant; Midnight Crusader Shuttle
= Craw Wurm tapped
to p1 main
= p1 board Craw Wurm; Memnite
## Dauthi Voidwalker
p0: Dauthi Voidwalker
p0 hand: Murder; Shock
p1: Hill Giant
p1 hand: Shock
p2 hand: Shock
p0 cast Murder -> Hill Giant
= p1 exile Hill Giant
p2 cast Shock -> p1
= p2 exile Shock
p0 cast Shock -> p1
= p0 graveyard Murder; Shock
p0 activate Dauthi Voidwalker -> Hill Giant
p0 cast Hill Giant
= p0 board Hill Giant
to p1 main
= p0 cant cast Shock
## Ojer Axonil, Deepest Might
p0: Ojer Axonil, Deepest Might; Prodigal Pyromancer
p1: Craw Wurm; Prodigal Pyromancer
p2:
p0 activate Prodigal Pyromancer -> p2
= life 20 20 16
p1 activate Prodigal Pyromancer -> p2
= life 20 20 15
---
p0: Ojer Axonil, Deepest Might; Prodigal Pyromancer
p1: Craw Wurm
p2:
p0 activate Prodigal Pyromancer -> Craw Wurm
= Craw Wurm damage 1
## Angelic Arbiter
p0: Angelic Arbiter
p1: Hill Giant
p1 hand: Shock
p2: Craw Wurm
p2 hand: Shock
start: p1 main
p2 cast Shock -> p1
= p1 can attack Hill Giant
attack Hill Giant at p2
= life 20 18 17
= p1 cant cast Shock
to p2 main
= p2 can attack Craw Wurm
p1 cast Shock -> p2
= p2 can attack Craw Wurm
## Soul Partition
p0 hand: Soul Partition
p1: Hill Giant
p1 lands: 5 Mountain
p2:
p0 cast Soul Partition -> Hill Giant
to p1 main
= p1 cant cast Hill Giant
to p2 main
= p0 cant cast Hill Giant
---
p0: Hill Giant
p0 lands: 4 Mountain; 2 Plains
p0 hand: Soul Partition
p1:
p2:
p0 cast Soul Partition -> Hill Giant
p0 cast Hill Giant
= p0 board Hill Giant
## Tomik, Distinguished Advokist
p0: Tomik, Distinguished Advokist
p0 hand: Stone Rain
p1 hand: Stone Rain
p2 lands: 3 Forest
start: p1 main
= p1 cant cast Stone Rain
to p2 main
to p0 main
= p0 can cast Stone Rain
## Kytheon, Hero of Akros
p0: Kytheon, Hero of Akros; Memnite; Hill Giant
p1:
p2:
attack Kytheon, Hero of Akros at p1; Memnite at p2; Hill Giant at p1
= p0 board Gideon, Battle-Forged; Hill Giant; Memnite
## Decoy Gambit
p0 hand: Decoy Gambit
p1: Hill Giant
p2: Serra Angel
p0 cast Decoy Gambit -> Hill Giant; Serra Angel; 1:yes; 2:no
= p1 board Hill Giant
= p2 hand Serra Angel
= p0 hand Wastes
## Guff Rewrites History
p0: Memnite
p0 hand: Guff Rewrites History
p1: Hill Giant
p2: Serra Angel; Glorious Anthem
p0 cast Guff Rewrites History -> Memnite; Hill Giant; Serra Angel; 0:Memnite; 1:Hill Giant; none
= p0 board Memnite
= p1 board Hill Giant
= p2 board Glorious Anthem
= p2 exile Serra Angel
## Rootweaver Druid
p0 hand: Rootweaver Druid
p1 library: Mountain; Island; Swamp
p1 lands: Plains
p2 library: Forest
p0 cast Rootweaver Druid -> 1:yes; Mountain; Island; Swamp; Mountain; 2:no
= p0 count Mountain 5
= p1 count Island 1
= p1 count Swamp 1
= p1 count Mountain 0
= p2 library 21
## Ashiok, Nightmare Muse
p0: Ashiok, Nightmare Muse (loyalty 5)
p1: Hill Giant
p1 hand: Shock
p2 hand: Shock
p0 activate Ashiok, Nightmare Muse #2 -> Hill Giant; Shock
= p1 hand Hill Giant
= p1 exile Shock
= p2 hand Shock
---
p0: Ashiok, Nightmare Muse (loyalty 8)
p0 exile: Craw Wurm
p1 exile: Hill Giant
p2 exile: Serra Angel; Memnite
p0 activate Ashiok, Nightmare Muse #3 -> Hill Giant; Serra Angel; Memnite
= p0 board Ashiok, Nightmare Muse; Hill Giant; Memnite; Serra Angel
## Kotose, the Silent Spider
p0 hand: Kotose, the Silent Spider
p1 graveyard: Shock; Memnite
p1 hand: Shock; Forest
p1 library: Wastes; Shock
p2 hand: Shock
p0 cast Kotose, the Silent Spider -> Shock; Shock; Shock
= p1 exile Shock; Shock; Shock
= p1 hand Forest
= p2 hand Shock
p0 cast Shock -> p2
= p0 cant cast Shock
## Consuming Aberration
p0: Consuming Aberration
p0 hand: Shock
p0 graveyard: 3 Memnite
p1 graveyard: Memnite
p1 library: Shock; Memnite; Forest; Shock
p2 library: Forest
p0 cast Shock -> p1
= Consuming Aberration 5/5
= p1 top Shock
## Wild Magic Surge
p0 hand: Wild Magic Surge
p1: Hill Giant
p1 library: Shock; Forest; Memnite; Craw Wurm
p2:
p0 cast Wild Magic Surge -> Hill Giant
= p1 board Memnite
= p1 graveyard Hill Giant
= p1 top Craw Wurm
## Aerial Extortionist
p0 hand: Aerial Extortionist
p1: Hill Giant
p2:
p0 cast Aerial Extortionist -> Hill Giant
to p1 main
p1 cast Hill Giant
= p1 board Hill Giant
= p0 hand Wastes
## Call for Aid
p0 hand: Call for Aid
p1: Hill Giant (tapped)
p2:
p0 cast Call for Aid -> p1
= p0 board Hill Giant
attack Hill Giant at p2
= life 20 20 17
to p1 main
= p1 board Hill Giant
---
p0: Memnite
p0 hand: Call for Aid; Shock
p1: Hill Giant
p2 life: 2
p0 cast Call for Aid -> p1
= p0 can attack Memnite
p0 cast Shock -> p2
= p0 cant attack Memnite
## Jace, Reality Sculptor
p0: Jace, Reality Sculptor (loyalty 4)
p1: Craw Wurm; Hill Giant
p2:
p0 activate Jace, Reality Sculptor #2
to p1 main
attack Craw Wurm at p0; Hill Giant at p2
= life 19 20 17
to p2 main
to p0 main
to p1 main
attack Craw Wurm at p0
= life 13 20 17
## Collision of Realms
p0: Memnite
p0 hand: Collision of Realms
p1: Hill Giant
p2: Sol Ring
p2 library: Craw Wurm
p0 cast Collision of Realms
= p0 board Memnite
= p1 board Hill Giant
= p2 board Sol Ring
## Shape Anew
p0 hand: Shape Anew
p1: Memnite
p1 library: Shock; Forest; Sol Ring
p2: Ornithopter
p0 cast Shape Anew -> Memnite
= p1 board Sol Ring
= p1 graveyard Memnite
= p1 library 22
## Natural Balance
p0 lands: 8 Forest
p0 hand: Natural Balance
p1 lands: 2 Forest
p1 library: 4 Forest
p2 lands: 5 Forest
p2 library: Forest
p0 cast Natural Balance -> 0:Forest; 0:Forest; 0:Forest; 0:Forest; 0:Forest; 1:yes; 1:Forest; 1:Forest; 1:Forest
= p0 count Forest 5
= p1 count Forest 5
= p2 count Forest 5
= p1 library 21
## Firestorm Phoenix
p0: Firestorm Phoenix
p0 hand: Shock
p1:
p2:
p0 cast Shock -> Firestorm Phoenix
= p0 hand Firestorm Phoenix
= p0 cant cast Firestorm Phoenix
to p1 main
to p2 main
to p0 main
= p0 can cast Firestorm Phoenix
## Jace, Multiverse Architect
p0: Jace, Multiverse Architect (loyalty 4); Memnite
p1: Hill Giant
p2:
to p1 combat -> no
= p1 can attack Hill Giant
attack Hill Giant at p0
= life 17 20 20
## Jace, Architect of Thought
p0: Jace, Architect of Thought (loyalty 4)
p1: Hill Giant
p2: Runeclaw Bear
p0 activate Jace, Architect of Thought #1
to p1 main
attack Hill Giant at p2
= life 20 20 18
to p2 main
attack Runeclaw Bear at p1
= life 20 19 18
---
p0: Jace, Architect of Thought (loyalty 8)
p0 library: Memnite
p1 library: Hill Giant
p2 library: Serra Angel
p0 activate Jace, Architect of Thought #3 -> Memnite; Hill Giant; Serra Angel; Memnite; Hill Giant; Serra Angel
= p0 board Hill Giant; Memnite; Serra Angel
= p1 library 20
## Ensnared by the Mara
p0 hand: Ensnared by the Mara
p1 library: Forest; Hill Giant
p2 library: Craw Wurm; Shock
p0 cast Ensnared by the Mara -> 1:mode 1; Hill Giant; 2:mode 2
= p0 board Hill Giant
= life 20 20 13
= p2 library 18
## Sycorax Commander
p0 hand: Sycorax Commander
p1 hand: 3 Shock
p2 hand: 2 Shock
p0 cast Sycorax Commander -> 1:mode 1; 2:mode 2
= p1 hand Wastes; Wastes
= p2 hand Shock; Shock
= life 20 20 18
## Kwain, Itinerant Meddler
p0: Kwain, Itinerant Meddler
p1:
p2:
p0 activate Kwain, Itinerant Meddler -> 0:no; 1:yes; 2:no
= life 20 21 20
= p1 hand Wastes
= p0 hand none
## Triple Triad
p0: Triple Triad
p0 library: Hill Giant
p1 library: Memnite
p2 library: Craw Wurm
start: p2 main
to p0 main
p0 cast Memnite
p0 cast Hill Giant
= p0 board Hill Giant; Memnite; Triple Triad
= p0 cant cast Craw Wurm
---
p0: Triple Triad
p0 library: Hill Giant
p1 library: Memnite
p2 library: Craw Wurm
start: p2 main
to p0 main
to p1 main
= p0 cant cast Memnite
= p1 cant cast Memnite
## Reflector Mage
p0 hand: Reflector Mage
p1: Hill Giant
p2 hand: Hill Giant
p0 cast Reflector Mage -> Hill Giant
to p1 main
= p1 cant cast Hill Giant
to p2 main
= p2 can cast Hill Giant
to p0 main
to p1 main
= p1 can cast Hill Giant
## Xanathar, Guild Kingpin
p0: Xanathar, Guild Kingpin
p1 hand: Shock
p1 library: Hill Giant; Memnite
p2 hand: Shock
start: p2 main
to p0 main -> p1
= p1 cant cast Shock
= p2 can cast Shock
p0 cast Hill Giant
p0 cast Memnite
= p0 board Hill Giant; Memnite; Xanathar, Guild Kingpin
to p1 main
= p1 can cast Shock
= p0 cant play Wastes
## Lightstall Inquisitor
p0 hand: Lightstall Inquisitor
p1 hand: Hill Giant
p1 lands: 4 Mountain
p2 hand: Forest
p0 cast Lightstall Inquisitor
= p1 exile Hill Giant
to p1 main
= p1 cant cast Hill Giant
to p2 main
p2 play Forest
= p2 exile none
## Willie Lumpkin, Postman
p0: Willie Lumpkin, Postman
p1: Hill Giant
p2: Craw Wurm
attack Willie Lumpkin, Postman at p1 -> yes
= p0 hand Wastes
= p1 hand Wastes
to p1 main
attack Hill Giant at p2
= life 20 19 17
## Robber of the Rich
p0: Robber of the Rich
p1 hand: Shock
p1 library: Memnite
p2:
attack Robber of the Rich at p1
= p1 exile Memnite
p0 cast Memnite
= p0 board Memnite; Robber of the Rich
---
p0: Robber of the Rich
p1 hand: Shock
p1 library: Memnite
p2:
attack Robber of the Rich at p2
= p1 exile none
= p2 exile none
## Ward of Bones
p0: Ward of Bones; Memnite
p0 lands: 20 Forest
p1: Hill Giant; Craw Wurm
p1 hand: Ornithopter; Shock; Forest
p2 lands: 21 Forest
p2 hand: Forest; Memnite
start: p1 main
= p1 cant cast Ornithopter
= p1 can cast Shock
= p1 can play Forest
to p2 main
= p2 can cast Memnite
= p2 cant play Forest
## Goblin Game
p0 hand: Goblin Game
p1:
p2:
p0 cast Goblin Game -> 3; 1; 1
= life 17 9 9
## Extraction Specialist
p0 hand: Extraction Specialist; Murder
p0 graveyard: Memnite
p1:
p2:
p0 cast Extraction Specialist -> Memnite
to p1 main
to p2 main
to p0 main
= p0 cant attack Memnite
p0 cast Murder -> Extraction Specialist
= p0 can attack Memnite
## Creeping Dread
p0: Creeping Dread
p0 hand: Shock
p1 hand: Opt
p2 hand: Forest
start: p2 main
to p0 upkeep
= life 20 17 20
= p2 hand none
## Siren's Call
p0 hand: Siren's Call
p1: Hill Giant; Memnite (tapped); Wall of Stone
p2:
start: p1 main
p0 cast Siren's Call
to p1 end
= p1 board Hill Giant; Wall of Stone
= p1 graveyard Memnite
## Vault 13: Dweller's Journey
p0: Ornithopter
p0 hand: Vault 13: Dweller's Journey; Disenchant
p1: Hill Giant
p2: Serra Angel; Sol Ring
p0 cast Vault 13: Dweller's Journey -> Ornithopter; Hill Giant; Serra Angel
= p0 board Vault 13: Dweller's Journey
= p1 board none
= p2 board Sol Ring
p0 cast Disenchant -> Vault 13: Dweller's Journey
= p0 board Ornithopter
= p1 board Hill Giant
= p2 board Serra Angel; Sol Ring
---
p0: Ornithopter
p0 hand: Vault 13: Dweller's Journey
p1: Hill Giant
p1 library: 3 Forest
p2: Serra Angel; Sol Ring
p0 cast Vault 13: Dweller's Journey -> Ornithopter; Hill Giant; Serra Angel
to p1 main
to p2 main
to p0 main
to p1 main
to p2 main
to p0 main -> Ornithopter; Serra Angel
= p0 board Ornithopter
= p1 board none
= p1 exile none
= p2 board Serra Angel; Sol Ring
= p1 library 22
## Gonti, Night Minister
p0: Gonti, Night Minister
p1: Memnite
p2 library: Hill Giant
start: p1 main
attack Memnite at p2
= p2 exile face-down
p1 cast Hill Giant
= p1 board Hill Giant; Memnite; Treasure
= p0 count Treasure 0
## Pox
p0 lands: 3 Swamp
p0 hand: Pox
p1: Hill Giant; Memnite; Craw Wurm; Ornithopter
p1 hand: Shock; Forest; Memnite; Shock
p1 lands: 4 Forest
p2 lands: none
p2 life: 10
p0 cast Pox -> 1:Shock; 1:Shock; 1:Hill Giant; 1:Memnite
= life 13 13 6
= p1 hand Forest; Memnite
= p1 board Craw Wurm; Ornithopter
= p1 count Forest 2
= p0 count Swamp 2
## Legion's End
p0 hand: Legion's End
p1: 2 Memnite; Hill Giant
p1 hand: Memnite; Shock
p1 graveyard: Memnite
p2: Ornithopter
p2 hand: Memnite
p0 cast Legion's End -> Memnite
= p1 board Hill Giant
= p1 hand Shock
= p1 graveyard none
= p2 hand Memnite
## Avatar's Wrath
p0: Memnite
p0 hand: Avatar's Wrath
p1: Hill Giant
p2: Craw Wurm
p2 hand: Shock
p0 cast Avatar's Wrath -> Hill Giant
= p1 board Hill Giant
= p2 board none
p0 cast Memnite
to p1 main
to p2 main
= p2 cant cast Craw Wurm
= p2 can cast Shock
to p0 main
to p1 main
to p2 main
p2 cast Craw Wurm
= p2 board Craw Wurm
## Orzhov Advokist
p0: Orzhov Advokist
p1: Hill Giant
p2: Craw Wurm
start: p2 main
to p0 main -> 0:no; 1:yes; 2:no
= Hill Giant +1/+1 2
= Craw Wurm +1/+1 0
to p1 main
attack Hill Giant at p2
= life 20 20 15
to p2 main
attack Craw Wurm at p0
= life 14 20 15
## The Legend of Yangchen
p0: Craw Wurm
p0 hand: The Legend of Yangchen
p1: Hill Giant; Memnite
p2: Serra Angel
p0 cast The Legend of Yangchen -> Hill Giant; Serra Angel
= p0 board Craw Wurm; The Legend of Yangchen
= p1 board Memnite
= p2 board none
## Dream Harvest
p0 hand: Dream Harvest
p1 library: Shock; Craw Wurm; Memnite
p2 library: Serra Angel; Memnite
p0 cast Dream Harvest
= p1 exile Craw Wurm; Shock
= p2 exile Serra Angel
p0 cast Craw Wurm
p0 cast Serra Angel
to p1 main
= p0 cant cast Shock
## Winnowing
p0: Memnite
p0 hand: Winnowing
p1: Hill Giant; Runeclaw Bear; Stone Giant
p2: Craw Wurm; Serra Angel
p0 cast Winnowing -> Hill Giant; Serra Angel
= p0 board Memnite
= p1 board Hill Giant; Stone Giant
= p2 board Serra Angel
## Faerie Slumber Party
p0: Memnite
p0 hand: Faerie Slumber Party
p1: Hill Giant
p2: Sol Ring
p0 cast Faerie Slumber Party
= p0 count Faerie 2
= p1 hand Hill Giant
= p0 hand Memnite
## Mages' Contest
p0 hand: Mages' Contest
p1 hand: Shock
p2:
p1 cast Shock -> p2 ...
p0 cast Mages' Contest -> 0
= life 19 20 20
= p1 graveyard Shock
## Web of Inertia
p0: Web of Inertia
p1: Hill Giant
p1 graveyard: Shock
p2: Craw Wurm
to p1 combat -> no
attack Hill Giant at p2
= life 20 20 17
to p2 combat
attack Craw Wurm at p1
= life 20 14 17
---
p0: Web of Inertia
p1: Hill Giant
p1 graveyard: Shock
p2:
to p1 combat -> yes
= p1 exile Shock
attack Hill Giant at p0
= life 17 20 20
## Cait, Cage Brawler
p0: Cait, Cage Brawler
p0 hand: Craw Wurm
p1 hand: Memnite
p2 hand: Shock
attack Cait, Cage Brawler at p1 -> Craw Wurm; Memnite
= Cait, Cage Brawler +1/+1 2
= p0 hand Wastes
= p1 hand Wastes
= p2 hand Shock
## Wave of Vitriol
p0 hand: Wave of Vitriol
p1: Sol Ring; Hill Giant
p1 lands: Aether Hub
p1 library: 2 Forest
p2: Glorious Anthem
p2 library: Forest
p0 cast Wave of Vitriol -> yes; Forest
= p1 board Hill Giant
= p1 count Forest 1
= p1 library 21
= p2 board none
= p2 library 21
## Tahngarth, First Mate
p0: Tahngarth, First Mate (tapped)
p1: Memnite
p2:
start: p1 main
attack Memnite at p2 -> yes; p2
= life 20 20 14
= p0 board Tahngarth, First Mate
## Whispersteel Dagger
p0: Hill Giant; Whispersteel Dagger (on Hill Giant)
p1 graveyard: Serra Angel; Shock; Craw Wurm
p2 graveyard: Memnite
attack Hill Giant at p1
= life 20 15 20
= p0 cant cast Memnite
= p0 cant cast Shock
p0 cast Serra Angel
= p0 cant cast Craw Wurm
= p0 board has Serra Angel
## Sudden Salvation
p0 hand: Sudden Salvation; Murder; Murder
p1: Hill Giant; Craw Wurm
p2 graveyard: Serra Angel
p0 cast Murder -> Hill Giant
p0 cast Murder -> Craw Wurm
p0 cast Sudden Salvation -> Hill Giant; Craw Wurm
= p1 board Craw Wurm; Hill Giant
= Hill Giant tapped
= p0 hand Wastes
## Stronghold Gambit
p0 hand: Stronghold Gambit; Craw Wurm
p1 hand: Memnite; Hill Giant
p2 hand: Shock
p0 cast Stronghold Gambit -> Hill Giant
= p1 board Hill Giant
= p0 hand Craw Wurm
= p2 hand Shock
## Crashing Boars
p0: Crashing Boars
p1: Hill Giant; Memnite
p2: Ornithopter
attack Crashing Boars at p1 -> Memnite
= p1 graveyard Memnite
= life 20 20 20
## Phyresis Outbreak
p0: Memnite
p0 hand: Phyresis Outbreak
p1: Hill Giant; Memnite
p2: Serra Angel
p0 cast Phyresis Outbreak
= p1 poison 1
= p0 poison 0
= p0 board Memnite
= p1 board Hill Giant
= Serra Angel 3/3
## Rocco, Street Chef
p0: Rocco, Street Chef
p1 library: Forest
p2 library: Memnite; Shock
to p0 end
= p1 exile Forest
to p1 main
p1 play Forest -> Rocco, Street Chef
= p0 count Food 1
= Rocco, Street Chef +1/+1 1
= p1 cant cast Memnite
to p2 main
p2 cast Memnite -> Rocco, Street Chef
= p0 count Food 2
## Seize the Spotlight
p0 hand: Seize the Spotlight
p1: Hill Giant (tapped); Memnite
p2: Serra Angel
p0 cast Seize the Spotlight -> 1:mode 1; 2:mode 2; Hill Giant
= p0 board Hill Giant; Treasure
= Hill Giant untapped
= p0 hand Wastes
= p2 board Serra Angel
to p1 main
= p1 board Hill Giant; Memnite
## Nicol Bolas, God-Pharaoh
p0: Nicol Bolas, God-Pharaoh (loyalty 12); Memnite
p1: Hill Giant; Sol Ring
p2: Serra Angel
p0 activate Nicol Bolas, God-Pharaoh #4
= p0 board Memnite
= p1 board none
= p2 board none
---
p0: Nicol Bolas, God-Pharaoh (loyalty 7)
p1 hand: Hill Giant; Shock; Forest
p2 hand: Shock
p0 activate Nicol Bolas, God-Pharaoh #2 -> Hill Giant; Shock
= p1 hand Forest
= p2 hand none
= p2 exile Shock
---
p0: Nicol Bolas, God-Pharaoh (loyalty 7)
p1 library: Forest; Hill Giant; Shock
p2:
p0 activate Nicol Bolas, God-Pharaoh #1 -> p1
= p1 exile Forest; Hill Giant
p0 cast Hill Giant
= p0 board Hill Giant; Nicol Bolas, God-Pharaoh
## Plague Reaver
p0: Plague Reaver; Memnite
p0 hand: 2 Shock
p1: Hill Giant
p2:
p0 activate Plague Reaver -> p2
= p0 board Memnite
to p1 main
= p2 board none
to p2 main
= p2 board Plague Reaver
to p2 end
= p0 board Memnite
## Windfall
p0 hand: Windfall; Shock
p1 hand: 3 Shock
p2:
p0 cast Windfall
= p0 hand Wastes; Wastes; Wastes
= p1 hand Wastes; Wastes; Wastes
= p2 hand Wastes; Wastes; Wastes
## Battle Angels of Tyr
p0: Battle Angels of Tyr
p1 hand: 2 Shock
p1 life: 30
p2 lands: 21 Forest
attack Battle Angels of Tyr at p1 -> p2
= p0 hand Wastes
= p0 count Treasure 1
= life 23 26 16
---
p0: Battle Angels of Tyr
p0 hand: Shock
p1:
p2 life: 2
p0 cast Shock -> p2
attack Battle Angels of Tyr at p1
= p0 board Battle Angels of Tyr
= life 20 16 0
## Dance of the Dead
p0 hand: Dance of the Dead; Disenchant
p1 graveyard: Hill Giant
p2:
p0 cast Dance of the Dead -> Hill Giant
= p0 board Dance of the Dead; Hill Giant
= Hill Giant 4/4
= Hill Giant tapped
p0 cast Disenchant -> Dance of the Dead
= p0 board none
= p1 graveyard Hill Giant
## Prisoner's Dilemma
p0 hand: Prisoner's Dilemma
p1:
p2:
p0 cast Prisoner's Dilemma -> 1:mode 1; 2:mode 2
= life 20 8 20
---
p0 hand: Prisoner's Dilemma
p1:
p2:
p0 cast Prisoner's Dilemma -> 1:mode 2; 2:mode 2
= life 20 12 12
## Shredder, Shadow Master
p0: Shredder, Shadow Master
p1:
p2:
attack Shredder, Shadow Master at p1
= p0 board Shredder, Shadow Master
## Champions of Minas Tirith
p0 hand: Champions of Minas Tirith
p1: Hill Giant
p2: Craw Wurm
p0 cast Champions of Minas Tirith
to p1 combat -> no
attack Hill Giant at p2
= life 20 20 17
## Vren, the Relentless
p0: Vren, the Relentless
p0 hand: Shock; Shock
p1: Runeclaw Bear
p2: Runeclaw Bear
p0 cast Shock -> Runeclaw Bear
= p1 exile Runeclaw Bear
to end
= p0 count Rat 2
## Kibo, Uktabi Prince
p0: Kibo, Uktabi Prince
p1: Sol Ring; Memnite
p2:
p0 activate Kibo, Uktabi Prince
= p0 count Banana 1
= p1 count Banana 1
= p2 count Banana 1
to p1 main
to p2 main
to p0 main
attack Kibo, Uktabi Prince at p1 -> Sol Ring
= p1 board Banana; Memnite
= Kibo, Uktabi Prince +1/+1 1
## Intellectual Offering
p0: Memnite (tapped)
p0 hand: Intellectual Offering
p1: Hill Giant (tapped)
p2: Serra Angel (tapped)
p0 cast Intellectual Offering -> p1; p2
= p1 hand Wastes; Wastes; Wastes
= p0 hand Wastes; Wastes; Wastes
= p2 hand none
= Memnite untapped
= Hill Giant tapped
= Serra Angel untapped
## Rem Karolus, Stalwart Slayer
p0: Rem Karolus, Stalwart Slayer; Memnite
p0 hand: Shock
p1 hand: Pyroclasm
p2: Craw Wurm
p0 cast Shock -> p1
= life 20 17 20
to p1 main
p1 cast Pyroclasm
= p0 board Memnite; Rem Karolus, Stalwart Slayer
= Craw Wurm damage 3
## Angel's Trumpet
p0: Angel's Trumpet; Hill Giant
p1: Memnite; Craw Wurm
p2: Ornithopter
start: p1 main
attack Craw Wurm at p2
to p1 end
= life 20 19 14
= Memnite tapped
= Craw Wurm untapped
= Ornithopter untapped
## Trepanation Blade
p0: Hill Giant; Trepanation Blade (on Hill Giant)
p1 library: Shock; Memnite; Forest; Shock
p2:
attack Hill Giant at p1
= life 20 14 20
= p1 graveyard Forest; Memnite; Shock
= p1 top Shock
## Dead Man's Chest
p0 hand: Dead Man's Chest; Murder
p1: Hill Giant
p1 library: Memnite; Shock; Forest; Craw Wurm
p2:
p0 cast Dead Man's Chest -> Hill Giant
p0 cast Murder -> Hill Giant
= p1 top Craw Wurm
p0 cast Memnite
= p0 board Memnite
to p1 main
p0 cast Shock -> p2
= p0 cant play Forest
## Dawnbreak Reclaimer
p0: Dawnbreak Reclaimer
p0 graveyard: Memnite; Craw Wurm
p1 graveyard: Hill Giant
p2 graveyard: Serra Angel
to p0 end -> Hill Giant; Memnite; yes
= p0 board Dawnbreak Reclaimer; Memnite
= p1 board Hill Giant
= p2 board none
## Sarkhan the Mad
p0: Sarkhan the Mad (loyalty 7); Shivan Dragon
p1: Hill Giant
p2:
p0 activate Sarkhan the Mad #2 -> Hill Giant
= p1 board Dragon
= p0 board Sarkhan the Mad; Shivan Dragon
## Fear of Abduction
p0: Memnite
p0 hand: Fear of Abduction; Murder
p1: Hill Giant
p2: Serra Angel
p0 cast Fear of Abduction -> Serra Angel
= p2 exile Serra Angel
p0 cast Murder -> Fear of Abduction
= p2 hand Serra Angel
= p0 hand Memnite
= p1 board Hill Giant
## Suncleanser
p0 hand: Suncleanser; Murder
p1: Hill Giant (+1/+1 2)
p1 hand: Battlegrowth; Battlegrowth
p2:
p0 cast Suncleanser -> mode 1; Hill Giant
= Hill Giant 3/3
p1 cast Battlegrowth -> Hill Giant
= Hill Giant 3/3
p0 cast Murder -> Suncleanser
p1 cast Battlegrowth -> Hill Giant
= Hill Giant 4/4
## Oath of Ghouls
p0: Oath of Ghouls
p0 graveyard: 2 Memnite
p1 graveyard: Hill Giant; Shock
p2:
to p1 upkeep -> yes; Hill Giant
= p1 hand Hill Giant
to p2 upkeep
= p2 hand none
## Suppress
p0 hand: Suppress
p1 hand: Shock; Hill Giant
p2 hand: Shock
p0 cast Suppress -> p1
= p1 hand none
= p2 hand Shock
to p0 end
= p1 hand none
to p1 end
= p1 hand Hill Giant; Shock; Wastes
## Jace, the Mind Sculptor
p0: Jace, the Mind Sculptor (loyalty 12)
p1 hand: Shock; Hill Giant
p2:
p0 activate Jace, the Mind Sculptor #3 -> p1
= p1 library 2
= p1 hand none
= p2 library 20
## The Black Gate
p0: The Black Gate; Hill Giant
p1: Craw Wurm
p1 life: 25
p2: Craw Wurm
p0 activate The Black Gate -> Hill Giant
attack Hill Giant at p1
= life 20 22 20
## Zara, Renegade Recruiter
p0: Zara, Renegade Recruiter
p1 hand: Hill Giant; Shock
p2:
attack Zara, Renegade Recruiter at p1 -> Hill Giant
= p0 board Hill Giant; Zara, Renegade Recruiter
to p0 end
= p1 hand Hill Giant; Shock
= p0 board Zara, Renegade Recruiter
## Khorvath's Fury
p0 hand: Khorvath's Fury; Shock
p1 hand: 2 Shock
p2 hand: 3 Shock
p0 cast Khorvath's Fury -> Friend; Foe; Friend
= p0 hand Wastes; Wastes
= p1 hand Shock; Shock
= p2 hand Wastes; Wastes; Wastes; Wastes
= life 20 18 20
## Dack Fayden, Helping Hand
p0 hand: Dack Fayden, Helping Hand
p0 library: Shock; Hill Giant; Forest; Serra Angel; Memnite
p1:
p2:
p0 cast Dack Fayden, Helping Hand -> p2; p1
= p0 board Dack Fayden, Helping Hand
= p1 board Serra Angel
= p2 board Hill Giant
to p1 main2
= life 20 20 16
## Prowl, Stoic Strategist
p0: Prowl, Stoic Strategist
p1: Hill Giant (tapped)
p2:
attack Prowl, Stoic Strategist at p2 -> Hill Giant
= p1 exile Hill Giant
to p1 main
p1 cast Hill Giant
= p0 hand Wastes
= p1 board Hill Giant
## Syphon Soul
p0 hand: Shock; Syphon Soul
p1:
p2 life: 2
p0 cast Shock -> p2
p0 cast Syphon Soul
= life 22 18 0
## Plaguecrafter
p0 hand: Plaguecrafter
p1: Hill Giant; Memnite
p1 hand: Shock
p2: Sol Ring
p2 hand: Shock; Forest
p0 cast Plaguecrafter -> Memnite; Forest
= p0 board none
= p1 board Hill Giant
= p1 hand Shock
= p2 hand Shock
## Liliana, Dreadhorde General
p0: Liliana, Dreadhorde General (loyalty 9); Memnite
p1: Hill Giant; Craw Wurm; Sol Ring; Jace Beleren (loyalty 3)
p1 lands: 3 Forest
p2: Serra Angel; Glorious Anthem
p2 lands: none
p0 activate Liliana, Dreadhorde General #3 -> Sol Ring; Hill Giant; Forest; Jace Beleren
= p1 board Hill Giant; Jace Beleren; Sol Ring
= p1 count Forest 1
= p2 board Glorious Anthem; Serra Angel
= p0 board Memnite
## Kardur, Doomscourge
p0 hand: Kardur, Doomscourge
p1: Memnite
p2: Hill Giant
p0 cast Kardur, Doomscourge
to p1 main2
to p2 main2
= life 20 17 19
## Maddening Cacophony
p0 hand: Maddening Cacophony
p1:
p2 library: Shock
p0 cast Maddening Cacophony -> kicked
= p0 library 20
= p1 library 10
= p2 library 10
## Summon: Yojimbo
p0 hand: Summon: Yojimbo
p1: Hill Giant (tapped); Memnite
p2: Craw Wurm
p0 cast Summon: Yojimbo -> Hill Giant
= p1 exile Hill Giant
to p1 main
to p2 main
to p0 main
to p1 main
to p2 main
to p0 main
to p1 main
to p2 main
to p0 main
= p0 count Treasure 1
## Lightning, Army of One
p0: Lightning, Army of One
p0 hand: Shock; Shock; Shock
p1: Craw Wurm
p2:
attack Lightning, Army of One at p1
= life 23 17 20
p0 cast Shock -> p1
= life 23 13 20
p0 cast Shock -> p2
= life 23 13 18
p0 cast Shock -> Craw Wurm
= p1 board none
## Plargg and Nassari
p0: Plargg and Nassari
p0 library: Forest; Hill Giant
p1 library: Serra Angel
p2 library: Memnite
start: p2 main
to p0 main -> p1; Serra Angel; Hill Giant; Memnite
= p0 board Hill Giant; Memnite; Plargg and Nassari
= p1 exile Serra Angel
= p0 exile Forest
## Nowhere to Run
p0 hand: Nowhere to Run; Shock
p1: Hill Giant; Slippery Bogle
p2 hand: Shock
p0 cast Nowhere to Run -> Hill Giant
= p1 board Slippery Bogle
= p0 can cast Shock
p0 cast Shock -> Slippery Bogle
= p1 board none
## Gríma, Saruman's Footman
p0: Gríma, Saruman's Footman
p1 library: Forest; Memnite; Shock; Hill Giant
p2:
attack Gríma, Saruman's Footman at p1 -> Shock; p2
= life 20 19 18
= p1 library 23
= p1 top Hill Giant
## Chandra, Awakened Inferno
p0: Chandra, Awakened Inferno (loyalty 6)
p1:
p2:
p0 activate Chandra, Awakened Inferno #1
to p1 main
= life 20 19 20
to p2 main
= life 20 19 19
to p0 main
= life 20 19 19
## Rikku, Resourceful Guardian
p0: Rikku, Resourceful Guardian; Memnite
p1: Hill Giant (+1/+1 1); Ornithopter
p2:
p0 activate Rikku, Resourceful Guardian -> Hill Giant; Memnite
= Hill Giant 3/3
= Memnite 2/2
attack Memnite at p1
= life 20 18 20
## Elder Brain
p0: Elder Brain
p0 hand: Murder
p1 hand: Hill Giant; Forest
p2 hand: Shock
attack Elder Brain at p1
= p1 hand Wastes; Wastes
= p2 hand Shock
p0 cast Murder -> Elder Brain
p0 cast Hill Giant
p0 play Forest
= p0 board Hill Giant
## Consuming Tide
p0: Memnite
p0 hand: Consuming Tide
p1: Hill Giant; Sol Ring; Craw Wurm
p2: Serra Angel
p0 cast Consuming Tide -> Sol Ring
= p0 board Memnite
= p1 board Sol Ring
= p1 hand Craw Wurm; Hill Giant
= p2 board Serra Angel
= p0 hand Wastes
## Jeska, Thrice Reborn
p0: Jeska, Thrice Reborn (loyalty 3); Hill Giant
p1: Craw Wurm
p2:
p0 activate Jeska, Thrice Reborn #1 -> Hill Giant
attack Hill Giant at p2
= life 20 20 11
## Kulrath Knight
p0: Kulrath Knight; Craw Wurm
p1: Hill Giant (-1/-1 1); Memnite
p2:
to p1 main
= p1 cant attack Hill Giant
= p1 can attack Memnite
## Soul Immolation
p0: Craw Wurm
p0 hand: Soul Immolation
p1: Hill Giant; Memnite
p2: Serra Angel
p0 cast Soul Immolation -> 3
= life 20 17 17
= p1 board none
= Serra Angel damage 3
= Craw Wurm -1/-1 3
## Monastery Siege
p0 hand: Monastery Siege
p0: Memnite
p1 hand: Shock; Shock
p1 lands: 3 Mountain
p2: Hill Giant
p2 hand: Shock
p2 lands: Mountain
p0 cast Monastery Siege -> Dragons
p1 cast Shock -> Memnite
= p0 board Monastery Siege
p2 cast Shock -> p1
= life 20 18 20
## Undead Alchemist
p0: Undead Alchemist
p1 library: Hill Giant; Memnite; Shock; Forest; Shock
p2:
attack Undead Alchemist at p1
= life 20 20 20
= p1 exile Hill Giant; Memnite
= p1 graveyard Forest; Shock
= p0 count Zombie 3
## Nuka-Nuke Launcher
p0: Hill Giant; Nuka-Nuke Launcher (on Hill Giant)
p1 hand: Memnite; Shock; Shock
p2 hand: Memnite
attack Hill Giant at p1
= life 20 14 20
p1 cast Shock -> p0
= p1 rad 2
to p1 main
p1 cast Memnite
= p1 rad 4
to p2 main
p2 cast Memnite
= p2 rad 0
p1 cast Shock -> p0
= p1 rad 4
## Davros, Dalek Creator
p0: Davros, Dalek Creator
p0 hand: Lightning Bolt; Shock
p1 hand: Forest
p2 hand: Forest
p0 cast Lightning Bolt -> p1
p0 cast Shock -> p2
to p0 end -> mode 2
= p0 count Dalek 1
= p1 hand none
= p2 hand Forest
= p0 hand none
## Floodpits Drowner
p0: Floodpits Drowner
p1: Hill Giant (stun 1); Memnite
p2:
= p0 activate Floodpits Drowner targets Hill Giant
p0 activate Floodpits Drowner
= p1 board Memnite
= p0 board none
= p1 library 21
= p0 library 21
## Invasion of Amonkhet
p0 hand: Invasion of Amonkhet
p1 hand: Forest; Shock
p2:
p0 cast Invasion of Amonkhet -> p1; Forest
= p0 library 16
= p1 library 17
= p2 library 17
= p1 hand Shock
= p0 hand Wastes
## Archfiend of Spite
p0: Archfiend of Spite
p1: Memnite; Sol Ring
p1 hand: Shock; Shock
p2:
p1 cast Shock -> Archfiend of Spite; yes; Memnite; Sol Ring
= p1 board none
= life 20 20 20
p1 cast Shock -> Archfiend of Spite; no
= life 20 18 20
## The Ur-Sphinx
p0: The Ur-Sphinx
p0 library: Shock
p1 library: Hill Giant
p2 library: Memnite
attack The Ur-Sphinx at p1 -> none; Hill Giant; Memnite
= p0 library 20
= p1 library 20
= p2 library 20
## Winds of Qal Sisma
p0: Craw Wurm
p0 hand: Winds of Qal Sisma
p1: Hill Giant
p2:
p0 cast Winds of Qal Sisma
attack Craw Wurm at p1 | Hill Giant blocks Craw Wurm
= p1 graveyard Hill Giant
= Craw Wurm damage 0
## Angrath, the Flame-Chained
p0: Angrath, the Flame-Chained (loyalty 8)
p1 graveyard: 3 Shock
p2 graveyard: Shock
p0 graveyard: 5 Shock
p0 activate Angrath, the Flame-Chained #2
= life 20 17 19
---
p0: Angrath, the Flame-Chained (loyalty 4)
p1: Memnite; Hill Giant
p1 hand: Shock
p2:
p0 activate Angrath, the Flame-Chained #1
= life 20 18 18
= p1 hand none
## Teferi's Reproach
p0 hand: Teferi's Reproach; Shock
p1: Hill Giant
p1 hand: Shock
p2 hand: Shock
p0 cast Teferi's Reproach -> p1
= p1 board none
= p2 cast Shock targets p0; p2
to p1 main
= p1 board Hill Giant
= p2 can cast Shock
p2 cast Shock -> p1
= life 20 18 20
= p0 exile Teferi's Reproach
## Choice of Damnations
p0 hand: Choice of Damnations
p1: Hill Giant; Memnite; Sol Ring
p1 lands: none
p2: Serra Angel
p0 cast Choice of Damnations -> p1; 1; no; Memnite; Sol Ring
= p1 board Hill Giant
= p2 board Serra Angel
= life 20 20 20
---
p0 hand: Choice of Damnations
p1: Hill Giant; Memnite; Sol Ring
p2: Serra Angel
p0 cast Choice of Damnations -> p1; 5; yes
= life 20 15 20
= p1 board Hill Giant; Memnite; Sol Ring
## Dovin Baan
p0: Dovin Baan (loyalty 7)
p1: Hill Giant (tapped); Memnite (tapped); Craw Wurm (tapped)
p1 lands: none
p2:
p0 activate Dovin Baan #3
to p1 main -> Hill Giant; Memnite
= Hill Giant untapped
= Memnite untapped
= Craw Wurm tapped
---
p0: Dovin Baan (loyalty 3)
p1: Prodigal Pyromancer; Hill Giant
p2:
p0 activate Dovin Baan #1 -> Prodigal Pyromancer
to p2 main
= p1 cant activate Prodigal Pyromancer
to p0 main
= p1 can activate Prodigal Pyromancer
## Over the Top
p0: Memnite
p0 library: Shock; Hill Giant
p0 hand: Over the Top
p1: Sol Ring; Ornithopter
p1 library: Serra Angel; Shock; Craw Wurm
p2:
p2 library: Craw Wurm
p0 cast Over the Top
= p0 board Memnite
= p0 graveyard Over the Top; Shock
= p1 board Ornithopter; Serra Angel; Sol Ring
= p1 graveyard Shock
= p2 board none
## Kaya, Spirits' Justice
p0: Kaya, Spirits' Justice (loyalty 3); Memnite
p1: Hill Giant; Ornithopter
p2: Serra Angel
p0 activate Kaya, Spirits' Justice #3 -> Memnite; Hill Giant; Serra Angel
= p0 board Kaya, Spirits' Justice
= p1 board Ornithopter
= p2 board none
## Vengeful Strangler
p0: Vengeful Strangler
p0 hand: Shock
p1: Hill Giant; Sol Ring
p2: Serra Angel
p0 cast Shock -> Vengeful Strangler; Hill Giant
to p1 main
to p2 main
to p0 main -> Sol Ring
= p1 board Hill Giant
= life 20 19 20
= p2 board Serra Angel
## Cloak and Dagger, Entwined
p0 hand: Cloak and Dagger, Entwined; Murder
p1: Hill Giant
p1 hand: Shock; Forest
p2: Serra Angel
p0 cast Cloak and Dagger, Entwined -> p1; Hill Giant; Shock
= p1 hand Forest
= p1 board Hill Giant
p0 cast Murder -> Cloak and Dagger, Entwined
= p1 hand Forest; Shock
## To the Slaughter
p0 hand: To the Slaughter
p0 graveyard: Shock; Memnite; Forest; Glorious Anthem
p1: Hill Giant; Memnite; Jace Beleren (loyalty 3)
p2: Craw Wurm
p0 cast To the Slaughter -> p1; Memnite
= p1 board Hill Giant
= p2 board Craw Wurm
## Widespread Panic
p0: Widespread Panic
p1 hand: Rampant Growth; Shock
p1 library: Forest
p2:
start: p1 main
p1 cast Rampant Growth -> Forest
= p1 hand none
= p1 top Shock
## Flames of the Blood Hand
p0 hand: Flames of the Blood Hand
p1 hand: Healing Salve; Healing Salve
p2:
p0 cast Flames of the Blood Hand -> p1
p1 cast Healing Salve -> mode 1; p1
= life 20 16 20
p1 cast Healing Salve -> mode 1; p2
= life 20 16 23
## Vulcan Mind-Meld
p0 hand: Vulcan Mind-Meld
p0 library: Hill Giant; Memnite
p1 library: Craw Wurm; Forest; Shock
p2:
p0 cast Vulcan Mind-Meld -> p1
= p0 top Memnite
= p1 top Shock
p0 cast Craw Wurm
p0 play Forest
to p1 main
p1 cast Hill Giant
= p1 board Hill Giant
= p0 board Craw Wurm
## Rohgahh of Kher Keep
p0: Rohgahh of Kher Keep; 2 Kobolds of Kher Keep
p1:
p2:
start: p2 main
to p0 main -> no; p1
= p0 board none
= p1 board Kobolds of Kher Keep; Kobolds of Kher Keep; Rohgahh of Kher Keep
= Rohgahh of Kher Keep tapped
## Winter, Misanthropic Guide
p0: Winter, Misanthropic Guide
p0 graveyard: Shock; Memnite; Forest; Glorious Anthem
p1 hand: 6 Shock
p2:
start: p2 main
to p0 main
= p0 hand Wastes; Wastes; Wastes
## Peace in Our Time
p0: Peace in Our Time
p1: Hill Giant
p2: Craw Wurm
to p1 combat -> no; yes
= Peace in Our Time peace 1
= p1 hand Wastes; Wastes
to p1 main2
= life 20 20 20
to p2 combat -> no
= Peace in Our Time peace 1
= p2 can attack Craw Wurm
## The Scarab God
p0: The Scarab God; 2 Walking Corpse
p0 hand: Murder
p1 graveyard: Hill Giant
p2:
start: p2 main
to p0 main
= life 20 18 18
p0 activate The Scarab God -> Hill Giant
= Hill Giant 4/4
= Hill Giant is Zombie
= p1 exile Hill Giant
p0 cast Murder -> The Scarab God
to p0 end
= p0 hand The Scarab God; Wastes
## Juxtapose
p0: Memnite; Sol Ring
p0 hand: Juxtapose
p1: Hill Giant; Craw Wurm; Darksteel Ingot
p2: Serra Angel
p0 cast Juxtapose -> p1
= p0 board Craw Wurm; Darksteel Ingot
= p1 board Hill Giant; Memnite; Sol Ring
## Shimian Specter
p0: Shimian Specter
p1 hand: Shock; Forest
p1 graveyard: Shock
p1 library: Wastes; Shock
p2 hand: Shock
attack Shimian Specter at p1 -> Shock; Shock; Shock
= p1 exile Shock; Shock; Shock
= p1 hand Forest
= p2 hand Shock
## Gaius van Baelsar
p0 hand: Gaius van Baelsar
p1: Hill Giant; Memnite; Glorious Anthem
p2: Serra Angel
p0 cast Gaius van Baelsar -> mode 2; Memnite
= p0 board none
= p1 board Glorious Anthem; Hill Giant
= p2 board none
## Elkin Lair
p0: Elkin Lair
p1 hand: Hill Giant
p2 hand: Memnite
to p1 main
= p1 exile Hill Giant
to p1 end
= p1 graveyard Hill Giant
to p2 main
p2 cast Memnite
to p2 end
= p2 board Memnite
## Veil of Summer
p0 hand: Veil of Summer
p1: Hill Giant
p1 hand: Murder; Shock
p2: Memnite
p1 cast Murder -> Memnite
p0 cast Veil of Summer
= p0 hand Wastes
= p1 cast Shock targets p0; p1; p2; Hill Giant
---
p0: Memnite
p0 hand: Veil of Summer
p1 hand: Murder; Shock
p1: Hill Giant
p2:
p1 cast Shock -> p2
p0 cast Veil of Summer
= p0 hand none
= p1 cast Murder targets Hill Giant
## Helm of Obedience
p0: Helm of Obedience
p1 library: Shock; Hill Giant; Memnite
p2:
p0 activate Helm of Obedience -> 3; p1
= p0 board Hill Giant
= p1 graveyard Shock
= p1 top Memnite
## Curse of Bounty
p0 hand: Curse of Bounty
p0: Memnite (tapped)
p1: Hill Giant; Sol Ring (tapped)
p2: Ornithopter (tapped)
p0 cast Curse of Bounty -> p2
to p1 main
= Memnite tapped
attack Hill Giant at p2
= Memnite untapped
= Hill Giant untapped
## Tyrant's Choice
p0 hand: Tyrant's Choice
p1: Hill Giant
p2: Serra Angel; Memnite
p0 cast Tyrant's Choice -> mode 1; mode 2; mode 1; Memnite
= p1 board none
= p2 board Serra Angel
= life 20 20 20
---
p0 hand: Tyrant's Choice
p1: Hill Giant
p2:
p0 cast Tyrant's Choice -> mode 1; mode 2; mode 2
= life 20 16 16
= p1 board Hill Giant
## Syphon Mind
p0 hand: Syphon Mind
p1 hand: Shock; Forest
p2:
p0 cast Syphon Mind -> Forest
= p1 hand Shock
= p0 hand Wastes
## Syphon Flesh
p0: Craw Wurm
p0 hand: Syphon Flesh
p1: Hill Giant; Memnite
p2: Serra Angel
p0 cast Syphon Flesh -> Memnite
= p0 count Zombie 2
= p1 board Hill Giant
= p2 board none
## Grave Pact
p0: Grave Pact; Memnite
p0 hand: Shock; Shock
p1: Hill Giant; Runeclaw Bear
p2: Serra Angel
p0 cast Shock -> Memnite; Hill Giant
= p1 board Runeclaw Bear
= p2 board none
p0 cast Shock -> Runeclaw Bear
= p0 board Grave Pact
## Seedborn Muse
p0: Seedborn Muse (tapped); Hill Giant (tapped)
p1: Memnite (tapped)
p2: Ornithopter (tapped)
to p1 upkeep
= Hill Giant untapped
= Memnite untapped
= Ornithopter tapped
## Selvala's Stampede
p0 hand: Selvala's Stampede; Memnite
p0 library: Shock; Hill Giant; Forest; Serra Angel; Craw Wurm
p1:
p2:
p0 cast Selvala's Stampede -> mode 1; mode 2; mode 1; Memnite
= p0 board Hill Giant; Memnite; Serra Angel
= p0 library 23
## Bite of the Black Rose
p0: Memnite
p0 hand: Bite of the Black Rose
p1: Runeclaw Bear
p1 hand: 3 Shock
p2: Hill Giant
p2 hand: Forest
p0 cast Bite of the Black Rose -> mode 1; mode 1; mode 2
= p1 board none
= Hill Giant 1/1
= p0 board Memnite
= p2 hand Forest
---
p0 hand: Bite of the Black Rose
p1: Runeclaw Bear
p1 hand: 3 Shock
p2 hand: Forest
p0 cast Bite of the Black Rose -> mode 1; mode 2; mode 2; Shock; Shock
= p1 board Runeclaw Bear
= p1 hand Shock
= p2 hand none
## Emissary Green
p0: Emissary Green; Memnite
p1:
p2:
attack Emissary Green at p1 -> mode 1; mode 2; mode 2
= p0 count Treasure 2
= Memnite +1/+1 2
= Emissary Green +1/+1 2
## Boldwyr Heavyweights
p0 hand: Boldwyr Heavyweights
p1 library: Hill Giant; Shock
p2 library: Serra Angel; Shock
p0 cast Boldwyr Heavyweights -> yes; no; Hill Giant
= p0 board Boldwyr Heavyweights
= p1 board Hill Giant
= p2 board none
= p2 top Serra Angel
## Hunted Wumpus
p0 hand: Hunted Wumpus; Memnite
p1 hand: Hill Giant; Shock
p2 hand: Serra Angel
p0 cast Hunted Wumpus -> Hill Giant; none
= p0 board Hunted Wumpus
= p1 board Hill Giant
= p2 hand Serra Angel
## Enslaved Horror
p0 hand: Enslaved Horror
p0 graveyard: Craw Wurm
p1 graveyard: Hill Giant; Memnite
p2 graveyard: Serra Angel
p0 cast Enslaved Horror -> Hill Giant; Serra Angel
= p0 board Enslaved Horror
= p1 board Hill Giant
= p2 board Serra Angel
## Peer Pressure
p0: Hill Giant; Stone Giant
p0 hand: Peer Pressure
p1: Hill Giant; Memnite
p2: Hill Giant
p0 cast Peer Pressure -> Giant
= p0 board Hill Giant; Hill Giant; Hill Giant; Stone Giant
= p1 board Memnite
---
p0: Hill Giant
p0 hand: Peer Pressure
p1: Memnite
p2: Stone Giant
p0 cast Peer Pressure -> Giant
= p0 board Hill Giant
= p2 board Stone Giant
## Haunted Angel
p0: Haunted Angel
p0 hand: Murder
p1:
p2:
p0 cast Murder -> Haunted Angel
= p0 exile Haunted Angel
= p0 board none
= p1 board Angel
= p2 board Angel
## Indentured Djinn
p0 hand: Indentured Djinn
p1:
p2:
p0 cast Indentured Djinn -> 3; 0
= p1 hand Wastes; Wastes; Wastes
= p2 hand none
= p0 hand none
## Skyshroud Cutter
p0 hand: Skyshroud Cutter
p0 lands: Forest
p1:
p2:
p0 cast Skyshroud Cutter
= life 20 25 25
## Parallax Wave
p0: Parallax Wave (fade 5)
p0 hand: Disenchant
p1: Hill Giant
p2: Serra Angel
p0 activate Parallax Wave -> Hill Giant
p0 activate Parallax Wave -> Serra Angel
= p1 board none
= p2 board none
p0 cast Disenchant -> Parallax Wave
= p1 board Hill Giant
= p2 board Serra Angel
## Balthor the Defiled
p0: Balthor the Defiled
p0 graveyard: Walking Corpse; Memnite
p1 graveyard: Hill Giant; Serra Angel
p2 graveyard: Vampire Interloper
p0 activate Balthor the Defiled
= p0 board Walking Corpse
= p1 board Hill Giant
= p2 board Vampire Interloper
= p1 graveyard Serra Angel
## Ruin Processor
p0 hand: Ruin Processor
p1 exile: Shock
p2 exile: Memnite
p0 cast Ruin Processor -> yes; Memnite
= life 25 20 20
= p2 graveyard Memnite
= p1 exile Shock
## Bronze Bombshell
p0: Bronze Bombshell
p1 hand: Threaten
p2:
start: p1 main
p1 cast Threaten -> Bronze Bombshell
= life 20 13 20
= p0 graveyard Bronze Bombshell
## Curse of Vitality
p0 hand: Curse of Vitality
p1: Hill Giant
p2:
p0 cast Curse of Vitality -> p2
to p1 main
attack Hill Giant at p2
= life 22 22 17
## Endless Foot Assault
p0: Endless Foot Assault; Memnite
p1:
p2:
attack Memnite at p1
= p0 count Ninja 2
= life 20 18 19
## Wheel of Sun and Moon
p0 hand: Wheel of Sun and Moon; Shock
p1: Hill Giant
p1 hand: Shock
p2 hand: Shock
p0 cast Wheel of Sun and Moon -> p1
p1 cast Shock -> p2
= p1 graveyard none
= p1 library 21
p2 cast Shock -> p1
= p2 graveyard Shock
## Awesome Presence
p0: Hill Giant; Awesome Presence (on Hill Giant)
p1: Memnite; Ornithopter
p1 lands: 2 Forest
p2:
attack Hill Giant at p1
= life 20 17 20
## Pygmy Hippo
p0: Pygmy Hippo
p1 lands: 3 Forest
p2 lands: 5 Forest
attack Pygmy Hippo at p1 -> yes
= life 20 20 20
## Search for Survivors
p0 graveyard: Hill Giant
p0 hand: Search for Survivors
p1:
p2:
p0 cast Search for Survivors
= p0 board Hill Giant
## Council Guardian
p0 hand: Council Guardian
p1:
p2 hand: Shock; Doom Blade
p0 cast Council Guardian -> mode 3; mode 1; mode 3
= p2 cast Shock targets p0; p1; p2
= p2 cast Doom Blade targets Council Guardian
## Split Decision
p0 hand: Split Decision
p1 hand: Shock
p2:
p1 cast Shock -> p2 ...
p0 cast Split Decision -> Shock; mode 1; mode 2; mode 1
= life 20 20 20
---
p0 hand: Split Decision
p1 hand: Shock
p2:
p1 cast Shock -> p2 ...
p0 cast Split Decision -> Shock; mode 2; mode 1; mode 2; p1
= life 20 18 18
## Vault 11: Voter's Dilemma
p0 hand: Vault 11: Voter's Dilemma
p1: Hill Giant
p2: Serra Angel
p0 cast Vault 11: Voter's Dilemma
= p0 count Human 2
to p0 main -> Hill Giant; Serra Angel; Hill Giant
= p1 board none
= p2 board Serra Angel
## Círdan the Shipwright
p0 hand: Círdan the Shipwright
p1 hand: Hill Giant
p2:
p0 cast Círdan the Shipwright -> p0; p0; p0; Hill Giant
= p0 hand Wastes; Wastes; Wastes
= p1 board Hill Giant
= p2 hand none
## Volrath's Curse
p0: Memnite
p0 hand: Volrath's Curse
p1: Hill Giant; Ornithopter
p2:
p0 cast Volrath's Curse -> Hill Giant
to p1 main
= p1 cant attack Hill Giant
= p1 can attack Ornithopter
## Mob Verdict
p0 hand: Mob Verdict
p1: Hill Giant; Serra Angel
p2: Hill Giant
p0 cast Mob Verdict -> p1; p0; p1
= life 20 16 20
= p1 board none
= p2 board Hill Giant
= p0 hand Wastes
## Invasion of Alara
p0 hand: Invasion of Alara
p0 library: Shock; Forest; Memnite; Ornithopter
p1:
p2:
p0 cast Invasion of Alara -> p2; Memnite
= p0 board Invasion of Alara; Memnite
= p0 hand Shock
## You Look Upon the Tarrasque
p0: Hill Giant
p0 hand: You Look Upon the Tarrasque
p1: Memnite; Ornithopter
p2: Serra Angel
p0 cast You Look Upon the Tarrasque -> mode 2; Hill Giant
attack Hill Giant at p1 | Memnite blocks Hill Giant; Ornithopter blocks Hill Giant
= life 20 20 20
= p0 board Hill Giant
## The Motherlode, Excavator
p0 hand: The Motherlode, Excavator
p1 lands: 3 Wasteland; 2 Forest
p2 lands: 5 Wasteland
p0 cast The Motherlode, Excavator -> p1
= p0 energy 3
## Doomsday Excruciator
p0 hand: Doomsday Excruciator
p0 lands: 6 Swamp
p1:
p2:
p0 cast Doomsday Excruciator
= p0 library 6
= p1 library 6
= p2 library 6
to p1 main
= p1 library 5
to p2 main
to p0 main
= p0 library 4
## Stromgald Spy
p0: Stromgald Spy
p1: Ornithopter
p2:
attack Stromgald Spy at p1 -> yes
= life 20 20 20
---
p0: Stromgald Spy
p1:
p2:
attack Stromgald Spy at p1 -> no
= life 20 18 20
## Orvar, the All-Form
p0: Orvar, the All-Form; Hill Giant
p0 hand: Shock; Shock
p1: Serra Angel
p2:
p0 cast Shock -> Hill Giant
= p0 count Hill Giant 2
p0 cast Shock -> Serra Angel
= p0 count Serra Angel 0
## Guardian Archon
p0 hand: Guardian Archon; Memnite
p1 hand: Shock
p2 hand: Shock
p0 cast Memnite
p0 cast Guardian Archon -> p2
p0 activate Guardian Archon -> Memnite
= p1 cast Shock targets p0; p1; p2; Memnite; Guardian Archon
= p2 cast Shock targets p1; p2; Guardian Archon
## Descendants' Fury
p0: Descendants' Fury; Hill Giant; Memnite
p0 library: Shock; Serra Angel; Craw Giant
p1:
p2:
attack Hill Giant at p1; Memnite at p2 -> no; yes
= life 20 17 19
= p0 graveyard Hill Giant
= p0 board Memnite; Descendants' Fury; Craw Giant
## Memories Returning
p0 hand: Memories Returning
p0 library: Shock; Memnite; Ornithopter; Hill Giant; Serra Angel
p1:
p2:
p0 cast Memories Returning -> Shock; p2; Memnite; Ornithopter; Hill Giant
= p0 hand Shock; Ornithopter; Serra Angel
## Synthesis Pod
p0: Synthesis Pod
p0 hand: Shock
p1:
p2 library: Hill Giant; Memnite; Runeclaw Bear; Shock
p0 cast Shock -> p1 ...
p0 activate Synthesis Pod -> p2; Runeclaw Bear
= life 20 20 20
= p0 board Synthesis Pod; Runeclaw Bear
= p0 exile Shock
## Trap the Trespassers
p0: Memnite
p0 hand: Trap the Trespassers
p1: Hill Giant
p2: Serra Angel
p0 cast Trap the Trespassers -> Hill Giant; Hill Giant; Serra Angel
= Hill Giant tapped
= Serra Angel tapped
to p1 main
= Hill Giant tapped
to p2 main
= Serra Angel tapped
to p0 main
to p1 main
= Hill Giant tapped
to p2 main
= Serra Angel untapped
## Pox Plague
p0: Memnite
p0 hand: Pox Plague; Shock; Shock
p0 lands: 5 Swamp
p1 hand: Shock
p1 life: 7
p1 lands: none
p2:
p2 lands: 4 Forest
p0 cast Pox Plague -> Shock; Memnite; Swamp; Swamp
= life 10 4 10
= p0 hand Shock
= p1 hand Shock
= p0 board none
= p0 count Swamp 3
= p2 count Forest 2
## Taunt from the Rampart
p0 hand: Taunt from the Rampart
p1: Hill Giant
p2: Serra Angel
p0 cast Taunt from the Rampart
to p1 main
attack Hill Giant at p2
= life 20 20 17
to p2 main
attack Serra Angel at p1
= life 20 16 17
## Ultima, Origin of Oblivion
p0: Ultima, Origin of Oblivion
p1:
p1 lands: Forest
p2:
attack Ultima, Origin of Oblivion at p2 -> Forest
= Forest isnt Forest
= p1 cant activate Forest #2
## Strago and Relm
p0: Strago and Relm
p1:
p2 library: Forest; Hill Giant; Shock
p0 activate Strago and Relm -> p2; Hill Giant
= p0 board Strago and Relm; Hill Giant
= Hill Giant has haste
= p2 exile Forest
to end
to p1 upkeep
= p2 graveyard Hill Giant
## Weeping Angel
p0: Weeping Angel
p1 hand: Memnite
p2: Hill Giant
start: p1 main
p1 cast Memnite
= Weeping Angel isnt Creature
to p2 main
= Weeping Angel is Creature
attack Hill Giant at p0 | Weeping Angel blocks Hill Giant
= p2 board none
= p2 graveyard none
= p2 library 20
## Rowan, Scholar of Sparks
p0: Rowan, Scholar of Sparks (loyalty 2)
p1:
p2:
p0 activate Rowan, Scholar of Sparks #1
= life 20 19 19
## Flotsam
p0 hand: Flotsam
p1 graveyard: Memnite
p2 library: Hill Giant; Shock; Forest
p0 cast Jetsam -> Memnite; Hill Giant
= p0 board Memnite; Hill Giant
= p2 graveyard Shock; Forest
## Psychotic Episode
p0 hand: Psychotic Episode
p1:
p2 hand: Hill Giant; Shock
p2 library: Memnite
p0 cast Psychotic Episode -> p2; Hill Giant
= p2 hand Shock
= p2 top Memnite
---
p0 hand: Psychotic Episode
p1:
p2 hand: Hill Giant; Shock
p2 library: Memnite
p0 cast Psychotic Episode -> p2; Memnite
= p2 hand Hill Giant; Shock
= p2 top Wastes
## Worldpurge
p0: Memnite
p0 hand: Worldpurge
p1: Hill Giant
p1 lands: none
p2: Serra Angel
p2 lands: none
p0 lands: 8 Island
p0 cast Worldpurge -> Memnite; Hill Giant; none
= p0 board none
= p0 count Island 0
= p0 hand Memnite
= p1 hand Hill Giant
= p2 hand none
= p2 library 21
## Phyrexian Grimoire
p0: Phyrexian Grimoire
p0 graveyard: Shock; Hill Giant; Memnite
p1:
p2:
p0 activate Phyrexian Grimoire -> p2; Memnite
= p0 exile Memnite
= p0 hand Hill Giant
= p0 graveyard Shock
## Ashiok, Dream Render
p0: Ashiok, Dream Render (loyalty 5)
p0 graveyard: Shock
p1 graveyard: Hill Giant
p2 graveyard: Memnite
p2 hand: Diabolic Tutor
p0 activate Ashiok, Dream Render -> p0
= p0 library 16
= p1 graveyard none
= p2 graveyard none
to p2 main
p2 cast Diabolic Tutor
= p2 hand Wastes
## Chancellor of the Annex
p0: Chancellor of the Annex
p0 hand: Memnite
p1 hand: Shock
p1 lands: Mountain
p2 hand: Shock
p1 cast Shock -> p0
= life 20 20 20
p2 cast Shock -> p0; yes
= life 18 20 20
p0 cast Memnite
= p0 board Chancellor of the Annex; Memnite
## Talent of the Telepath
p0 hand: Talent of the Telepath
p1:
p2 library: Lightning Bolt; Hill Giant; Shock
p0 cast Talent of the Telepath -> p2; Lightning Bolt; p1
= life 20 17 20
= p2 graveyard Lightning Bolt; Hill Giant; Shock; Wastes; Wastes; Wastes; Wastes
## Hama, the Bloodbender
p0 hand: Hama, the Bloodbender
p1:
p2 graveyard: Shock
p0 cast Hama, the Bloodbender -> p2; Shock
= p2 exile Shock
= p2 library 17
= p0 can cast Shock
to p1 main
= p0 cant cast Shock
## Ainok Strike Leader
p0: Ainok Strike Leader
p1:
p2:
attack Ainok Strike Leader at p1
= life 20 17 19
= p0 count Goblin 2
## Fire Lord Ozai
p0: Fire Lord Ozai
p1 library: Hill Giant
p2 library: Memnite
p0 activate Fire Lord Ozai
p0 cast Hill Giant
= p0 board Fire Lord Ozai; Hill Giant
= p0 cant cast Memnite
## Gideon of the Trials
p0: Gideon of the Trials (loyalty 3)
p0 life: 1
p1 hand: 2 Lightning Bolt
p2:
p0 activate Gideon of the Trials #3
p1 cast Lightning Bolt -> p0
= life -2 20 20
p1 cast Lightning Bolt -> Gideon of the Trials
## Righteous Authority
p0 hand: Righteous Authority
p1: Hill Giant
p1 hand: Shock; Shock
p2:
p0 cast Righteous Authority -> Hill Giant
= Hill Giant 5/5
to p1 main
= Hill Giant 7/7
= p1 library 18
to p2 main
= p2 library 19
## The Great Aurora
p0: Memnite
p0 hand: The Great Aurora
p0 lands: 9 Forest
p1: Hill Giant; Serra Angel
p1 lands: none
p2 hand: Shock
p2 lands: none
p0 cast The Great Aurora
= p0 exile The Great Aurora
= p0 board none
= p1 board none
## Mazzy, Truesword Paladin
p0: Mazzy, Truesword Paladin
p1: Hill Giant; Holy Strength (on Hill Giant)
p2:
to p1 main
attack Hill Giant at p2
= life 20 20 14
---
p0: Mazzy, Truesword Paladin
p1: Hill Giant; Holy Strength (on Hill Giant)
p2:
to p1 main
attack Hill Giant at p0
= life 16 20 20
## The Day of the Doctor
p0 hand: The Day of the Doctor; Demystify
p0 library: Shock; Isamaru, Hound of Konda; Forest
p1:
p2:
p0 cast The Day of the Doctor
= p0 can cast Isamaru, Hound of Konda
p0 cast Demystify -> The Day of the Doctor
= p0 cant cast Isamaru, Hound of Konda
## Quenchable Fire
p0 hand: Quenchable Fire
p1:
p2:
p0 cast Quenchable Fire -> p2
= life 20 20 17
to p1 main
= life 20 20 17
to p0 main
= life 20 20 14
## Durnan of the Yawning Portal
p0: Durnan of the Yawning Portal
p0 library: Shock; Hill Giant; Forest; Memnite
p1:
p2:
attack Durnan of the Yawning Portal at p2 -> Hill Giant
= p0 exile Hill Giant
to p0 main2
p0 cast Hill Giant
= p0 board Durnan of the Yawning Portal; Hill Giant
## Benevolent Offering
p0: Memnite
p0 hand: Benevolent Offering
p1:
p2:
p0 cast Benevolent Offering -> p1; p2
= p0 count Spirit 3
= p1 count Spirit 3
= p2 count Spirit 0
= life 28 20 20
## Birth of the Imperium
p0 hand: Birth of the Imperium
p1: Hill Giant; Memnite
p2: Serra Angel
p0 cast Birth of the Imperium
= p0 count Warrior 2
to p0 main -> Memnite
= p1 board Hill Giant
= p2 board none
to p1 main
to p0 main
= p0 library 14
## Enchanter's Bane
p0: Enchanter's Bane
p1: Glorious Anthem
p2:
to end -> Glorious Anthem; no
= life 20 17 20
= p1 board Glorious Anthem
## Drannith Magistrate
p0: Drannith Magistrate
p0 graveyard: Think Twice
p1 graveyard: Think Twice
p1 hand: Shock
p2:
= p0 can cast Think Twice
= p1 cant cast Think Twice
= p1 can cast Shock
## Sheoldred's Edict
p0: Memnite
p0 hand: Sheoldred's Edict
p1: Hill Giant
p2: Jace Beleren (loyalty 3)
p0 cast Sheoldred's Edict -> mode 3
= p1 board Hill Giant
= p2 board none
= p0 board Memnite
## Dragonhawk, Fate's Tempest
p0 hand: Dragonhawk, Fate's Tempest
p0: Craw Wurm
p0 library: Shock; Memnite
p1:
p2:
p0 cast Dragonhawk, Fate's Tempest
p0 cast Memnite
to end
= life 20 18 18
## Settle the Wreckage
p0 hand: Settle the Wreckage
p1: Hill Giant; Memnite; Ornithopter
p1 lands: none
p1 library: Forest; Shock; Forest; Forest
p2:
start: p1 main
attack Hill Giant at p2; Memnite at p0 ...
p0 cast Settle the Wreckage -> p1; yes; Forest; Forest
= p1 board Ornithopter
= p1 count Forest 2
= p1 exile Hill Giant; Memnite
## Tasha's Hideous Laughter
p0 hand: Tasha's Hideous Laughter
p1 library: 5 Craw Wurm; Shock
p2 library: 3 Craw Wurm; Emrakul, the Promised End; Shock
p0 cast Tasha's Hideous Laughter
= p1 exile 4 Craw Wurm
= p2 exile 3 Craw Wurm; Emrakul, the Promised End
= p0 library 20
## Selective Obliteration
p0: Hill Giant; Serra Angel; Memnite
p0 hand: Selective Obliteration
p0 lands: 5 Wastes
p1: Hill Giant; Serra Angel
p2: Runeclaw Bear
p0 cast Selective Obliteration -> Red; White; Blue
= p0 count Hill Giant 1
= p0 count Memnite 1
= p0 count Serra Angel 0
= p0 count Wastes 5
= p1 board Serra Angel
= p2 board none
## Neyali, Suns' Vanguard
p0: Neyali, Suns' Vanguard
p0 hand: Raise the Alarm
p0 library: Memnite
p1:
p2:
start: p2 end
p0 cast Raise the Alarm
to p0 main
attack Soldier at p1
= life 20 18 20
= p0 exile Wastes
## Fractured Identity
p0 hand: Fractured Identity
p1: Hill Giant
p2:
p0 cast Fractured Identity -> Hill Giant
= p0 board Hill Giant
= p1 board none
= p2 board Hill Giant
## Hordewing Skaab
p0: Hordewing Skaab; Walking Corpse
p1:
p2:
attack Hordewing Skaab at p1; Walking Corpse at p2 -> yes; Wastes; Wastes
= p0 graveyard Wastes; Wastes
= p0 library 18
## Faramir, Prince of Ithilien
p0: Faramir, Prince of Ithilien
p1: Hill Giant
p2:
to end -> p1
to p1 main
attack Hill Giant at p0
to end
= p0 count Soldier 3
= p0 hand none
---
p0: Faramir, Prince of Ithilien
p1: Hill Giant
p2:
to end -> p1
to p1 main
attack Hill Giant at p2
to end
= p0 count Soldier 0
= p0 hand Wastes
## Tinybones, Trinket Thief
p0: Tinybones, Trinket Thief
p1 hand: Shock
p2:
p0 activate Tinybones, Trinket Thief
= life 20 20 10
to end
= p0 hand none
## Star Athlete
p0: Star Athlete
p1: Hill Giant
p2: Serra Angel
attack Star Athlete at p1 -> Serra Angel; no
= life 20 17 15
= p2 board Serra Angel
## Sadistic Shell Game
p0: Memnite
p0 hand: Sadistic Shell Game
p1: Hill Giant
p2: Serra Angel
p0 cast Sadistic Shell Game -> Serra Angel; Hill Giant; Hill Giant
= p0 board Memnite
= p1 board none
= p2 board none
## Mind Grind
p0 hand: Mind Grind
p1 library: Shock; Forest; Hill Giant; Island; Memnite
p2 library: Forest; Forest; Shock
p0 cast Mind Grind -> 2
= p1 graveyard Shock; Forest; Hill Giant; Island
= p2 graveyard Forest; Forest
= p0 graveyard Mind Grind
## Abstruse Appropriation
p0 hand: Abstruse Appropriation
p1: Hill Giant
p2:
p0 cast Abstruse Appropriation -> Hill Giant
= p1 exile Hill Giant
= p1 cant cast Hill Giant
to p0 main
p0 cast Hill Giant
= p0 board Hill Giant
## Etrata, the Silencer
p0: Etrata, the Silencer
p1: Hill Giant
p2: Serra Angel
attack Etrata, the Silencer at p1 -> Hill Giant
= p1 exile Hill Giant
= p2 board Serra Angel
= p0 board none
= p0 library 21
## Kaya, Intangible Slayer
p0: Kaya, Intangible Slayer (loyalty 6)
p1:
p2:
p0 activate Kaya, Intangible Slayer #1
= life 23 17 17
## Party Dude
p0: Party Dude
p0 hand: Smash to Smithereens
p1: Sol Ring
p2: Hill Giant
p0 activate Party Dude
p0 cast Smash to Smithereens -> Sol Ring
= p0 hand Wastes
## Power Sink
p0 hand: Power Sink
p1 hand: Shock
p1 lands: 3 Mountain
p2:
p1 cast Shock -> p2 ...
p0 cast Power Sink -> 3; Shock
= life 20 20 20
= p1 untapped 0
## Possession Engine
p0 hand: Possession Engine; Smash to Smithereens
p1: Hill Giant
p2:
p0 cast Possession Engine -> Hill Giant
= p0 board Possession Engine; Hill Giant
= p0 cant attack Hill Giant
p0 cast Smash to Smithereens -> Possession Engine
= p1 board Hill Giant
## Jhoira, Weatherlight Corsair
p0 hand: Jhoira, Weatherlight Corsair
p1:
p2 library: Shock; Hill Giant; Darksteel Colossus; Memnite
p0 cast Jhoira, Weatherlight Corsair -> p2
= life 9 20 20
= p0 board Jhoira, Weatherlight Corsair; Darksteel Colossus
= p2 top Memnite
## Brine Elemental
p0: Brine Elemental
p1:
p2:
= p0 cant activate Brine Elemental
## Truth or Consequences
p0 hand: Truth or Consequences
p1:
p2:
p0 cast Truth or Consequences -> mode 1; mode 1; mode 1
= p0 hand 3 Wastes
= life 20 20 20
## Gideon Jura
p0: Gideon Jura (loyalty 6)
p1: Hill Giant
p2: Serra Angel
p0 activate Gideon Jura #1 -> p2
to p1 main
attack Hill Giant at p2
= life 20 20 17
to p2 main
attack Serra Angel at Gideon Jura
= Gideon Jura loyalty 4
= life 20 20 17
## Academy Loremaster
p0: Academy Loremaster
p1 hand: Shock
p1 lands: 2 Mountain
p2:
to p1 main -> yes
= p1 library 18
= p1 cant cast Shock
---
p0: Academy Loremaster
p1 hand: Shock
p1 lands: 2 Mountain
p2:
to p1 main -> no
= p1 library 19
= p1 can cast Shock
## Bloodvial Purveyor
p0: Bloodvial Purveyor
p1 hand: Shock; Shock
p2:
p1 cast Shock -> p2
= p1 count Blood 1
p1 cast Shock -> p2
= p1 count Blood 2
attack Bloodvial Purveyor at p1
= life 20 13 16
## Scythe Specter
p0: Scythe Specter
p1 hand: Hill Giant
p2 hand: Craw Wurm
attack Scythe Specter at p1
= life 20 16 14
= p1 graveyard Hill Giant
= p2 graveyard Craw Wurm
## Extract Power
p0 hand: Extract Power
p0 library: Shock
p1 library: Memnite
p2 library: Hill Giant
p0 cast Extract Power
= p0 can cast Shock
= p0 can cast Memnite
p0 cast Hill Giant
= p0 board Hill Giant
= p1 cant cast Memnite
## Eon Frolicker
p0 hand: Eon Frolicker
p1:
p2 hand: Shock
p1 hand: Shock
p0 cast Eon Frolicker -> p2
= p1 cast Shock targets p0; p1; p2; Eon Frolicker
= p2 cast Shock targets p1; p2; Eon Frolicker
## Ludevic, Necro-Alchemist
p0: Ludevic, Necro-Alchemist
p0 hand: Shock
p1:
p2:
p0 cast Shock -> p2
to end -> yes
= p0 hand Wastes
---
p0: Ludevic, Necro-Alchemist
p0 hand: Shock
p1:
p2:
p0 cast Shock -> p0
to end
= p0 hand none
## Declaration in Stone
p0 hand: Declaration in Stone
p1: Hill Giant; Hill Giant; Memnite
p2: Hill Giant
p0 cast Declaration in Stone -> Hill Giant
= p1 board Memnite; Clue; Clue
= p2 board Hill Giant
## Bitter Feud
p0: Hill Giant
p0 hand: Bitter Feud; Shock; Lightning Bolt
p1 hand: Shock
p2 hand: Shock
p0 cast Bitter Feud -> p1; p2
p1 cast Shock -> p2
= life 20 20 16
p2 cast Shock -> p1
= life 20 16 16
p0 cast Shock -> p1
= life 20 14 16
## Jurin, Leading the Charge
p0: Jurin, Leading the Charge; Memnite
p1: Ornithopter; Ornithopter
p2:
attack Jurin, Leading the Charge at p2; Memnite at p1 | Ornithopter blocks Memnite
= Memnite 3/1
## Taster of Wares
p0 hand: Taster of Wares; Murder
p1:
p2 hand: Shock; Hill Giant
p0 cast Taster of Wares -> p2; Shock
= p2 hand Hill Giant
= p0 can cast Shock
p0 cast Murder -> Taster of Wares
= p0 cant cast Shock
= p2 exile Shock
## Kill Switch
p0: Kill Switch
p1: Sol Ring
p2: Memnite
p0 activate Kill Switch
= Sol Ring tapped
= Memnite tapped
to p1 main
= Sol Ring tapped
to p2 main
= Memnite tapped
to p0 main
## Eureka
p0 hand: Eureka; Memnite
p1 hand: Hill Giant; Serra Angel
p2 hand: Shock
p0 cast Eureka -> Memnite; Hill Giant; Serra Angel
= p0 board Memnite
= p1 board Hill Giant; Serra Angel
= p2 hand Shock
## Sabertooth Cobra
p0: Sabertooth Cobra
p1:
p2:
attack Sabertooth Cobra at p2
= p2 poison 1
to p1 main
= p2 poison 1
to p2 main
= p2 poison 2
= p1 poison 0
## Alexander, Ship's Fool
p0: Alexander, Ship's Fool
p0 library: Craw Wurm
p1 library: Shock
p2:
p0 activate Alexander, Ship's Fool
= p0 hand Craw Wurm
= p1 hand Shock
= p2 hand Wastes
## Aggravate
p0 hand: Aggravate
p1: Hill Giant; Memnite
p2: Serra Angel
start: p1 main
p0 cast Aggravate -> p1
= Hill Giant damage 1
= Serra Angel damage 0
= p1 board Hill Giant
## Catch
p0: Memnite
p0 hand: Catch
p1: Hill Giant; Ornithopter; Serra Angel
p2: Glorious Anthem
p2 lands: Forest
p1 lands: none
p0 lands: 5 Mountain; Plains
p0 cast Release -> Mountain; Hill Giant
= p1 board Serra Angel
= p2 board none
= p2 count Forest 0
= p0 board none
= p0 count Mountain 4
## Mark for Death
p0: Craw Wurm
p0 hand: Mark for Death
p1: Hill Giant (tapped); Serra Angel
p2: Memnite
p0 cast Mark for Death -> Hill Giant
= Hill Giant untapped
attack Craw Wurm at p1 | Hill Giant blocks Craw Wurm
= p1 board Serra Angel
## Elephant Resurgence
p0 hand: Elephant Resurgence
p0 graveyard: Hill Giant; Memnite; Shock
p1 graveyard: Memnite
p2:
p0 cast Elephant Resurgence
= p0 count Elephant 1
= p1 count Elephant 1
= p2 board none
## Canker Abomination
p0 hand: Canker Abomination
p1: Hill Giant; Memnite
p2: Serra Angel
p0 cast Canker Abomination -> p1
= Canker Abomination 4/4
## Flaming Gambit
p0 hand: Flaming Gambit
p1:
p2: Hill Giant
p0 cast Flaming Gambit -> 3; p2; Hill Giant
= life 20 20 20
= p2 board none
## Robber Fly
p0: Robber Fly
p1: Serra Angel
p1 hand: Shock; Shock
p2 hand: Shock
attack Robber Fly at p1 | Serra Angel blocks Robber Fly
= p1 hand Wastes; Wastes
= p2 hand Shock
## Tamiyo, Collector of Tales
p0: Tamiyo, Collector of Tales (loyalty 5); Memnite
p0 hand: Shock
p1 hand: Mind Rot
p2 hand: Diabolic Edict
start: p1 main
p1 cast Mind Rot -> p0
= p0 hand Shock
p2 cast Diabolic Edict -> p0
= p0 board Tamiyo, Collector of Tales; Memnite
## Death Cloud
p0: Memnite
p0 hand: Death Cloud
p1: Hill Giant
p1 hand: Shock; Memnite
p1 lands: 3 Forest
p2: Serra Angel; Memnite
p2 lands: Forest
p0 cast Death Cloud -> 1; Memnite; Memnite
= life 19 19 19
= p1 board none
= p1 count Forest 2
= p2 board Serra Angel
= p1 hand Shock
## Imposter Mech
p0 hand: Imposter Mech
p0: Memnite
p1: Hill Giant
p2: Serra Angel
p0 cast Imposter Mech -> Serra Angel
= p0 board Memnite; Serra Angel
= p0 cant attack Serra Angel
## Mocking Doppelganger
p0 hand: Mocking Doppelganger
p1: Hill Giant
p2: Hill Giant
p0 cast Mocking Doppelganger -> Hill Giant
to p1 main
= p1 cant attack Hill Giant at p0
to p2 main
= life 20 20 17
## Planar Overlay
p0 hand: Planar Overlay
p0 lands: 4 Island
p1 lands: 2 Forest; Mountain
p2 lands: 2 Plains
p0 cast Planar Overlay
= p1 hand Forest; Mountain
= p2 hand Plains
= p0 hand Island
## Lieutenant Nyota Uhura
p0: Lieutenant Nyota Uhura
p0 lands: Forest; Island; Mountain; Plains
p1:
p2 library: Memnite; Shock; Forest; Lightning Bolt; Hill Giant
p0 activate Lieutenant Nyota Uhura -> p2; Lightning Bolt; p1
= life 20 17 20
= p2 top Hill Giant
## Stitcher Geralf
p0: Stitcher Geralf
p0 library: Shock
p1 library: Craw Wurm; Hill Giant
p2 library: Serra Angel
p0 activate Stitcher Geralf -> Craw Wurm; Serra Angel
= p0 count Zombie 1
= Zombie 10/10
= p1 graveyard Hill Giant; Wastes
= p2 graveyard Wastes; Wastes
## Casey & Raph, Hotheads
p0 hand: Casey & Raph, Hotheads
p1 library: Hill Giant
p2:
p0 cast Casey & Raph, Hotheads -> mode 1; mode 2; p1; p2
= p2 count Treasure 2
= p1 exile Hill Giant
to p1 main
p1 cast Hill Giant
= p1 board Hill Giant
## Trial of Agony
p0: Memnite
p0 hand: Trial of Agony
p1: Hill Giant; Serra Angel
p2: Craw Wurm
p0 cast Trial of Agony -> Hill Giant; Serra Angel; Hill Giant
= p1 board Serra Angel
= Serra Angel damage 0
## Elrond of the White Council
p0 hand: Elrond of the White Council
p1: Hill Giant
p2: Serra Angel
p0 cast Elrond of the White Council -> mode 2; mode 1; mode 2; Hill Giant
= p0 board Elrond of the White Council; Hill Giant
= Hill Giant 5/5
= p2 board Serra Angel
## Akiri, Fearless Voyager
p0: Akiri, Fearless Voyager; Hill Giant; Memnite; Bonesplitter (on Hill Giant); Bonesplitter (on Memnite)
p1:
p2:
attack Hill Giant at p1; Memnite at p2
= p0 hand Wastes; Wastes
= life 20 15 17
## Goblin Goliath
p0 hand: Goblin Goliath
p1:
p2:
p0 cast Goblin Goliath
= p0 count Goblin 3
## War's Toll
p0: War's Toll
p1: Hill Giant; Memnite
p1 lands: 3 Forest
p2:
p2 lands: 2 Forest
to p1 main
p1 activate Forest
= p1 untapped 0
= p2 untapped 2
## Willbreaker
p0: Willbreaker
p0 hand: Shock; Murder
p1: Serra Angel
p2:
p0 cast Shock -> Serra Angel
= p0 board Willbreaker; Serra Angel
p0 cast Murder -> Willbreaker
= p1 board Serra Angel
## Season of Loss
p0: Memnite
p0 hand: Season of Loss
p1: Hill Giant
p2: Serra Angel; Memnite
p0 cast Season of Loss -> mode 1; mode 1; mode 3; Memnite
= p0 board none
= p1 board none
= p2 board none
= life 20 19 19
## Malignus
p0: Malignus
p1 life: 7
p2 life: 15
= Malignus 8/8
## Transmogrify
p0 hand: Transmogrify
p1:
p2: Hill Giant
p2 library: Shock; Serra Angel
p0 cast Transmogrify -> Hill Giant
= p2 board Serra Angel
= p2 exile Hill Giant
= p0 board none
## Orcish Squatters
p0: Orcish Squatters
p0 lands: 4 Swamp
p1 lands: Forest
p2 lands: Island
p0 hand: Murder
attack Orcish Squatters at p1 -> Forest; yes
= life 20 20 20
= p0 count Forest 1
p0 cast Murder -> Orcish Squatters
= p1 count Forest 1
= p0 count Forest 0
## Breach the Multiverse
p0 hand: Breach the Multiverse
p0 library: Memnite
p1 graveyard: Hill Giant
p2 graveyard: Serra Angel; Shock
p0 cast Breach the Multiverse -> Memnite; Hill Giant; Serra Angel
= p0 board Memnite; Hill Giant; Serra Angel
= Serra Angel is Phyrexian
= p1 library 10
## Elesh Norn, Mother of Machines
p0: Elesh Norn, Mother of Machines
p0 hand: Wall of Omens
p1 hand: Wall of Omens
p2:
p0 cast Wall of Omens
= p0 hand Wastes; Wastes
to p1 main
p1 cast Wall of Omens
= p1 hand Wastes
## Gisela, Blade of Goldnight
p0: Gisela, Blade of Goldnight
p0 hand: Shock
p1 hand: Lightning Bolt; Shock
p2:
p0 cast Shock -> p1
= life 20 16 20
p1 cast Lightning Bolt -> p0
= life 19 16 20
p1 cast Shock -> p2
= life 19 16 16
## Ezuri's Predation
p0 hand: Ezuri's Predation
p1: Hill Giant
p2: Memnite; Craw Wurm
p0 cast Ezuri's Predation
= p0 count Beast 2
= p1 board none
= p2 board none
## Kazuul, Tyrant of the Cliffs
p0: Kazuul, Tyrant of the Cliffs
p1: Hill Giant; Memnite
p2:
to p1 main
attack Hill Giant at p2; Memnite at p0 -> no
= p0 count Ogre 2
## Hostage Taker
p0 hand: Hostage Taker; Murder
p1: Hill Giant
p2:
p0 cast Hostage Taker -> Hill Giant
= p0 can cast Hill Giant
p0 cast Murder -> Hostage Taker
= p1 board Hill Giant
## Nighthawk Scavenger
p0: Nighthawk Scavenger
p0 graveyard: Sol Ring
p1 graveyard: Hill Giant; Memnite
p2 graveyard: Shock; Memnite
= Nighthawk Scavenger 4/3
## Tragic Arrogance
p0: Hill Giant; Memnite
p0 hand: Tragic Arrogance
p1: Serra Angel; Ornithopter; Craw Wurm
p2: Glorious Anthem
p2 lands: Forest
p0 cast Tragic Arrogance -> Memnite; Hill Giant; Ornithopter; Ornithopter
= p0 board Hill Giant; Memnite
= p1 board Ornithopter
= p2 board Glorious Anthem
## Sulfuric Vortex
p0: Sulfuric Vortex
p1 hand: Healing Salve
p2:
to p1 main
= life 20 18 20
p1 cast Healing Salve -> mode 1; p1
= life 20 18 20
to p2 main
= life 20 18 18
## Assault Suit
p0: Hill Giant; Assault Suit (on Hill Giant)
p1:
p2:
to p1 main -> yes
= p1 board Hill Giant
= p1 can attack Hill Giant at p2
= p1 cant attack Hill Giant at p0
attack Hill Giant at p2
= life 20 20 15
to p2 upkeep -> no
= p0 board Hill Giant; Assault Suit
## Bringer of the Last Gift
p0: Memnite
p0 hand: Bringer of the Last Gift
p1: Hill Giant
p1 graveyard: Serra Angel
p2 graveyard: Craw Wurm; Shock
p0 cast Bringer of the Last Gift
= p0 board Bringer of the Last Gift
= p1 board Serra Angel
= p1 graveyard Hill Giant
= p2 board Craw Wurm
## Oft-Nabbed Goat
p0: Oft-Nabbed Goat
p1:
p2:
start: p1 main
= p0 cant activate Oft-Nabbed Goat
p1 activate Oft-Nabbed Goat
= p1 board Oft-Nabbed Goat
= p1 hand Wastes
= p1 cant activate Oft-Nabbed Goat
to p2 main
p2 activate Oft-Nabbed Goat
= p2 board Oft-Nabbed Goat
## Arcbond
p0: Craw Wurm
p0 hand: Arcbond; Shock
p1: Hill Giant
p2: Memnite
p0 cast Arcbond -> Craw Wurm
p0 cast Shock -> Craw Wurm
= life 18 18 18
= Hill Giant damage 2
= Craw Wurm damage 2
= p2 board none
## Sewer Nemesis
p0 hand: Sewer Nemesis
p1 graveyard: Memnite
p1 hand: Shock
p2 hand: Shock
p0 cast Sewer Nemesis -> p1
= Sewer Nemesis 1/1
p1 cast Shock -> p2
= Sewer Nemesis 3/3
p2 cast Shock -> p1
= Sewer Nemesis 3/3
## Kynaios and Tiro of Meletis
p0: Kynaios and Tiro of Meletis
p0 hand: Forest
p1 hand: Island
p2 hand: Shock
to end -> Forest; Island
= p0 hand Wastes
= p1 hand none
= p2 hand Shock; Wastes
## Vault 12: The Necropolis
p0 hand: Vault 12: The Necropolis
p1:
p2:
p0 cast Vault 12: The Necropolis
= p0 rad 3
= p1 rad 3
= p2 rad 3
## Stranglehold
p0: Stranglehold
p0 hand: Diabolic Tutor
p0 library: Shock; Hill Giant
p1 hand: Diabolic Tutor
p2:
p0 cast Diabolic Tutor -> Hill Giant
= p0 hand Hill Giant
to p1 main
p1 cast Diabolic Tutor
= p1 hand Wastes
## Grothama, All-Devouring
p0: Grothama, All-Devouring
p0 hand: Murder; Shock
p1: Hill Giant
p2:
start: p1 main
attack Hill Giant at p2 -> yes
= Grothama, All-Devouring damage 3
= life 20 20 20
p0 cast Shock -> Grothama, All-Devouring
p0 cast Murder -> Grothama, All-Devouring
= p1 hand Wastes; Wastes; Wastes
= p0 hand Wastes; Wastes
= p2 hand none
## Witch-king, Bringer of Ruin
p0: Witch-king, Bringer of Ruin
p1: Hill Giant; Craw Wurm
p2: Memnite
attack Witch-king, Bringer of Ruin at p1
= p1 board Craw Wurm
= p2 board Memnite
## Protection Racket
p0: Protection Racket
p0 library: Shock; Hill Giant
p1:
p2:
start: p2 end
to p0 main -> no; yes
= p0 hand Shock; Wastes
= p0 exile Hill Giant
= life 20 20 16
## Harsh Mercy
p0: Hill Giant
p0 hand: Harsh Mercy
p1: Serra Angel; Memnite
p2: Runeclaw Bear
p0 cast Harsh Mercy -> Giant; Angel; Angel
= p0 board Hill Giant
= p1 board Serra Angel
= p2 board none
## Sen Triplets
p0: Sen Triplets
p1 hand: Memnite; Shock
p2 hand: Shock
start: p2 end
to p0 main -> p1
= p1 cant cast Shock
= p2 can cast Shock
p0 cast Memnite
= p0 board Sen Triplets; Memnite
## Release to the Wind
p0 hand: Release to the Wind
p1: Hill Giant
p2:
p0 cast Release to the Wind -> Hill Giant
= p0 cant cast Hill Giant
to p1 main
p1 cast Hill Giant
= p1 board Hill Giant
= p1 untapped 20
## Garruk, Curse Breaker
p0: Garruk, Curse Breaker (loyalty 6)
p1: Hill Giant; Memnite
p2:
p0 activate Garruk, Curse Breaker #3
to p1 main
attack Hill Giant at p2
= life 20 20 15
---
p0: Garruk, Curse Breaker (loyalty 6)
p1: Hill Giant
p2:
p0 activate Garruk, Curse Breaker #3
to p1 main
attack Hill Giant at p0
= life 17 20 20
## Ghouls' Night Out
p0 hand: Ghouls' Night Out
p1 graveyard: Hill Giant
p2 graveyard: Serra Angel; Memnite
p0 cast Ghouls' Night Out -> Hill Giant; Memnite
= p0 board Hill Giant; Memnite
= Memnite is Zombie
= p2 graveyard Serra Angel
## Nacatl War-Pride
p0: Nacatl War-Pride
p1: Memnite; Memnite; Memnite
p2: Hill Giant
attack Nacatl War-Pride at p1 ...
= p0 count Nacatl War-Pride 4
## Alliance of Arms
p0 hand: Alliance of Arms
p1:
p2:
p0 cast Alliance of Arms -> 2; 1; 0
= p0 count Soldier 3
= p1 count Soldier 3
= p2 count Soldier 3
## Noble Benefactor
p0: Noble Benefactor
p0 hand: Murder
p1 library: Shock; Hill Giant
p2:
p0 cast Murder -> Noble Benefactor; yes; yes; no; Wastes; Hill Giant
= p0 hand Wastes
= p1 hand Hill Giant
= p2 hand none
## Gandalf, Westward Voyager
p0: Gandalf, Westward Voyager
p0 hand: Craw Wurm
p1 library: Shock
p2 library: Hill Giant
p0 cast Craw Wurm
= p0 count Craw Wurm 2
= p1 hand Shock
= p2 hand Hill Giant
## Cruel Calculations
p0 hand: Cruel Calculations; Glimpse the Unthinkable
p1:
p2:
p0 cast Glimpse the Unthinkable -> p2
p0 cast Cruel Calculations -> p1
= p0 hand none
## Malik, Grim Manipulator
p0 hand: Malik, Grim Manipulator
p1: Hill Giant; Memnite; Serra Angel
p2: Craw Wurm
p0 cast Malik, Grim Manipulator -> p1; Hill Giant; Memnite
= p1 board Serra Angel
= p0 count Treasure 2
= p2 board Craw Wurm
## Tolarian Contempt
p0 hand: Tolarian Contempt
p0: Memnite
p1: Hill Giant
p2: Serra Angel
p0 cast Tolarian Contempt
to end -> Hill Giant; Serra Angel; yes; no
= p0 board Memnite; Tolarian Contempt
= p1 board none
= p2 board none
= p1 library 21
= p2 library 21
## Rowan Kenrith
p0: Rowan Kenrith (loyalty 5)
p1: Hill Giant (tapped); Memnite
p2: Serra Angel (tapped)
p0 activate Rowan Kenrith #2 -> p1
= p1 board Memnite
= Serra Angel damage 0
## The War Games
p0 hand: The War Games
p1:
p2:
p0 cast The War Games
= p0 count Warrior 3
= p1 count Warrior 3
= p2 count Warrior 3
to p2 main
= life 20 20 17
---
p0 hand: The War Games; Demystify
p1:
p2:
p0 cast The War Games
p0 cast Demystify -> The War Games
to p2 main
= p1 count Warrior 3
= life 20 20 20
## Siege Dragon
p0 hand: Siege Dragon
p0: Wall of Wood
p1: Wall of Wood
p2: Wall of Wood; Hill Giant
p0 cast Siege Dragon
= p0 board Wall of Wood; Siege Dragon
= p1 board none
= p2 board Hill Giant
## Banishment
p0 hand: Banishment; Demystify
p0: Hill Giant
p1: Hill Giant; Memnite
p2: Hill Giant
p0 cast Banishment -> Hill Giant
= p0 board Hill Giant; Banishment
= p1 board Memnite
= p2 board none
p0 cast Demystify -> Banishment
= p1 board Hill Giant; Memnite
= p2 board Hill Giant
## Disaster Radius
p0: Memnite
p0 hand: Disaster Radius; Memnite; Hill Giant
p1: Craw Wurm; Darksteel Colossus
p2: Serra Angel
p0 cast Disaster Radius -> Hill Giant
= p1 board Darksteel Colossus
= Darksteel Colossus damage 4
= p2 board none
= p0 board Memnite
= p0 hand Hill Giant; Memnite
## Spider-Woman, Secret Agent
p0 hand: Spider-Woman, Secret Agent; Murder
p1: Hill Giant
p2:
p0 cast Spider-Woman, Secret Agent -> Hill Giant
to p1 main
= Hill Giant tapped
p0 cast Murder -> Spider-Woman, Secret Agent
= Hill Giant tapped
to p2 main
to p0 main
to p1 main
= Hill Giant untapped
## Loxodon Peacekeeper
p0: Loxodon Peacekeeper
p1 life: 10
p2 life: 15
start: p2 end
to p0 main
= p1 board Loxodon Peacekeeper
---
p0: Loxodon Peacekeeper
p1 life: 10
p2 life: 10
start: p2 end
to p0 main -> p2
= p2 board Loxodon Peacekeeper
## Kang, Suspicious Captain
p0 hand: Kang, Suspicious Captain; Murder
p1: Hill Giant
p2:
p0 cast Kang, Suspicious Captain -> Hill Giant
to p1 main
p0 cast Murder -> Kang, Suspicious Captain
attack Hill Giant at p0
= life 17 20 20
## Grime Gorger
p0: Grime Gorger
p1 graveyard: Hill Giant; Serra Angel; Shock
p2 graveyard: Forest
attack Grime Gorger at p1 -> Hill Giant; Shock
= life 20 15 20
= p1 graveyard Serra Angel
= p2 graveyard Forest
## Pulse of the Forge
p0 hand: Pulse of the Forge
p0 life: 18
p1 life: 30
p2:
p0 cast Pulse of the Forge -> p2
= life 18 30 16
= p0 graveyard Pulse of the Forge
---
p0 hand: Pulse of the Forge
p0 life: 18
p1 life: 30
p2:
p0 cast Pulse of the Forge -> p1
= p0 hand Pulse of the Forge
## Dubious Challenge
p0 hand: Dubious Challenge
p0 library: Hill Giant; Serra Angel; Shock
p1:
p2:
p0 cast Dubious Challenge -> p2; Hill Giant; Serra Angel; Serra Angel
= p0 board Hill Giant
= p2 board Serra Angel
## Kitsune Palliator
p0: Kitsune Palliator
p0 hand: Pyroclasm
p1: Hill Giant; Memnite
p2:
p0 activate Kitsune Palliator
p0 cast Pyroclasm
= Hill Giant damage 1
= p1 board Hill Giant
## Three Wishes
p0 hand: Three Wishes
p0 library: Memnite; Shock; Forest
p1:
p2:
p0 cast Three Wishes
= p0 can cast Memnite
to p1 main
p0 cast Shock -> p2
= life 20 20 18
to p0 main -> Memnite; Forest
= p0 graveyard Three Wishes; Shock; Memnite; Forest
## Hooded Horror
p0: Hooded Horror
p1: Hill Giant; Memnite
p2: Ornithopter
attack Hooded Horror at p1
= life 20 16 20
## Thought Dissector
p0: Thought Dissector
p1:
p2 library: Shock; Memnite; Hill Giant
p0 activate Thought Dissector -> 3; p2
= p0 board Memnite
= p2 graveyard Shock
= p2 top Hill Giant
## Binding Negotiation
p0 hand: Binding Negotiation
p1:
p2 hand: Hill Giant; Forest
p0 cast Binding Negotiation -> p2; Hill Giant
= p2 hand Forest
= p2 graveyard Hill Giant
## Severance Priest
p0 hand: Severance Priest; Murder
p1:
p2 hand: Hill Giant
p0 cast Severance Priest -> p2; Hill Giant
= p2 exile Hill Giant
p0 cast Murder -> Severance Priest
= p2 count Spirit 1
= Spirit 4/4
= p0 board none
## Kang Dynasty
p0 hand: Kang Dynasty
p1: Hill Giant
p2: Serra Angel
p0 cast Kang Dynasty -> Hill Giant; Serra Angel
= Hill Giant tapped
to p2 main
= p0 hand Wastes
attack Serra Angel at p1
= p0 hand Wastes; Wastes
= life 20 16 17
## The Water Crystal
p0: The Water Crystal
p0 hand: Shock; Glimpse the Unthinkable; Glimpse the Unthinkable
p1:
p2:
p0 cast Glimpse the Unthinkable -> p1
= p1 library 6
p0 cast Glimpse the Unthinkable -> p0
= p0 library 10
## Killmonger, Ruthless Usurper
p0: Killmonger, Ruthless Usurper
p1: Sol Ring; Memnite
p2: Sol Ring
attack Killmonger, Ruthless Usurper at p1 -> Sol Ring
= p1 board Memnite
= p2 board Sol Ring
= p0 count Treasure 1
## Kefka, Court Mage
p0 hand: Kefka, Court Mage; Shock
p1 hand: Hill Giant
p2 hand: Shock
p0 cast Kefka, Court Mage
= p0 hand Wastes; Wastes
= p1 hand none
"""


def plays() -> list[tuple[str, str]]:
    found = []
    for block in re.split(r"(?m)^## ", PLAYS)[1:]:
        name, _, lines = block.partition("\n")
        parts = re.split(r"(?m)^---\n", lines)
        found += [(f"{name} {n}", part) for n, part in enumerate(parts, 1)]
    return found


@pytest.mark.parametrize("lines", [p for _, p in plays()], ids=[n for n, _ in plays()])
def test_by_three(lines: str) -> None:
    t = Sweep(lines)
    try:
        t.go_on()
    except (AssertionError, Wrong) as e:
        asked = "\n".join(f"  {a}" for a in t.asked)
        raise AssertionError(f"`{t.now}`: {type(e).__name__} {e}\n{asked}") from None
