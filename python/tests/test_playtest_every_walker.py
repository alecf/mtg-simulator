"""Every loyalty ability of every planeswalker, activated in a game of three.

What must have changed was written from the texts of the cards; the language is in `walkers_played`."""

from __future__ import annotations

import re

import pytest
from walkers_played import TEXTS, Played, Row, loyalties, plain, play, rows

import mtg_sim
from mtg_playtest import script

pytestmark = pytest.mark.skipif(not TEXTS.cards, reason="without the texts of the cards")

WALKERS = [
    (card["name"], face["name"], i)
    for card in TEXTS.cards.values()
    for i, face in enumerate(card.get("card_faces") or [card])
    if "Planeswalker" in (face.get("type_line") or "")
]
KNOWN = set(mtg_sim.card_names())
#: Those whose loyalty abilities can be activated on the turns of others.
ANY_TURN = {"Teferi, Master of Time"}
#: What enters with another number than is printed, or with one that is chosen, and here with how many.
OTHERWISE = {
    "Dakkon, Shadow Slayer": 20,  # As many as lands.
    "Nissa, Steward of Elements": 4,
}
#: Can't be cast this early, or has no loyalty if it is no commander that was cast before.
NOT_HERE = {"Jace Reawakened", "Jeska, Thrice Reborn"}
FRONTS = [card for card, _, i in WALKERS if i == 0 and card not in NOT_HERE]


def front(name: str) -> str:
    return name.split(" // ")[0]


def on_the_table(t: Played) -> dict[str, int] | None:
    found = [o for o in t.zone(0, "board") if script.name_of(o) == t.name]
    return found[0]["counters"] if found else None


# ---- What each ability does ----


TABLE = """
# Ajani Goldmane
+1
: p0 life +2
-1
: p0 creatures counter +1/+1 1; p0 creatures has vigilance
-6
: p0 gets Avatar 20/20 [white, others 1]
# Ajani Resolute
0
: p0 life +1; Ajani Resolute counter loyalty 1
-4
: p0 gets Ajani's Pridemate 2/2 [white, Cat Soldier, others 1]
-10
: p0 emblem; p0 creatures +2/+2
# Ajani Steadfast
+1 -> Hill Giant
: Hill Giant +1/+1; Hill Giant has first strike, vigilance, lifelink
-2 | p0 board: Memnite; Koth of the Hammer
: Memnite counter +1/+1 1; Koth of the Hammer counter loyalty 1
-7 | p1 hand: Shock; Shock | p1 lands: 5 Mountain
: p0 emblem
p1 cast Shock -> p0
= p0 life 19
p1 cast Shock -> Ajani Steadfast
= Ajani Steadfast loyalty 2
# Ajani Unrelenting
+1
: p0 gets Cadet 2/2 [Wizard Soldier]; p0 creatures +1/+0; p0 creatures has haste
-2
: p0 gets Cadet 2/2 [Wizard Soldier]; p0 hand discarded; p0 draws 3
-3
: p0 gets Cadet 2/2 [Wizard Soldier]; Runeclaw Bear dies; Memnite dies; p1 creatures dies; p2 creatures dies
# Ajani Unyielding
+2
: p0 library Serra Angel to hand; p0 library Mind Stone to hand; p0 bottoms 1
-2 -> Hill Giant
: Hill Giant exiled; p1 life +3
-9 | p0 board: Memnite; Koth of the Hammer
: Memnite counter +1/+1 5; Koth of the Hammer counter loyalty 5
# Ajani Vengeant
+1 -> Hill Giant | p1 board: Hill Giant (tapped); Wind Drake (tapped)
~
to p1 main
= Hill Giant tapped
= Wind Drake untapped
to p2 main
to p1 main
= Hill Giant untapped
-2 -> Hill Giant
: Hill Giant dies; p0 life +3
-2 -> p1
: p1 life -3; p0 life +3
-7 -> p1
: p1 lands dies
# Ajani, Adversary of Tyrants
+1 -> Runeclaw Bear; Hill Giant
: Runeclaw Bear counter +1/+1 1; Hill Giant counter +1/+1 1
-2 -> Savannah Lions
: p0 graveyard Savannah Lions to board
-7
: p0 emblem
to p0 end
: p0 gets 3 Cat 1/1 [white, lifelink]
# Ajani, Caller of the Pride
+1 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 1
+1 -> none
~ up to one
-3 -> Runeclaw Bear
: Runeclaw Bear has flying, double strike
-8 | p0 life: 3
: p0 gets 3 Cat 2/2 [white]
# Ajani, Inspiring Leader
+2 -> Runeclaw Bear
: p0 life +2; Runeclaw Bear counter +1/+1 2
-3 -> Hill Giant
: Hill Giant exiled; p1 life +2
-10
: p0 creatures has flying, double strike
# Ajani, Mentor of Heroes
+1 -> Runeclaw Bear; Memnite; 2 to Runeclaw Bear
: Runeclaw Bear counter +1/+1 2; Memnite counter +1/+1 1
+1 #2 -> Serra Angel
: p0 library Serra Angel to hand; p0 bottoms 3 any
-8
: p0 life +100
# Ajani, Nacatl Pariah (hand)
start | p1 hand: Shock
cast Ajani, Nacatl Pariah
: p0 pays 2; p0 hand Ajani, Nacatl Pariah to board; p0 gets Cat Warrior 2/1 [white]
p1 cast Shock -> Cat Warrior
= no Ajani, Nacatl Pariah
= Ajani, Nacatl Avenger loyalty 3
= Ajani, Nacatl Avenger is Planeswalker
# Ajani, Nacatl Avenger
+2 | p0 board: Savannah Lions; Memnite
: Savannah Lions counter +1/+1 1
0
: p0 gets Cat Warrior 2/1 [white]
0 -> p1 | p0 board: Hill Giant
: p0 gets Cat Warrior 2/1 [white]; p1 life -2
-4 -> 1:Sol Ring; 1:Hill Giant; 2:Ornithopter; 2:Ornithopter
: Wind Drake dies; Craw Wurm dies
# Ajani, Outland Chaperone
+1
: p0 gets Kithkin 1/1 [green, white]
-2 -> Hill Giant | p1 board: Hill Giant (tapped); Wind Drake
: Hill Giant dies
-8 -> Mind Stone | p0 life: 4
: p0 library Mind Stone to board; p0 shuffles
# Ajani, Sleeper Agent
+1
: p0 library Serra Angel to hand
+1 -> yes | p0 library: Opt; Serra Angel
: p0 bottoms 1
-3 -> Runeclaw Bear; Memnite; Hill Giant
: Runeclaw Bear counter +1/+1 1; Memnite counter +1/+1 1; Hill Giant counter +1/+1 1; Runeclaw Bear has vigilance; Memnite has vigilance; Hill Giant has vigilance
-6
: p0 emblem
cast Elvish Mystic -> p2
= p2 poison 2
= p1 poison 0
# Ajani, Strength of the Pride
+1 | p0 board: Memnite; Runeclaw Bear; Koth of the Hammer
: p0 life +4
-2
: p0 gets Ajani's Pridemate 2/2 [white, Cat Soldier, others 1]
0 | p0 life: 34
~ not enough
= p1 board Hill Giant; Wind Drake; Sol Ring
= Ajani, Strength of the Pride loyalty 10
0 | p0 life: 35
: Ajani, Strength of the Pride exiled; Hill Giant exiled; Wind Drake exiled; Sol Ring exiled; Craw Wurm exiled; Ornithopter exiled
# Ajani, Valiant Protector
+2 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 2
+1 | p0 library: Opt; Mind Stone; Serra Angel; Shock
: p0 library Serra Angel to hand; p0 bottoms 2 any
-11 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 20; Runeclaw Bear has trample
# Ajani, Wise Counselor
+2
: p0 life +2
-3
: p0 creatures +2/+2
-9 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 20
# Ajani, the Greathearted
+1
: p0 life +3
= Runeclaw Bear has vigilance
= Hill Giant lacks vigilance
-2 | p0 board: Memnite; Koth of the Hammer
: Memnite counter +1/+1 1; Koth of the Hammer counter loyalty 1
# Aminatou, the Fateshifter
+1 -> Shock
: p0 draws 1; p0 hand Shock to top
-1 -> Memnite | p0 board: Runeclaw Bear; Memnite (tapped)
: Memnite again
-6 -> left
: Hill Giant to p0; Wind Drake to p0; Craw Wurm to p1; Ornithopter to p1; Runeclaw Bear to p2; Memnite to p2; Greed to p2; Sol Ring to p0
-6 -> right
: Craw Wurm to p0; Ornithopter to p0; Hill Giant to p2; Wind Drake to p2; Sol Ring to p2; Runeclaw Bear to p1; Memnite to p1; Greed to p1
# Angrath, Captain of Chaos
-2
: p0 gets Zombie Army 0/0 [black, menace]; Zombie Army counter +1/+1 2
= Runeclaw Bear has menace
# Angrath, Minotaur Pirate
+2 -> p1
: p1 life -1; Hill Giant damage 1; Wind Drake damage 1
+2 -> Koth of the Hammer | p1 board: Koth of the Hammer; Hill Giant
: Koth of the Hammer counter loyalty -1; Hill Giant damage 1
-3 -> Fathom Fleet Firebrand | p0 graveyard: Fathom Fleet Firebrand; Shock
: p0 graveyard Fathom Fleet Firebrand to board
-11 -> p1
: p1 creatures dies; p1 life -5
# Angrath, the Flame-Chained
+1 -> 1:Cancel
: p1 discards Cancel; p1 life -2; p2 discards Divination; p2 life -2
-3 -> Wind Drake | p1 board: Wind Drake (tapped)
: Wind Drake to p0; Wind Drake untapped; Wind Drake has haste
to p0 end
: Wind Drake dies
-3 -> Hill Giant
: Hill Giant to p0; Hill Giant has haste
to p0 end
:
to p1 upkeep
= p1 board has Hill Giant
-8
: p1 life -2; p2 life -1
# Archangel Elspeth
+1
: p0 gets Soldier 1/1 [white, lifelink]
-2 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 2; Runeclaw Bear is Angel; Runeclaw Bear has flying
-6 | p0 graveyard: Savannah Lions; Bonesplitter; Lightning Strike; Hill Giant; Forest
: p0 graveyard Savannah Lions to board; p0 graveyard Bonesplitter to board
# Arlinn Kord
+1 -> Runeclaw Bear
: Runeclaw Bear +2/+2; Runeclaw Bear has vigilance, haste
0
: p0 gets Wolf 2/2 [green]; Arlinn Kord turns into Arlinn, Embraced by the Moon
# Arlinn, Embraced by the Moon
+1
: p0 creatures +1/+1; p0 creatures has trample
-1 -> Hill Giant
: Hill Giant dies; Arlinn, Embraced by the Moon turns into Arlinn Kord
-6
: p0 emblem; p0 creatures has haste; p0 creatures others +1
activate Runeclaw Bear -> p1
: Runeclaw Bear tapped; p1 life -2
# Arlinn, Voice of the Pack
-2
: p0 gets Wolf 2/2 [green]; Wolf counter +1/+1 1
# Arlinn, the Pack's Hope
+1
~
to p1 upkeep
cast Elvish Mystic
= Elvish Mystic 2/2
= Elvish Mystic +1/+1 1
-3
: p0 gets 2 Wolf 2/2 [green]
# Arlinn, the Moon's Fury
+2
: p0 mana RG
0
: Arlinn, the Moon's Fury 5/5; Arlinn, the Moon's Fury is creature, Werewolf; Arlinn, the Moon's Fury isnt planeswalker, Arlinn; Arlinn, the Moon's Fury has trample, indestructible, haste
# Ashiok, Dream Render
-1 -> p1
: p1 mills 4; p1 graveyard exiled; p2 graveyard exiled
-1 -> p0 | p1 hand: Lay of the Land
: p0 mills 4; p1 graveyard exiled; p2 graveyard exiled
to p1 main
p1 cast Lay of the Land
= p1 hand Air Elemental
# Ashiok, Nightmare Muse
+1
: p0 gets Nightmare 2/3 [blue, black, others 1]
to p1 main
attack Hill Giant at p0 / Nightmare blocks Hill Giant
= p1 exile Swamp; Negate
= p2 exile Murder; Gray Ogre
= p0 exile none
-3 -> Hill Giant; 1:Cancel
: Hill Giant to hand; p1 hand Cancel to exile
-7 -> Lightning Bolt; p1; Air Elemental; Divination | p1 exile: Lightning Bolt; Air Elemental | p2 exile: Divination
: p1 exile Lightning Bolt to graveyard; p1 life -3; p1 exile Air Elemental to p0 board; p2 exile Divination to graveyard; p0 draws 2
# Ashiok, Nightmare Weaver
+2 -> p1
: p1 exiles top 3
to p0 main
loyalty -X -> 5; Air Elemental
= p0 board has Air Elemental
= Air Elemental is Nightmare
= Air Elemental is Elemental
= Ashiok, Nightmare Weaver loyalty 7
-10
: p1 hand exiled; p1 graveyard exiled; p2 hand exiled; p2 graveyard exiled
# Ashiok, Sculptor of Fears
+2
: p0 draws 1; p0 mills 2; p1 mills 2; p2 mills 2
-5 -> Scathe Zombies
: p1 graveyard Scathe Zombies to p0 board
-11 -> p1
: p1 creatures to p0
# Ashiok, Wicked Manipulator
+1 -> Serra Angel
: p0 library Serra Angel to exile; p0 library Mind Stone to hand
-2
: p0 gets 2 Nightmare 1/1 [black, others 1]
activate Greed
: p0 pays 1; p0 exiles top 2; p0 draws 1
to p0 combat
: each Nightmare counter +1/+1 1
-7 -> p1 | p0 exile: Hill Giant | p1 exile: Craw Wurm
: p1 exiles top 4
# Basri Ket
+1 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 1; Runeclaw Bear has indestructible
-2
~
attack Runeclaw Bear at p1; Memnite at p1 -> p1; p1
= p1 life 15
= p0 count Soldier 2
-6
: p0 emblem
to p0 combat
: p0 gets Soldier 1/1 [white]; p0 creatures counter +1/+1 1
# Basri, Devoted Paladin
+1 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 1; Runeclaw Bear has vigilance
-1
~
attack Runeclaw Bear at p1; Memnite at p2
= p1 life 17
= p2 life 18
= Memnite 2/2
-6
: p0 creatures +2/+2; p0 creatures has flying
# Calix, Destiny's Hand
+1 -> Glorious Anthem | p0 library: Opt; Glorious Anthem; Mountain; Mind Stone; Serra Angel
: p0 library Glorious Anthem to hand; p0 bottoms 3 any
-3 -> Hill Giant; Greed | p0 hand: Naturalize
: Hill Giant exiled
cast Naturalize -> Greed
= p1 board has Hill Giant
-7 | p0 graveyard: Exploration; Leyline of Sanctity; Shock
: p0 graveyard Exploration to board; p0 graveyard Leyline of Sanctity to board
# Chandra Ablaze
+1 -> p1; Shock
: p0 discards Shock; p1 life -4
+1 -> p1; Elvish Mystic
: p0 discards Elvish Mystic
-2
: p0 hand discarded; p0 draws 3; p1 hand discarded; p1 draws 3; p2 hand discarded; p2 draws 3
-7 -> Lightning Strike; p1; Shock; p2 | p0 graveyard: Lightning Strike; Shock; Opt; Hill Giant
: p1 life -3; p2 life -2
# Chandra Nalaar
+1 -> p1
: p1 life -1
-X X=3 -> Hill Giant
: Hill Giant dies
-8 -> p1
: p1 life -10; p1 creatures dies
# Chandra, Acolyte of Flame
0 | p0 board: Koth of the Hammer; Ajani Goldmane
: Chandra, Acolyte of Flame counter loyalty 1; Koth of the Hammer counter loyalty 1
0 #2
: p0 gets 2 Elemental 1/1 [red, haste]
to p0 end
: Elemental gone; Elemental gone
-2 -> Lightning Strike; Lightning Strike; p1
: p0 graveyard Lightning Strike to exile; p0 pays 2; p1 life -3
# Chandra, Awakened Inferno
+2
: p1 emblem; p2 emblem
to p1 main
= p1 life 19
= p2 life 20
to p2 main
= p2 life 19
to p0 main
= p0 life 20
-3 | p0 board: Fire Elemental; Runeclaw Bear
: Runeclaw Bear dies; Hill Giant dies; Wind Drake dies; Craw Wurm damage 3; Ornithopter dies
-X X=3 -> Hill Giant
: Hill Giant exiled
# Chandra, Bold Pyromancer
+1 -> p1
: p0 mana RR; p1 life -2
-3 -> Hill Giant
: Hill Giant dies
-7 -> p1 | p1 board: Hill Giant; Koth of the Hammer; Sol Ring
: p1 life -10; Hill Giant dies; Koth of the Hammer dies
# Chandra, Chill of Compliance
+1 -> Opt | p0 library: Opt; Shock
: p0 library Opt to hand
+1 -> Serra Angel
: p0 mills 1
+1 #2
: p0 mana U
-X X=2 -> Hill Giant
: Hill Giant tapped; Hill Giant counter stun 2
-6
: p0 emblem
cast Shock -> p1
: p0 pays 1; p0 discards Shock; p0 draws 1; p1 life -2
# Chandra, Dressed to Kill
+1 -> p1
: p0 mana R; p1 life -1
+1 #2 | p0 library: Lightning Bolt; Opt
: p0 exiles top 1
cast Lightning Bolt -> p1
= p1 life 17
+1 #2 | p0 library: Opt; Opt
: p0 exiles top 1
= p0 cant cast Opt
-7 | p0 library: Lightning Bolt; Opt; Hill Giant; Mountain; Mind Stone; Shock
: p0 exiles top 5; p0 emblem
= p0 cant cast Opt
= p0 cant play Mountain
cast Hill Giant -> p1
= p1 life 16
# Chandra, Fire Artisan
+1 | p0 library: Mountain; Opt
: p0 exiles top 1
play Mountain
= p0 exile none
-7 -> p1
: p0 exiles top 7; p1 life -7
cast Mind Stone
= p0 board has Mind Stone
start | p1 hand: Shock
p1 cast Shock -> Chandra, Fire Artisan; 0:p1
= p1 life 18
= Chandra, Fire Artisan loyalty 8
# Chandra, Fire of Kaladesh
start | p0 hand: Shock; Shock
activate Chandra, Fire of Kaladesh -> p1
: p1 life -1; Chandra, Fire of Kaladesh tapped
cast Shock -> p2
= Chandra, Fire of Kaladesh untapped
activate Chandra, Fire of Kaladesh -> p1
cast Shock -> p2
activate Chandra, Fire of Kaladesh -> p1
= p1 life 17
= no Chandra, Fire of Kaladesh
= Chandra, Roaring Flame loyalty 4
# Chandra, Roaring Flame
+1 -> p1
: p1 life -2
-2 -> Wind Drake
: Wind Drake dies
-7
: p1 life -6; p2 life -6; p1 emblem; p2 emblem
to p1 main
= p1 life 11
# Chandra, Flame's Catalyst
+1
: p1 life -3; p2 life -3
-2 -> Lightning Strike; Lightning Strike; p1
: p0 graveyard Lightning Strike to exile; p0 pays 2; p1 life -3
-8
: p0 hand discarded; p0 draws 7
cast Serra Angel -> alt
= p0 board has Serra Angel
= p0 untapped 20
# Chandra, Flame's Fury
+1 -> p1
: p1 life -2
-2 -> Hill Giant
: Hill Giant dies; p1 life -2
-8 -> p1
: p1 life -10; p1 creatures dies
# Chandra, Flamecaller
+1
: p0 gets 2 Elemental 3/1 [red, haste]
to p0 end
: Elemental gone; Elemental gone
0
: p0 hand discarded; p0 draws 3
-X X=2
: Runeclaw Bear dies; Memnite dies; Hill Giant damage 2; Wind Drake dies; Craw Wurm damage 2; Ornithopter dies
# Chandra, Flameshaper
+2 -> Mind Stone
: p0 mana RRR; p0 exiles top 3
= p0 cant cast Opt
cast Mind Stone
= p0 board has Mind Stone
+1 -> Runeclaw Bear
: p0 gets Runeclaw Bear 2/2 [green, haste, Bear, others 1]
to p0 end
: token Runeclaw Bear gone
-4 -> Hill Giant; Craw Wurm; Wind Drake; 3 to Hill Giant; 4 to Craw Wurm
: Hill Giant dies; Craw Wurm dies; Wind Drake damage 1
# Chandra, Heart of Fire
+1
: p0 hand discarded; p0 exiles top 3
cast Mind Stone
= p0 board has Mind Stone
+1 #2 -> p1
: p1 life -2
-9 -> Lightning Strike; Shock | p0 library: Opt; Shock; Hill Giant
: p0 graveyard Lightning Strike to exile; p0 library Shock to exile; p0 shuffles; p0 mana RRRRRR
cast Shock -> p1
= p1 life 18
# Chandra, Hope's Beacon
start | p0 hand: Shock; Shock
cast Shock -> p1; p2
= p1 life 18
= p2 life 18
cast Shock -> p1
= p1 life 16
= p2 life 18
+2 -> red; blue
: p0 mana RU
+1 | p0 library: Shock; Lightning Bolt; Hill Giant; Mountain; Opt
: p0 exiles top 5
= p0 cant cast Hill Giant
to p0 main
cast Lightning Bolt -> p1; p1
= p1 life 14
= p0 cant cast Opt
-X X=3 -> Hill Giant; p1
: Hill Giant dies; p1 life -3
# Chandra, Legacy of Fire
+1 | p0 board: Koth of the Hammer
: p0 mana RR
0 -> Chandra, Legacy of Fire
: Chandra, Legacy of Fire counter loyalty -1; p0 exiles top 1
cast Serra Angel
to p0 end
: p1 life -1; p2 life -1
# Chandra, Novice Pyromancer
+1 | p0 board: Fire Elemental; Runeclaw Bear
: Fire Elemental +2/+0
-1
: p0 mana RR
-2 -> p1
: p1 life -2
# Chandra, Pyrogenius
+2
: p1 life -2; p2 life -2
-3 -> Craw Wurm
: Craw Wurm dies
-10 -> p1
: p1 life -6; p1 creatures dies
# Chandra, Pyromaster
+1 -> p1; Wind Drake
: p1 life -1; Wind Drake damage 1
attack Runeclaw Bear at p1 / Wind Drake blocks Runeclaw Bear
= p1 life 17
0 | p0 library: Mountain; Opt
: p0 exiles top 1
play Mountain
= p0 exile none
-7 -> Shock; Shock; p1; Shock; p1; Shock; p2 | p0 library: Shock; Mountain; Hill Giant
: p0 exiles top 10; p1 life -4; p2 life -2
# Chandra, Spark Hunter
+2 -> yes; Pay with 2; Shock
: p0 discards Shock; p0 draws 1
+2 -> yes; Pay with 1
: Memnite dies; p0 draws 1
+2 -> no
~ may
0
: p0 gets Vehicle [artifact, others 2]
to p0 combat -> Vehicle
: Vehicle 3/2; Vehicle is creature; Vehicle has haste
-7 | p0 hand: Ornithopter
: p0 emblem
cast Ornithopter -> p1
= p1 life 17
# Chandra, Torch of Defiance
+1 -> none
: p0 exiles top 1; p1 life -2; p2 life -2
+1 -> Mind Stone | p0 library: Mind Stone
: p0 library Mind Stone to board; p0 pays 2
+1 #2
: p0 mana RR
-3 -> Craw Wurm
: Craw Wurm dies
-7
: p0 emblem
cast Elvish Mystic -> p1
= p1 life 15
# Chandra, the Firebrand
+1 -> p1
: p1 life -1
-2
~
cast Shock -> p1; p2
= p1 life 18
= p2 life 18
-6 -> p1; p2; Hill Giant; Craw Wurm; Runeclaw Bear; Wind Drake
: p1 life -6; p2 life -6; Hill Giant dies; Craw Wurm dies; Runeclaw Bear dies; Wind Drake dies
# Comet, Stellar Pup (seed 2)
0
: Comet, Stellar Pup counter loyalty +2; p0 gets 2 Squirrel 1/1 [green, haste]
= loyalty spent
to p1 upkeep
= Squirrel lacks haste
# Comet, Stellar Pup (seed 18)
0 -> Bonesplitter
: Comet, Stellar Pup counter loyalty -1; p0 graveyard Bonesplitter to hand
# Comet, Stellar Pup (seed 1)
0 -> p1
: p1 life -10; Comet, Stellar Pup counter loyalty -2
# Comet, Stellar Pup (seed 6)
0
: Comet, Stellar Pup counter loyalty +1
loyalty 0
loyalty 0
= loyalty spent
# Commodore Guff
+1
: p0 gets Wizard 1/1 [red, others 1]
-3 | p0 board: Koth of the Hammer
: p0 draws 2; p1 life -2; p2 life -2
to p0 end -> Koth of the Hammer
: Koth of the Hammer counter loyalty 1
# Dack Fayden
+1 -> p1; 1:Cancel; 1:Grizzly Bears
: p1 draws 2; p1 discards Cancel; p1 discards Grizzly Bears
-2 -> Sol Ring
: Sol Ring to p0
-6
: p0 emblem
cast Shock -> Hill Giant
= p0 board has Hill Giant
# Dakkon, Shadow Slayer (hand)
start
cast Dakkon, Shadow Slayer
= Dakkon, Shadow Slayer loyalty 20
# Dakkon, Shadow Slayer
+1 -> Serra Angel
: p0 library Serra Angel to graveyard
-3 -> Hill Giant
: Hill Giant exiled
-6 -> Bonesplitter
: p0 graveyard Bonesplitter to board
# Daretti, Ingenious Iconoclast
+1
: p0 gets Construct 1/1 [artifact, defender]
-1 -> Hill Giant; yes
: Memnite dies; Hill Giant dies
-6 -> Bonesplitter
: p0 gets 3 Bonesplitter [artifact, Equipment, others 3]
-6 -> Memnite
: p0 gets 3 Memnite 1/1 [artifact, Construct]
# Daretti, Scrap Savant
+2 -> Shock; Elvish Mystic
: p0 hand discarded; p0 draws 2
-2 -> Bonesplitter
: Memnite dies; p0 graveyard Bonesplitter to board
-10 | p0 hand: Shatter
: p0 emblem
cast Shatter -> Memnite
= p0 graveyard has Memnite
to p0 end
: p0 graveyard Memnite to board
# Davriel, Rogue Shadowmage
-1 -> p1; 1:Cancel
: p1 discards Cancel
to p1 main
= p1 life 18
to p2 main
= p2 life 18
to p0 main
= p0 life 20
# Dihada, Binder of Wills
+2 -> Isamaru, Hound of Konda | p0 board: Isamaru, Hound of Konda
: Isamaru, Hound of Konda has vigilance, lifelink, indestructible
-3 -> Isamaru, Hound of Konda | p0 library: Isamaru, Hound of Konda; Opt; Shock; Mountain; Serra Angel
: p0 library Isamaru, Hound of Konda to hand; p0 mills 3; p0 gets 3 Treasure [artifact, others 1]
-11 | p1 board: Hill Giant (tapped); Sol Ring
: Hill Giant to p0; Hill Giant untapped; Sol Ring to p0; Craw Wurm to p0; Ornithopter to p0; Hill Giant has haste; Sol Ring has haste; Craw Wurm has haste; Ornithopter has haste; Runeclaw Bear has haste; Memnite has haste; Greed has haste; Dihada, Binder of Wills has haste
# Domri Rade
+1 -> yes
: p0 library Serra Angel to hand
+1 | p0 library: Opt
~ no creature
= p0 top Opt
-2 -> Runeclaw Bear; Wind Drake
: Runeclaw Bear dies; Wind Drake dies
-7
: p0 emblem; p0 creatures has double strike, trample, hexproof, haste
# Domri, Anarch of Bolas
+1 -> red | p1 hand: Counterspell | p1 lands: 2 Island
: p0 mana R
= Runeclaw Bear 3/2
cast Elvish Mystic ...
p1 cast Counterspell -> Elvish Mystic
= p0 board has Elvish Mystic
-2 -> Runeclaw Bear; Hill Giant
: Runeclaw Bear dies; Hill Giant dies
# Domri, Chaos Bringer
+1 -> green | p0 lands: Forest | p0 hand: Runeclaw Bear | p0 board: Memnite
: p0 mana G
cast Runeclaw Bear -> no
= Runeclaw Bear has haste
-3 -> Serra Angel | p0 library: Serra Angel; Opt; Centaur Courser; Shock; Mountain
: p0 library Serra Angel to hand; p0 bottoms 3 any
-8
: p0 emblem
to p0 end
: p0 gets Beast 4/4 [red, green, trample]
to p1 end
= p0 count Beast 2
# Domri, City Smasher
+2
: p0 creatures +1/+1; p0 creatures has haste
-3 -> p1
: p1 life -3
-8
: p0 creatures counter +1/+1 3; p0 creatures has trample
# Dovin Baan
+1 -> Hill Giant
: Hill Giant 0/3
+1 -> Prodigal Sorcerer | p1 board: Prodigal Sorcerer
: Prodigal Sorcerer -2/1
= p1 cant activate Prodigal Sorcerer
-1
: p0 life +2; p0 draws 1
-7 | p1 board: Hill Giant (tapped); Wind Drake (tapped); Sol Ring (tapped)
: p0 emblem
to p1 main -> 1:Hill Giant; 1:Wind Drake
= Hill Giant untapped
= Wind Drake untapped
= Sol Ring tapped
# Dovin, Architect of Law
+1
: p0 life +2; p0 draws 1
-1 -> Hill Giant
: Hill Giant tapped
to p1 main
= Hill Giant tapped
to p2 main
to p1 main
= Hill Giant untapped
-9 -> p1
: p1 permanents tapped
to p1 main
= Hill Giant tapped
= Sol Ring tapped
= p1 untapped 0
to p2 main
to p1 main
= Hill Giant untapped
# Dovin, Grand Arbiter
+1
~
attack Runeclaw Bear at p1; Memnite at p2
= Dovin, Grand Arbiter loyalty 13
-1
: p0 gets Thopter 1/1 [artifact, flying]; p0 life +1
-7 -> Serra Angel; Opt; Naturalize
: p0 library Serra Angel to hand; p0 library Opt to hand; p0 library Naturalize to hand; p0 bottoms 7 any
# Dovin, Hand of Control
-1 -> Hill Giant | p1 hand: Shock | p1 lands: 2 Mountain
~
p1 cast Shock -> p0
= p1 untapped 0
cast Shock -> Hill Giant
= p1 board has Hill Giant
to p1 main
attack Hill Giant at p0
= p0 life 18
# Ellywick Tumblestrum
+1 -> Lost Mine of Phandelver; Serra Angel
: p0 library Serra Angel to bottom
-2 -> Isamaru, Hound of Konda | p0 library: Isamaru, Hound of Konda; Opt; Shock; Mountain; Serra Angel; Naturalize; Negate
: p0 library Isamaru, Hound of Konda to hand; p0 life +3; p0 bottoms 5 any
-2 -> Serra Angel
: p0 library Serra Angel to hand; p0 bottoms 5 any
-7
: p0 emblem; p0 creatures has trample, haste
# Ellywick Tumblestrum
start
loyalty +1 -> Lost Mine of Phandelver
to p1 main
to p0 main
loyalty +1 -> Goblin Lair
to p1 main
to p0 main
loyalty +1 -> Dark Pool
to p1 main
to p0 main
loyalty +1
= Runeclaw Bear 2/2
to p1 main
to p0 main
loyalty -7
= Runeclaw Bear 4/4
= Goblin 3/3
= Goblin has haste
# Elminster
+2 -> Opt | p0 hand: Divination
: p0 draws 1; p0 library Opt to bottom
cast Divination
= p0 untapped 19
-3
: p0 exiles top 1; p0 gets 5 Faerie Dragon 1/1 [blue, flying]
# Elspeth Resplendent
+1 -> Runeclaw Bear; lifelink
: Runeclaw Bear counter +1/+1 1; Runeclaw Bear counter lifelink 1; Runeclaw Bear has lifelink
-3 -> Mind Stone
: p0 library Mind Stone to board; Mind Stone counter shield 1; p0 bottoms 6 any
-7
: p0 gets 5 Angel 3/3 [white, flying]
# Elspeth Tirel
+2
: p0 life +2
-2
: p0 gets 3 Soldier 1/1 [white]
-5
: Runeclaw Bear dies; Memnite dies; Greed dies; Hill Giant dies; Wind Drake dies; Sol Ring dies; Craw Wurm dies; Ornithopter dies
# Elspeth, Knight-Errant
+1
: p0 gets Soldier 1/1 [white]
+1 #2 -> Runeclaw Bear
: Runeclaw Bear +3/+3; Runeclaw Bear has flying
-8
: p0 emblem; p0 creatures has indestructible; p0 lands has indestructible; Greed has indestructible
# Elspeth, Storm Slayer
+1
: p0 gets 2 Soldier 1/1 [white]
0
: p0 creatures counter +1/+1 1; p0 creatures has flying
-3 -> Hill Giant
: Hill Giant dies
# Elspeth, Sun's Champion
+1
: p0 gets 3 Soldier 1/1 [white]
-3 | p0 board: Fire Elemental; Runeclaw Bear
: Fire Elemental dies; Craw Wurm dies
-7
: p0 emblem; p0 creatures +2/+2; p0 creatures has flying
# Elspeth, Sun's Nemesis
-1 -> Runeclaw Bear; Memnite
: Runeclaw Bear +2/+1; Memnite +2/+1
-2
: p0 gets 2 Human Soldier 1/1 [white]
-3
: p0 life +5
# Elspeth, Undaunted Hero
+2 -> Runeclaw Bear; Memnite
: Runeclaw Bear counter +1/+1 1; Memnite counter +1/+1 1
-2 -> Library; Sunlit Hoplite | p0 library: Opt; Sunlit Hoplite
: p0 library Sunlit Hoplite to board; p0 shuffles
-8
: p0 creatures +3/+3; p0 creatures has flying
# Estrid, the Masked
+2 | p0 board: Runeclaw Bear (tapped); Memnite (tapped); Holy Strength (on Runeclaw Bear)
: Runeclaw Bear untapped
-1 -> Runeclaw Bear
: p0 gets Mask [white, enchantment, Aura, umbra armor, others 2]
-7 -> Runeclaw Bear | p0 library: Exploration; Holy Strength; Opt; Shock; Mountain; Serra Angel; Mind Stone; Naturalize
: p0 mills 7; p0 graveyard Exploration to board; p0 graveyard Holy Strength to board; Runeclaw Bear 3/4
# Freyalise, Llanowar's Fury
+2
: p0 gets Elf Druid 1/1 [green, others 1]
-2 -> Sol Ring
: Sol Ring dies
-6 | p0 board: Runeclaw Bear; Memnite; Centaur Courser
: p0 draws 2
# Garruk Relentless
0 -> Wind Drake
: Wind Drake dies; Garruk Relentless counter loyalty -2
0 #2
: p0 gets Wolf 2/2 [green]
# Garruk Relentless (loyalty 5)
0 -> Hill Giant
: Hill Giant dies; Garruk Relentless counter loyalty -3; Garruk Relentless turns into Garruk, the Veil-Cursed
# Garruk, the Veil-Cursed
+1
: p0 gets Wolf 1/1 [black, deathtouch]
-1 -> Memnite; Serra Angel
: Memnite dies; p0 library Serra Angel to hand; p0 shuffles
-3
: p0 creatures +1/+1; p0 creatures has trample
# Garruk Wildspeaker
+1 -> Plains; Island | p0 lands: Plains (tapped); Island (tapped); Swamp (tapped)
: Plains untapped; Island untapped
-1
: p0 gets Beast 3/3 [green]
-4
: p0 creatures +3/+3; p0 creatures has trample
# Garruk, Apex Predator
+1 -> Koth of the Hammer | p1 board: Koth of the Hammer
: Koth of the Hammer dies
+1
: p0 gets Beast 3/3 [black, deathtouch]
-3 -> Craw Wurm
: Craw Wurm dies; p0 life +4
-8 -> p1
: p1 emblem
attack Runeclaw Bear at p1; Memnite at p2
= p1 life 13
= p2 life 19
# Garruk, Caller of Beasts
+1
: p0 library Serra Angel to hand; p0 library Centaur Courser to hand; p0 bottoms 3 any
-3 -> Elvish Mystic | p0 hand: Hill Giant; Elvish Mystic
: p0 hand Elvish Mystic to board
-7
: p0 emblem
cast Elvish Mystic -> yes; Serra Angel
= p0 board has Serra Angel; Elvish Mystic
# Garruk, Curse Breaker
+2 -> Plains; Island | p0 lands: Plains (tapped); Island (tapped); Swamp (tapped)
: Plains untapped; Island untapped
-3
: p0 gets Beast 4/4 [green, trample]; p0 draws 1
-4
~
attack Runeclaw Bear at p1; Memnite at p1
= p1 life 13
# Garruk, Cursed Huntsman
0 | p1 hand: Shock
: p0 gets 2 Wolf 2/2 [black, green, others 1]
p1 cast Shock -> Wolf
= Garruk, Cursed Huntsman loyalty 11
-3 -> Hill Giant
: Hill Giant dies; p0 draws 1
-6
: p0 emblem; p0 creatures +3/+3; p0 creatures has trample
# Garruk, Primal Hunter
+1
: p0 gets Beast 3/3 [green]
-3
: p0 draws 2
-6 | p0 lands: 3 Forest
: p0 gets 3 Wurm 6/6 [green]
# Garruk, Savage Herald
+1
: p0 library Serra Angel to hand
+1 | p0 library: Opt; Shock
: p0 bottoms 1
-2 -> Runeclaw Bear; Hill Giant
: Hill Giant damage 2
-7
: p0 creatures others +1
attack Runeclaw Bear at p1  / Hill Giant blocks Runeclaw Bear -> yes
= p1 life 18
# Garruk, Unleashed
+1 -> Runeclaw Bear
: Runeclaw Bear +3/+3; Runeclaw Bear has trample
-2
: p0 gets Beast 3/3 [green]
-2 | p0 board: Greed
: p0 gets Beast 3/3 [green]; Garruk, Unleashed counter loyalty 1
-7
: p0 emblem
to p0 end -> yes; Serra Angel
: p0 library Serra Angel to board; p0 shuffles
# Garruk, Veiled Butcher
+2 -> Craw Wurm
: Craw Wurm 2/3
+2 -> Memnite
: Memnite dies
-2 -> 0:Memnite; 1:Wind Drake; 2:Ornithopter
: Memnite dies; Wind Drake exiled; Ornithopter exiled; p0 gets Beast 4/4 [green, trample]
-3
: p1 hand discarded; p2 hand discarded; p0 draws 1
-3 | p1 hand: Cancel; Forest
: p1 hand discarded; p2 hand discarded; p0 draws 2
# Geyadrone Dihada
+1 -> Hill Giant
: p1 life -2; p2 life -2; p0 life +2; Hill Giant counter corruption 1
-3 -> Hill Giant | p1 board: Hill Giant (tapped)
: Hill Giant to p0; Hill Giant untapped; Hill Giant counter corruption 1; Hill Giant has haste
-7 | p1 board: Hill Giant (corruption 1); Wind Drake
: Hill Giant to p0
# Gideon Blackblade
+1 -> Runeclaw Bear; lifelink
: Runeclaw Bear has lifelink
= Gideon Blackblade 4/4
= Gideon Blackblade has indestructible
= Gideon Blackblade is Planeswalker
to p1 main
= Gideon Blackblade isnt Creature
-6 -> Sol Ring
: Sol Ring exiled
start | p1 hand: Shock
p1 cast Shock -> Gideon Blackblade
= Gideon Blackblade loyalty 10
# Gideon Jura
+2 -> p1
~
to p1 main2
= Gideon Jura loyalty 7
-2 -> Hill Giant | p1 board: Hill Giant (tapped)
: Hill Giant dies
0 | p1 hand: Shock
: Gideon Jura 6/6; Gideon Jura is creature, Human, Soldier
p1 cast Shock -> Gideon Jura
= Gideon Jura loyalty 10
to p1 main
= Gideon Jura isnt Creature
# Gideon of the Trials
+1 -> Hill Giant
~
to p1 main
attack Hill Giant at p0; Wind Drake at p0
= p0 life 18
0 | p1 hand: Shock
: Gideon of the Trials 4/4; Gideon of the Trials is creature, Human, Soldier; Gideon of the Trials has indestructible
p1 cast Shock -> Gideon of the Trials
= Gideon of the Trials loyalty 10
0 #2 | p1 hand: Shock | p0 life: 2
: p0 emblem
p1 cast Shock -> p0
= p0 life 0
= p0 can cast Shock
# Gideon, Ally of Zendikar
+1 | p1 hand: Shock
: Gideon, Ally of Zendikar 5/5; Gideon, Ally of Zendikar is creature, Human, Soldier, Ally; Gideon, Ally of Zendikar has indestructible
p1 cast Shock -> Gideon, Ally of Zendikar
= Gideon, Ally of Zendikar loyalty 11
0
: p0 gets Knight Ally 2/2 [white]
-4
: p0 emblem; p0 creatures +1/+1
# Gideon, Champion of Justice
+1 -> p1
: Gideon, Champion of Justice counter loyalty 2
0 | p1 hand: Shock
: Gideon, Champion of Justice 10/10; Gideon, Champion of Justice is creature, Human, Soldier; Gideon, Champion of Justice has indestructible
p1 cast Shock -> Gideon, Champion of Justice
= Gideon, Champion of Justice loyalty 10
-15
: all others exiled
# Gideon, Martial Paragon
+2 | p0 board: Runeclaw Bear (tapped); Memnite
: Runeclaw Bear untapped; p0 creatures +1/+1
0
: Gideon, Martial Paragon 5/5; Gideon, Martial Paragon is creature, Human, Soldier; Gideon, Martial Paragon has indestructible
-10
: p0 creatures +2/+2; p1 creatures tapped; p2 creatures tapped
# Gideon, the Oathsworn
+2 | p1 hand: Shock
: Gideon, the Oathsworn 5/5; Gideon, the Oathsworn is creature, Soldier
p1 cast Shock -> Gideon, the Oathsworn
= Gideon, the Oathsworn loyalty 12
-9
: Gideon, the Oathsworn exiled; p1 creatures exiled; p2 creatures exiled
start
attack Runeclaw Bear at p1; Memnite at p1
= p1 life 15
= Memnite +1/+1 1
# Grand Master of Flowers (loyalty 3)
+1 -> Hill Giant
~
to p1 main
= p1 cant attack Hill Giant
= p1 can attack Wind Drake
+1 #2 -> Library; Monk of the Open Hand | p0 library: Opt; Monk of the Open Hand
: p0 library Monk of the Open Hand to hand; p0 shuffles
# Grand Master of Flowers (loyalty 6)
+1 -> Hill Giant
: Grand Master of Flowers 7/7; Grand Master of Flowers is creature, Dragon, God; Grand Master of Flowers isnt planeswalker, Bahamut; Grand Master of Flowers has flying, indestructible
= Grand Master of Flowers has flying
# Grist, Voracious Larva
start | p0 hand: Reanimate
cast Reanimate -> Savannah Lions; yes
= Grist, the Plague Swarm loyalty 3
= no Grist, Voracious Larva
= p0 board has Savannah Lions
# Grist, the Plague Swarm
+1 | p0 library: Murder; Opt; Shock
: p0 gets Insect 1/1 [black, green]; p0 mills 2; Insect counter deathtouch 1; Insect has deathtouch
+1
: p0 gets Insect 1/1 [black, green]; p0 mills 2
-2 -> Sol Ring
: Sol Ring dies
-6
: p0 gets Savannah Lions 1/1 [black, green, Insect]
# Grist, the Hunger Tide
+1 | p0 library: Giant Cockroach; Opt; Shock
: p0 gets 2 Insect 1/1 [black, green]; p0 mills 2; Grist, the Hunger Tide counter loyalty 1
-2 -> yes; Memnite; Hill Giant
: Memnite dies; Hill Giant dies
-5
: p1 life -1; p2 life -1
# Huatli, Dinosaur Knight
p0 board: Colossal Dreadmaw; Memnite
+2 -> Colossal Dreadmaw
: Colossal Dreadmaw counter +1/+1 2
-3 -> Colossal Dreadmaw; Hill Giant
: Hill Giant dies
-7
: Colossal Dreadmaw +4/+4
# Huatli, Radiant Champion
+1
: Huatli, Radiant Champion counter loyalty 2
-1 -> Runeclaw Bear
: Runeclaw Bear +2/+2
-8
: p0 emblem
cast Elvish Mystic -> yes
: p0 hand Elvish Mystic to board; p0 pays 1; p0 draws 1
# Huatli, Warrior Poet
+2
: p0 life +2
0
: p0 gets Dinosaur 3/3 [green, trample]
-X X=3 -> Hill Giant; Wind Drake; 1 to Hill Giant
: Hill Giant damage 1; Wind Drake dies
attack Runeclaw Bear at p1 / Hill Giant blocks Runeclaw Bear
= p1 life 18
# Huatli, the Sun's Heart
-3 | p0 board: Ornithopter; Colossal Dreadmaw
: p0 life +6
start | p0 board: Ornithopter
attack Ornithopter at p1
= p1 life 18
# Teferi Akosa of Zhalfir
+1 -> Elvish Mystic
: p0 draws 2; p0 discards Elvish Mystic
+1 -> no; Shock; Mind Stone
: p0 draws 2; p0 discards Shock; p0 discards Mind Stone
-2 | p0 board: White Knight; Memnite
: p0 emblem; White Knight +1/+0; White Knight others +2
-3 -> Runeclaw Bear; Memnite; Sol Ring
: Runeclaw Bear tapped; Memnite tapped; Sol Ring to bottom; p1 shuffles
# Teferi Akosa of Zhalfir
-2 | p0 board: White Knight; Memnite | p1 hand: 2 Shock | p1 lands: 4 Mountain
?
to p1 main
p1 cast Shock -> White Knight; no
= White Knight damage 0
p1 cast Shock -> White Knight; yes
= no White Knight
# Jace Beleren
+2
: p0 draws 1; p1 draws 1; p2 draws 1
-1 -> p1
: p1 draws 1
-10 -> p1
: p1 mills 20
# Jace Reawakened (hand)
start
= p0 cant cast Jace Reawakened
to p0 main
= p0 can cast Jace Reawakened
# Jace Reawakened
+1 -> Shock
: p0 draws 1; p0 discards Shock
+1 #2 -> Shock
: p0 hand Shock to exile
= p0 cant cast Shock
to p0 main
cast Shock -> p1
= p0 untapped 20
= p1 life 18
-6
~
cast Shock -> p1; p2
= p1 life 18
= p2 life 18
# Jace, Arcane Strategist
+1
: p0 draws 1
activate Greed -> Runeclaw Bear
: p0 pays 1; p0 life -2; p0 draws 1; Runeclaw Bear counter +1/+1 1
-7
~
attack Runeclaw Bear at p1 / Hill Giant blocks Runeclaw Bear
= p1 life 18
# Jace, Architect of Thought
+1
~
to p1 main
attack Hill Giant at p0; Wind Drake at p0
= p0 life 17
-2 -> p1; 1:Serra Angel; Pile 1
: p0 library Serra Angel to hand; p0 bottoms 2 any
-8 -> Mind Stone; Air Elemental; Murder; Mind Stone; Air Elemental; Murder; Craw Wurm
: p0 library Mind Stone to board; p0 shuffles; p1 library Air Elemental to p0 board; p1 shuffles; p2 library Murder to graveyard; p2 shuffles; Craw Wurm dies
# Jace, Cunning Castaway
+1
~
attack Runeclaw Bear at p1; Memnite at p1 -> Shock
= p0 graveyard has Shock
= p0 hand Elvish Mystic; Serra Angel
-2
: p0 gets Illusion 2/2 [blue, others 1]
cast Shock -> Illusion
= no Illusion
-5
: p0 gets 2 Jace, Cunning Castaway [blue, Planeswalker Jace, others 3]; each token Jace, Cunning Castaway counter loyalty 3
# Jace, Ingenious Mind-Mage
+1
: p0 draws 1
+1 #2 | p0 board: Runeclaw Bear (tapped); Memnite (tapped)
: p0 creatures untapped
-9 -> Hill Giant; Wind Drake; Craw Wurm
: Hill Giant to p0; Wind Drake to p0; Craw Wurm to p0
# Jace, Memory Adept
+1 -> p1
: p0 draws 1; p1 mills 1
0 -> p1
: p1 mills 10
-7 -> p1; p2
: p1 draws 20; p2 draws 20
# Jace, Mirror Mage
+1 -> Serra Angel; Mind Stone
: p0 bottoms 2 any
0
: p0 draws 1; Jace, Mirror Mage counter loyalty -5
# Jace, Mirror Mage (hand)
start
cast Jace, Mirror Mage -> Optional cost 2
= p0 count Jace 2
= p0 untapped 15
# Jace, Multiverse Architect
+1 -> Shock
: p0 draws 2; p0 hand Shock to bottom
-3 -> Memnite | p0 library: Opt; Shock; Serra Angel; Mountain
: Memnite exiled; p0 library Serra Angel to board; p0 bottoms 2 any
start | p1 lands: Mountain
to p1 combat -> 1:no
= p1 cant attack Hill Giant at Jace, Multiverse Architect
= p1 can attack Hill Giant
# Jace, Reality Sculptor
+1
: p0 gets Jace [blue, Planeswalker Jace, others 2]; Jace counter loyalty 4
-3
~
to p1 main
attack Hill Giant at p0; Wind Drake at Jace, Reality Sculptor
= p0 life 20
= Jace, Reality Sculptor loyalty 7
# Jace, Reality Sculptor (loyalty 25)
0
: p1 exiles top 22; p2 exiles top 21
# Jace, Unraveler of Secrets
+1 -> Serra Angel
: p0 bottoms 1; p0 draws 1
-2 -> Hill Giant
: Hill Giant to hand
-8 | p1 hand: Shock; Shock | p1 lands: 5 Mountain
: p0 emblem
p1 cast Shock -> p0
= p0 life 20
p1 cast Shock -> p0
= p0 life 18
# Jace, Vryn's Prodigy
start | p0 graveyard: 4 Opt
activate Jace, Vryn's Prodigy -> Shock
= Jace, Telepath Unbound loyalty 5
start | p0 graveyard: 3 Opt
activate Jace, Vryn's Prodigy -> Shock
= Jace, Vryn's Prodigy tapped
# Jace, Telepath Unbound
+1 -> Hill Giant
: Hill Giant -2/+0
-3 -> Lightning Strike
~
cast Lightning Strike -> p1
= p1 life 17
= p0 exile Lightning Strike
-9
: p0 emblem
cast Shock -> p2; p1
: p0 discards Shock; p0 pays 1; p2 life -2; p1 mills 5
# Jace, Wielder of Mysteries
+1 -> p1
: p1 mills 2; p0 draws 1
-8 | p0 library: only 7 Opt
?
= p0 won
-8
: p0 draws 7
# Jace, the Living Guildpact
+1 -> Mind Stone
: p0 library Mind Stone to graveyard
-3 -> Hill Giant
: Hill Giant to hand
-8
?
= p0 hand size 7
= p0 graveyard size 0
= p0 library size 25
= p1 hand size 0
= p1 graveyard size 0
= p1 library size 27
= p2 library size 24
# Jace, the Mind Sculptor
+2 -> p1; yes
: p1 bottoms 1
+2 -> p1; no
~ may
0 -> Shock; Elvish Mystic
: p0 draws 3; p0 hand Shock to top; p0 hand Elvish Mystic to top
-1 -> Hill Giant
: Hill Giant to hand
-12 -> p1
: p1 library exiled; p1 hand Cancel to bottom; p1 hand Grizzly Bears to bottom; p1 shuffles
# Jace, the Perfected Mind
+1 -> Hill Giant
: Hill Giant -3/+0
-2 -> p1
: p1 mills 3; p0 draws 1
-2 -> p1 | p2 graveyard: 20 Shock
: p1 mills 3; p0 draws 3
-X X=3 -> p1
: p1 mills 9
# Jared Carthalion
+1
: p0 gets Kavu 3/3 [white, blue, black, red, green, trample]
-3 -> Baleful Strix; Memnite | p0 board: Baleful Strix; Memnite
: Baleful Strix counter +1/+1 2
-6 -> Baleful Strix | p0 graveyard: Baleful Strix; Shock
: p0 graveyard Baleful Strix to hand
-6 -> Fusion Elemental | p0 graveyard: Fusion Elemental; Shock
: p0 graveyard Fusion Elemental to hand; p0 draws 1; p0 gets 2 Treasure [artifact, others 1]
# Jaya Ballard
+1
: p0 mana RRR
= p0 can cast Shock
+1 #2 -> Shock; Elvish Mystic
: p0 hand discarded; p0 draws 2
-8
: p0 emblem
cast Lightning Strike -> p1
: p0 pays 2; p0 graveyard Lightning Strike to exile; p1 life -3
# Jaya, Fiery Negotiator
+1
: p0 gets Monk 1/1 [red, prowess, others 1]
-1 -> Mind Stone
: p0 exiles top 2
= p0 cant cast Serra Angel
cast Mind Stone
-2 -> Hill Giant
~
attack Runeclaw Bear at p2; Memnite at p2
= Hill Giant damage 2
-8
: p0 emblem
cast Shock -> p1; p1; p2
= p1 life 16
= p2 life 18
# Jaya, Venerated Firemage
-2 -> p1
: p1 life -2
cast Shock -> p1
= p1 life 15
# Jeska, Thrice Reborn
0 -> Runeclaw Bear
~
attack Runeclaw Bear at p1; Memnite at p1
= p1 life 13
-X X=2 -> p1; Hill Giant; Wind Drake
: p1 life -2; Hill Giant damage 2; Wind Drake dies
# Jiang Yanggu
+1 -> Runeclaw Bear
: Runeclaw Bear +2/+2
-1
: p0 gets Mowu 3/3 [legendary, green, Dog]
to p0 main
loyalty -1
= p0 count Mowu 1
-5 -> Runeclaw Bear
: Runeclaw Bear +20/+20; Runeclaw Bear has trample
# Jiang Yanggu, Wildcrafter
-1 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 1; Runeclaw Bear others +1
# Kaito Shizuki
+1 -> Shock
: p0 draws 1; p0 discards Shock
-2
: p0 gets Ninja 1/1 [blue, others 1]
-7 | p0 library: Opt; Air Elemental; Serra Angel
: p0 emblem
attack Runeclaw Bear at p1 -> Air Elemental
= p0 board has Air Elemental
start
attack Runeclaw Bear at p1
loyalty +1
= p0 hand Shock; Elvish Mystic; Serra Angel
# Kaito Shizuki (hand)
start
cast Kaito Shizuki
= Kaito Shizuki loyalty 3
to p0 end
= no Kaito Shizuki
to p0 main
= Kaito Shizuki loyalty 3
# Kaito, Bane of Nightmares
+1
: p0 emblem; Kaito, Bane of Nightmares +1/+1
= Kaito, Bane of Nightmares 4/5
= Kaito, Bane of Nightmares has hexproof
0 -> Serra Angel
: p0 mills 1
start
cast Shock -> p1
loyalty 0 -> Serra Angel
= p0 hand Elvish Mystic; Mind Stone
-2 -> Hill Giant
: Hill Giant tapped; Hill Giant counter stun 2
# Kaito, Cunning Infiltrator
+1 -> Runeclaw Bear; Shock
: p0 draws 1; p0 discards Shock
attack Runeclaw Bear at p1 / Hill Giant blocks Runeclaw Bear
= p1 life 18
= Kaito, Cunning Infiltrator loyalty 12
-2
: p0 gets Ninja 2/1 [blue]
-9 | p1 hand: Shock
: p0 emblem
p1 cast Shock -> p0
= p0 count Ninja 1
# Kaito, Dancing Shadow
+1 -> Hill Giant
~
to p1 main
= p1 cant attack Hill Giant
= p1 can attack Wind Drake
0
: p0 draws 1
-2
: p0 gets Drone 2/2 [artifact, deathtouch, others 1]
cast Shock -> Drone
: p0 pays 1; p0 discards Shock; Drone dies; p1 life -2; p2 life -2; p0 life +2
start
attack Runeclaw Bear at p1 -> Runeclaw Bear
= p0 hand has Runeclaw Bear
loyalty 0
loyalty 0
= p0 hand size 5
# Karn Liberated
+4 -> p1; 1:Cancel
: p1 hand Cancel to exile
-3 -> Hill Giant
: Hill Giant exiled
# Karn Liberated (loyalty 18)
-3 -> Hill Giant
: Hill Giant exiled
to p0 main
loyalty -14 -> 0:no; 1:no; 2:no
= p0 board has Hill Giant
= p0 life 20
= p0 hand size 7
= p1 hand size 7
# Karn, Living Legacy
+1
: p0 gets Powerstone [artifact, tapped, others 1]
-1 -> 3; Opt
: p0 pays 3; p0 library Opt to hand; p0 bottoms 2 any
# Karn, Living Legacy
-7
: p0 emblem
emblem -> p1
= Memnite tapped
= p1 life 19
# Karn, Scion of Urza
+1 -> p1; 1:Serra Angel
: p0 library Serra Angel to hand; p0 library Mind Stone to exile
to p0 main
loyalty -1
= p0 hand has Mind Stone
-1
~ none with silver counters
-2
: p0 gets Construct 0/0 [artifact, others 1]; Construct +2/+2
# Karn, the Great Creator
+1 -> Sol Ring
: Sol Ring 1/1; Sol Ring is creature
-2 -> Mind Stone | p0 exile: Mind Stone; Opt
: p0 exile Mind Stone to hand
# Kasmina, Enigma Sage
+2 -> Serra Angel
: p0 bottoms 1
-X X=3
: p0 gets Fractal 0/0 [green, blue]; Fractal counter +1/+1 3
-8 -> Naturalize; Naturalize; Sol Ring
: p0 library Naturalize to graveyard; p0 shuffles; Sol Ring dies
# Kasmina, Enigmatic Mentor
-2 -> Shock | p1 hand: Shock | p1 lands: 3 Mountain
: p0 gets Wizard 2/2 [blue]; p0 draws 1; p0 discards Shock
p1 cast Shock -> Runeclaw Bear
= p1 untapped 0
# Kaya the Inexorable
+1 -> Runeclaw Bear
: Runeclaw Bear counter ghostform 1; Runeclaw Bear others +1
cast Shock -> Runeclaw Bear
= p0 hand has Runeclaw Bear
= p0 count Spirit 1
-3 -> Sol Ring
: Sol Ring exiled
-7 | p0 graveyard: Isamaru, Hound of Konda; Shock
: p0 emblem
to p0 draw -> Isamaru, Hound of Konda
= p0 board has Isamaru, Hound of Konda
# Kaya, Bane of the Dead
-3 -> Slippery Bogle | p1 board: Slippery Bogle
: Slippery Bogle exiled
# Kaya, Geist Hunter
+1
: p0 creatures has deathtouch
-2 | p0 hand: Raise the Alarm
~
cast Raise the Alarm
= p0 count Soldier 4
-6
: p0 graveyard exiled; p1 graveyard exiled; p2 graveyard exiled; p0 gets 6 Spirit 1/1 [white, flying]
# Kaya, Ghost Assassin
0 -> Hill Giant; Hill Giant
: Hill Giant exiled; p0 life -2
to p0 main
= p1 board has Hill Giant
0 -> none
?
= p0 life 18
to p0 main
= Kaya, Ghost Assassin loyalty 5
-1
: p1 life -2; p2 life -2; p0 life +2
-2 -> 1:Cancel
: p1 discards Cancel; p2 discards Divination; p0 draws 1
# Kaya, Intangible Slayer
+2
: p1 life -3; p2 life -3; p0 life +3
0 -> 1:Air Elemental
: p0 draws 2; p1 bottoms 1
-3 -> Hill Giant
: Hill Giant exiled; p0 gets Hill Giant 1/1 [white, flying, Giant Spirit]
# Kaya, Orzhov Usurper
+1 -> Savannah Lions; Lightning Strike
: p0 graveyard Savannah Lions to exile; p0 graveyard Lightning Strike to exile; p0 life +2
+1 -> Lightning Strike
: p0 graveyard Lightning Strike to exile
-1 -> Sol Ring
: Sol Ring exiled
-5 -> p1 | p1 exile: Shock; Opt; Forest
: p1 life -3; p0 life +3
# Kaya, Spirits' Justice
+2 -> Serra Angel; Counterspell
: p0 mills 1; p1 graveyard Counterspell to exile
+1
: p0 gets Spirit 1/1 [white, black, flying]
-2 -> Memnite; Hill Giant; Craw Wurm
: Memnite exiled; Hill Giant exiled; Craw Wurm exiled
# Kaya, Spirits' Justice
start
loyalty +1
to p1 main
to p0 main
loyalty -2 -> Runeclaw Bear; Hill Giant; Craw Wurm; Spirit; Runeclaw Bear
= Runeclaw Bear 2/2
= Runeclaw Bear has flying
= no Hill Giant
to p1 upkeep
= Spirit 1/1
# Kiora, Behemoth Beckoner
-1 -> Runeclaw Bear | p0 board: Runeclaw Bear (tapped)
: Runeclaw Bear untapped
start | p0 hand: Serra Angel
cast Serra Angel
= p0 hand Serra Angel
# Kiora, Master of the Depths
+1 -> Runeclaw Bear; Forest | p0 board: Runeclaw Bear (tapped) | p0 lands: Forest (tapped); Island (tapped)
: Runeclaw Bear untapped; Forest untapped
-2 -> Serra Angel; Mountain
: p0 library Serra Angel to hand; p0 library Mountain to hand; p0 mills 2
-8 -> Hill Giant; Craw Wurm; Wind Drake; yes; yes; yes
: p0 emblem; p0 gets Octopus 8/8 [blue, damage 3]; p0 gets Octopus 8/8 [blue, damage 6]; p0 gets Octopus 8/8 [blue, damage 2]; Hill Giant dies; Craw Wurm dies; Wind Drake dies
# Kiora, the Crashing Wave
+1 -> Hill Giant
~
cast Shock -> Hill Giant
= Hill Giant damage 0
to p1 main
attack Hill Giant at p0
= p0 life 20
-1 | p0 hand: Forest; Swamp
: p0 draws 1
play Forest
play Swamp
-5
: p0 emblem
to p0 end
: p0 gets Kraken 9/9 [blue]
# Koth of the Hammer
+1 -> Mountain | p0 lands: Mountain (tapped); Forest
: Mountain untapped; Mountain 4/4; Mountain is creature, elemental, red
-2
: p0 mana RRRR
-5 | p0 lands: 2 Mountain
: p0 emblem; p0 lands others +1
activate Mountain #2 -> p1
= p1 life 19
# Koth of the Hammer
+2 -> Serra Angel | p0 board: Kasmina, Enigma Sage
: p0 bottoms 1
-X X=3 | p0 board: Kasmina, Enigma Sage
: p0 gets Fractal 0/0 [green, blue]; Fractal counter +1/+1 3
-8 -> Shock; Shock; p1 | p0 board: Kasmina, Enigma Sage | p0 library: Opt; Shock
: p0 library Shock to graveyard; p0 shuffles; p1 life -2
# Koth, Fire of Resistance
+2 -> Mountain
: p0 library Mountain to hand; p0 shuffles
-3 -> Craw Wurm
: Craw Wurm dies
-7 | p0 hand: Mountain
: p0 emblem
play Mountain -> p1
= p1 life 16
# Kytheon, Hero of Akros
start | p0 board: Runeclaw Bear; Memnite
attack Kytheon, Hero of Akros at p1; Runeclaw Bear at p1; Memnite at p1
= Gideon, Battle-Forged loyalty 3
# Gideon, Battle-Forged
+2 -> Hill Giant
~
to p1 main2
= Gideon, Battle-Forged loyalty 9
+1 -> Hill Giant | p1 board: Hill Giant (tapped)
: Hill Giant has indestructible; Hill Giant untapped
0
: Gideon, Battle-Forged 4/4; Gideon, Battle-Forged is creature, Human, Soldier; Gideon, Battle-Forged has indestructible
# Liliana Vess
+1 -> p1; 1:Cancel
: p1 discards Cancel
-2 -> Opt
: p0 shuffles
= p0 top Opt
-8
: p0 graveyard Savannah Lions to board; p1 graveyard Scathe Zombies to p0 board; p2 graveyard Goblin Piker to p0 board
# Liliana of the Dark Realms
+1 -> Swamp | p0 library: Opt; Swamp
: p0 library Swamp to hand; p0 shuffles
-3 -> Hill Giant; smaller
: Hill Giant dies
-3 -> Runeclaw Bear; bigger
: Runeclaw Bear +4/+4
-6 | p0 lands: 2 Swamp
: p0 emblem; p0 lands others +1
# Liliana of the Veil
+1 -> 0:Shock; 1:Cancel
: p0 discards Shock; p1 discards Cancel; p2 discards Divination
-2 -> p1; 1:Hill Giant
: Hill Giant dies
-6 -> p1; Hill Giant; Sol Ring; 1:Pile 1
: Hill Giant dies; Sol Ring dies
# Liliana, Death Mage
+1 -> Savannah Lions
: p0 graveyard Savannah Lions to hand
-3 -> Hill Giant
: Hill Giant dies; p1 life -2
-7 -> p1
: p1 life -2
# Liliana, Death Wielder
+2 -> Hill Giant
: Hill Giant counter -1/-1 1
-3 -> Hill Giant | p1 board: Wind Drake; Hill Giant (-1/-1 1)
: Hill Giant dies
-10
: p0 graveyard Savannah Lions to board
# Liliana, Death's Majesty
+1
: p0 gets Zombie 2/2 [black]; p0 mills 2
-3 -> Savannah Lions
: p0 graveyard Savannah Lions to board
= Savannah Lions is Zombie
= Savannah Lions is Black
= Savannah Lions is White
= Savannah Lions is Cat
-7 | p0 board: Scathe Zombies; Memnite
: Memnite dies; p1 creatures dies; p2 creatures dies
# Liliana, Dreadhorde General
+1
: p0 gets Zombie 2/2 [black]
-4
: all creatures dies; p0 draws 2
-9 -> 1:Sol Ring; 1:Hill Giant; 1:Island; 2:Ornithopter; 2:Craw Wurm; 2:Forest
: Wind Drake dies; p1 Plains dies; p1 Swamp dies; p1 Mountain dies; p1 Forest dies; p2 Plains dies; p2 Island dies; p2 Swamp dies; p2 Mountain dies
# Liliana, Heretical Healer
start
cast Shock -> Runeclaw Bear
= no Liliana, Heretical Healer
= Liliana, Defiant Necromancer loyalty 3
= p0 count Zombie 1
# Liliana, Defiant Necromancer
+2 -> 0:Shock; 1:Cancel
: p0 discards Shock; p1 discards Cancel; p2 discards Divination
-X X=1 -> Savannah Lions
: p0 graveyard Savannah Lions to board
-8
: p0 emblem
cast Shock -> Wind Drake
to p0 end
: p1 graveyard Wind Drake to p0 board
# Liliana, Untouched by Death
+1 | p0 library: Opt; Scathe Zombies; Shock
: p0 mills 3; p1 life -2; p2 life -2; p0 life +2
+1
: p0 mills 3
-2 -> Memnite | p0 board: Scathe Zombies; Memnite
: Memnite dies
-3 | p0 graveyard: Scathe Zombies; Savannah Lions
~
= p0 cant cast Savannah Lions
cast Scathe Zombies
= p0 board has Scathe Zombies
# Liliana, Waker of the Dead
+1 -> 0:Shock; 1:Cancel | p2 hand: none
: p0 discards Shock; p1 discards Cancel; p2 life -3
-3 -> Craw Wurm
: Craw Wurm 3/1
-7
: p0 emblem
to p0 combat -> Scathe Zombies
: p1 graveyard Scathe Zombies to p0 board
= Scathe Zombies has haste
# Liliana, the Last Hope
+1 -> Hill Giant
: Hill Giant 1/2
-2 -> Serra Angel
: p0 library Serra Angel to hand; p0 library Mind Stone to graveyard
-7 | p0 board: Scathe Zombies
: p0 emblem
to p0 end
: p0 gets 3 Zombie 2/2 [black]
# Liliana, the Necromancer
+1 -> p1
: p1 life -2
-1 -> Savannah Lions
: p0 graveyard Savannah Lions to hand
-7 -> Hill Giant; Craw Wurm; Hill Giant; Craw Wurm
: Hill Giant dies; Craw Wurm dies; p1 graveyard Hill Giant to p0 board; p2 graveyard Craw Wurm to p0 board
# Lolth, Spider Queen
0
: p0 draws 1; p0 life -1
cast Shock -> Runeclaw Bear
= Lolth, Spider Queen loyalty 11
-3
: p0 gets 2 Spider 2/1 [black, reach, menace]
-8
: p0 emblem
attack Runeclaw Bear at p1; Memnite at p1
= p1 life 12
# Lord Windgrace
+2 -> Shock
: p0 discards Shock; p0 draws 1
+2 -> Forest | p0 hand: Forest; Shock
: p0 discards Forest; p0 draws 2
-3 -> Forest; Mountain | p0 graveyard: Forest; Mountain; Shock
: p0 graveyard Forest to board; p0 graveyard Mountain to board
-11 -> Hill Giant; Wind Drake; Sol Ring; Craw Wurm; Ornithopter
: p1 creatures dies; Sol Ring dies; p2 creatures dies; p0 gets 6 Cat Warrior 2/2 [green, others 1]
# Lukka, Bound to Ruin
+1
: p0 mana RG
= p0 can cast Elvish Mystic
-1
: p0 gets Phyrexian Beast 3/3 [green, others 1]
-4 -> Hill Giant; Wind Drake
: Hill Giant damage 1; Wind Drake damage 1
# Lukka, Coppercoat Outcast
+1
: p0 exiles top 3
= p0 cant cast Mind Stone
cast Serra Angel
= p0 board has Serra Angel
-2 -> Runeclaw Bear | p0 library: Opt; Elvish Mystic; Hill Giant; Mountain
: Runeclaw Bear exiled; p0 library Hill Giant to board; p0 bottoms 2 any
-7
: p1 life -3; p2 life -3
# Mila, Crafty Companion
start | p0 board: Koth of the Hammer
to p1 main
attack Hill Giant at Koth of the Hammer; Wind Drake at Koth of the Hammer
= no Koth of the Hammer
start | p1 hand: Shock
p1 cast Shock -> Runeclaw Bear; 0:yes
= p0 hand has Serra Angel
# Lukka, Wayward Bonder
+1 -> yes; Shock
: p0 discards Shock; p0 draws 1
+1 -> yes; Elvish Mystic
: p0 discards Elvish Mystic; p0 draws 2
-2 -> Savannah Lions
: p0 graveyard Savannah Lions to board
= Savannah Lions has haste
to p0 main
= p0 exile Savannah Lions
-7
: p0 emblem
cast Elvish Mystic -> p1
= p1 life 19
# Minsc & Boo, Timeless Heroes (hand)
start
cast Minsc & Boo, Timeless Heroes -> yes
= Minsc & Boo, Timeless Heroes loyalty 3
= Boo 1/1
= Boo has haste
loyalty -2 -> Boo; p1
= p1 life 19
= p0 hand Shock; Elvish Mystic; Serra Angel
# Minsc & Boo, Timeless Heroes
+1 -> Colossal Dreadmaw | p0 board: Colossal Dreadmaw; Memnite
: Colossal Dreadmaw counter +1/+1 3
to p0 main -> yes
= p0 count Hamster 1
-2 -> Runeclaw Bear; p1
: Runeclaw Bear dies; p1 life -2
# Mordenkainen
+2 -> Shock
: p0 draws 2; p0 hand Shock to bottom
-2
: p0 gets Dog Illusion 4/4 [blue, others 1]
-10
?
= p0 hand size 27
= p0 library size 2
to p1 main
= p0 hand size 27
# Mu Yanling
+2 -> Runeclaw Bear
~
attack Runeclaw Bear at p1 / Hill Giant blocks Runeclaw Bear
= p1 life 18
-3
: p0 draws 2
-10
: p1 creatures tapped; p2 creatures tapped
to p0 main
= Hill Giant tapped
to p1 main
= Hill Giant untapped
# Mu Yanling, Celestial Wind
+1 -> Hill Giant
: Hill Giant -5/+0
-3 -> Hill Giant; Craw Wurm
: Hill Giant to hand; Craw Wurm to hand
-7 | p0 board: Ornithopter; Memnite
: Ornithopter +5/+5
# Mu Yanling, Sky Dancer
+2 -> Wind Drake
: Wind Drake -2/+0; Wind Drake lacks flying
-3
: p0 gets Elemental Bird 4/4 [blue, flying]
-8 | p0 lands: 2 Island
: p0 emblem; p0 lands others +1
activate Island #2
= p0 hand size 3
# Nahiri, Heir of the Ancients
+1 -> yes; Bonesplitter | p0 board: Bonesplitter
: p0 gets Kor Warrior 3/1 [white]
-2 -> Bonesplitter | p0 library: Opt; Bonesplitter; Serra Angel; Mountain; Shock; Mind Stone; Swamp
: p0 library Bonesplitter to hand; p0 bottoms 5 any
-3 -> Hill Giant | p0 board: Bonesplitter
: Hill Giant damage 2
# Nahiri, Storm of Stone
-X X=3 -> Hill Giant | p1 board: Hill Giant (tapped)
: Hill Giant dies
start | p0 board: Memnite; Bonesplitter; Greed | p0 lands: Forest
activate Bonesplitter -> Memnite
= Memnite 3/1
= Memnite has first strike
= p0 untapped 1
to p1 main
= Memnite lacks first strike
# Nahiri, the Harbinger
+2 -> yes; Shock
: p0 discards Shock; p0 draws 1
-2 -> Hill Giant | p1 board: Hill Giant (tapped); Wind Drake
: Hill Giant exiled
-8 -> Serra Angel
: p0 library Serra Angel to board; p0 shuffles
= Serra Angel has haste
to p0 end
: Serra Angel to hand
# Nahiri, the Lithomancer
+2 -> Bonesplitter | p0 board: Bonesplitter
: p0 gets Kor Soldier 3/1 [white]
-2 -> Bonesplitter
: p0 graveyard Bonesplitter to board
-10
: p0 gets Stoneforged Blade [artifact, Equipment, indestructible, others 3]
activate Stoneforged Blade -> Memnite
= Memnite 6/6
= Memnite has double strike
# Nahiri, the Unforgiving
+1 -> Hill Giant
~
to p1 main2
= Hill Giant tapped
= Wind Drake untapped
+1 #2 -> Shock
: p0 discards Shock; p0 draws 1
0 -> Savannah Lions
: p0 graveyard Savannah Lions to exile; p0 gets Savannah Lions 2/1 [white, Cat, haste]
to p0 end
: Savannah Lions gone
# Narset Transcendent
+1 -> yes | p0 library: Opt; Shock
: p0 library Opt to hand
+1
~ a creature
-2
~
cast Shock -> p1
= p0 exile Shock
to p0 main -> Shock; p1
= p1 life 16
-9 | p1 hand: Shock; Memnite
: p0 emblem
= p1 cant cast Shock
# Narset of the Ancient Way
+1 -> blue
: p0 life +2; p0 mana U
-2 -> yes; Shock; Hill Giant
: p0 draws 1; p0 discards Shock; Hill Giant damage 1
-6
: p0 emblem
cast Shock -> p1; p1
= p1 life 16
# Narset, Parter of Veils
-2 -> Opt
: p0 library Opt to hand; p0 bottoms 3 any
start | p1 hand: Divination
to p1 main
p1 cast Divination
= p1 hand Air Elemental
# Nicol Bolas, Dragon-God
+1 -> 1:Cancel; 2:Ornithopter
: p0 draws 1; p1 hand Cancel to exile; Ornithopter exiled
-3 -> Hill Giant
: Hill Giant dies
-8 | p1 board: Isamaru, Hound of Konda
?
= p1 board has Isamaru, Hound of Konda
= p1 life 20
= no Craw Wurm
start | p1 board: Koth of the Hammer
loyalty -2
= Nicol Bolas, Dragon-God loyalty 8
# Nicol Bolas, God-Pharaoh
+2 -> p1 | p1 library: Swamp; Lightning Bolt; Opt
: p1 exiles top 2
cast Lightning Bolt -> p2
= p0 untapped 20
= p2 life 17
+1
: p1 hand exiled; p2 hand exiled
-4 -> Craw Wurm
: Craw Wurm dies
-12
: Hill Giant exiled; Wind Drake exiled; Sol Ring exiled; Craw Wurm exiled; Ornithopter exiled
# Nicol Bolas, Planeswalker
+3 -> Sol Ring
: Sol Ring dies
-2 -> Hill Giant
: Hill Giant to p0
-9 -> p1; 1:Hill Giant; 1:Wind Drake; 1:Sol Ring; 1:Plains; 1:Island; 1:Swamp; 1:Mountain
: p1 life -7; p1 hand discarded; Hill Giant dies; Wind Drake dies; Sol Ring dies; p1 Plains dies; p1 Island dies; p1 Swamp dies; p1 Mountain dies
# Nicol Bolas, the Deceiver
+3 -> none; none
: p1 life -3; p2 life -3
+3 -> 1:Cancel; 2:Ornithopter
: p1 discards Cancel; Ornithopter dies
-3 -> Hill Giant
: Hill Giant dies; p0 draws 1
-11
: p1 life -7; p2 life -7; p0 draws 7
# Nicol Bolas, the Ravager
start
activate Nicol Bolas, the Ravager
= Nicol Bolas, the Arisen loyalty 7
= p0 untapped 13
# Nicol Bolas, the Arisen
+2
: p0 draws 2
-3 -> Craw Wurm
: Craw Wurm dies
-4 -> Scathe Zombies
: p1 graveyard Scathe Zombies to p0 board
-12 -> p1
: p1 exiles top 22
# Niko Aris (hand)
start
cast Niko Aris -> 3
= p0 count Shard 3
= p0 untapped 14
# Niko Aris
+1 -> Runeclaw Bear
~
attack Runeclaw Bear at p1 / Hill Giant blocks Runeclaw Bear
= p1 life 18
= p0 hand has Runeclaw Bear
-1
: p0 gets Shard [enchantment, others 1]
start | p1 board: Hill Giant (tapped); Wind Drake
activate Greed
loyalty -1 -> Hill Giant
= Hill Giant damage 2
# Nissa Revane
+1 -> Nissa's Chosen | p0 library: Opt; Nissa's Chosen
: p0 library Nissa's Chosen to board; p0 shuffles
+1 #2 | p0 board: Elvish Mystic; Memnite
: p0 life +2
-7 -> Elvish Mystic; Llanowar Elves | p0 library: Opt; Elvish Mystic; Llanowar Elves; Serra Angel
: p0 library Elvish Mystic to board; p0 library Llanowar Elves to board; p0 shuffles
# Nissa of Shadowed Boughs
+1 -> Forest; yes | p0 lands: Forest (tapped); Island
: Forest untapped; Forest 3/3; Forest is creature, Elemental; Forest has haste, menace
-5 -> Elvish Mystic
: p0 hand Elvish Mystic to board; Elvish Mystic counter +1/+1 2
start | p0 hand: Forest
play Forest
= Nissa of Shadowed Boughs loyalty 11
# Nissa, Ascended Animist
+1
: p0 gets Phyrexian Horror 11/11 [green]
-1 -> Sol Ring
: Sol Ring dies
-7
: p0 creatures +4/+4; p0 creatures has trample
# Nissa, Genesis Mage
+2 -> Runeclaw Bear; Forest | p0 board: Runeclaw Bear (tapped) | p0 lands: Forest (tapped); Island (tapped)
: Runeclaw Bear untapped; Forest untapped
-3 -> Runeclaw Bear
: Runeclaw Bear +5/+5
-10 -> Serra Angel; Mountain; Centaur Courser
: p0 library Serra Angel to board; p0 library Mountain to board; p0 library Centaur Courser to board; p0 bottoms 7 any
# Nissa, Nature's Artisan
+3
: p0 life +3
-4 | p0 library: Mountain; Opt; Shock
: p0 library Mountain to board; p0 library Opt to hand
-12
: p0 creatures +5/+5; p0 creatures has trample
# Nissa, Steward of Elements
+2 -> Serra Angel; Mind Stone
: p0 bottoms 2 any
0 -> yes
: p0 library Serra Angel to board
0 | p0 library: Opt
~ no such card
-6 -> Island; Forest | p0 lands: Island (tapped); Forest
: p0 lands untapped; p0 lands is creature, Elemental; p0 lands 5/5; p0 lands has flying, haste
# Nissa, Steward of Elements (loyalty 2)
0
~ its mana value is 5
# Nissa, Steward of Elements (hand)
start
cast Nissa, Steward of Elements -> 3
= Nissa, Steward of Elements loyalty 3
# Nissa, Vastwood Seer
start | p0 hand: Forest
play Forest
= Nissa, Sage Animist loyalty 3
# Nissa, Sage Animist
+1 | p0 library: Mountain; Opt
: p0 library Mountain to board
+1
: p0 library Serra Angel to hand
-2
: p0 gets Ashaya, the Awoken World 4/4 [legendary, green, Elemental]
-7 -> Forest; Forest | p0 lands: 2 Forest (tapped); Island
: each Forest untapped; each Forest is creature, Elemental; each Forest 6/6; p1 Forest again; p2 Forest again
# Nissa, Vital Force
+1 -> Forest | p0 lands: Forest (tapped); Island
: Forest untapped; Forest is creature, Elemental; Forest 5/5; Forest has haste
-3 -> Bonesplitter
: p0 graveyard Bonesplitter to hand
-6 | p0 hand: Forest
: p0 emblem
play Forest -> yes
= p0 hand Serra Angel
# Nissa, Voice of Zendikar
+1
: p0 gets Plant 0/1 [green]
-2
: p0 creatures counter +1/+1 1
-7 | p0 lands: 3 Forest
: p0 life +3; p0 draws 3
# Nissa, Who Shakes the World
+1 -> Forest | p0 lands: Forest (tapped); Island
: Forest untapped; Forest is creature, Elemental; Forest 0/0; Forest counter +1/+1 3; Forest has vigilance, haste
-8 -> Forest; Forest | p0 library: Forest; Opt; Forest; Shock | p0 lands: Island
?
= p0 count Forest 2
= p0 untapped 1
= Forest tapped
= Forest has indestructible
= Island has indestructible
# Nissa, Worldwaker
+1 -> Forest | p0 lands: Forest; Island
: Forest is creature, Elemental; Forest 4/4; Forest has trample
+1 #2 -> Forest; Forest | p0 lands: 2 Forest (tapped); Island (tapped)
: p0 lands untapped; Island tapped
-7 -> Mountain; Plains | p0 library: Mountain; Opt; Plains; Shock
: p0 library Mountain to board; p0 library Plains to board; p0 shuffles
= p0 count Elemental 2
# Ob Nixilis Reignited
+1
: p0 draws 1; p0 life -1
-3 -> Hill Giant
: Hill Giant dies
-8 -> p1
: p1 emblem
activate Greed
= p1 life 18
# Ob Nixilis of the Black Oath
+2
: p1 life -1; p2 life -1; p0 life +2
-2
: p0 gets Demon 5/5 [black, flying]; p0 life -2
# Ob Nixilis of the Black Oath
-8
: p0 emblem
emblem -> Runeclaw Bear
= no Runeclaw Bear
= p0 life 22
= p0 hand size 4
= p0 untapped 18
# Ob Nixilis, the Adversary
+1 -> 1:no; 2:yes
: p1 life -2; p2 discards Divination
+1 -> 1:no; 2:no | p0 board: Lord of the Pit
: p1 life -2; p2 life -2; p0 life +2
-2
: p0 gets Devil 1/1 [red, others 1]
cast Shock -> Devil; p1
= p1 life 19
-7 -> p1
: p1 draws 7; p1 life -7
# Ob Nixilis, the Adversary (hand)
start
cast Ob Nixilis, the Adversary -> Optional cost 1; Runeclaw Bear
= p0 count Nixilis 2
= p0 board Greed; Memnite; Ob Nixilis, the Adversary; Ob Nixilis, the Adversary
= p0 graveyard has Runeclaw Bear
# Ob Nixilis, the Hate-Twisted
-2 -> Hill Giant
: Hill Giant dies; p1 draws 2; p1 life -2
# Oko, Lorwyn Liege
start
resolve -> no
loyalty +2 -> Hill Giant
= Hill Giant is Goblin
= Hill Giant is Elk
= Hill Giant 3/3
= Hill Giant isnt Equipment
= Oko, Lorwyn Liege loyalty 12
to p2 main
= Hill Giant is Goblin
start
resolve -> no
loyalty +1 -> Hill Giant
: Hill Giant -2/+0; Oko, Lorwyn Liege counter loyalty 1
to p2 main
= Hill Giant 1/3
to p0 upkeep
= Hill Giant 3/3
start
resolve -> yes
= Oko, Shadowmoor Scion loyalty 10
# Oko, Shadowmoor Scion
start
resolve -> no
loyalty -1 -> Mind Stone
: Oko, Shadowmoor Scion counter loyalty -1; p0 mills 3; p0 graveyard Mind Stone to hand
start
resolve -> no
loyalty -3
: Oko, Shadowmoor Scion counter loyalty -3; p0 gets 2 Elk 3/3 [green]
start
resolve -> no
loyalty -6 -> Bear
: Oko, Shadowmoor Scion counter loyalty -6; p0 emblem; Runeclaw Bear +3/+3; Runeclaw Bear has vigilance, hexproof
start
resolve -> yes
= Oko, Lorwyn Liege loyalty 10
# Oko, Thief of Crowns
+2
: p0 gets Food [artifact, others 1]
+1 -> Wind Drake
: Wind Drake 3/3; Wind Drake lacks flying; Wind Drake is Elk, green; Wind Drake isnt Drake, blue
+1 -> Sol Ring
: Sol Ring 3/3; Sol Ring is Elk, green, creature; Sol Ring isnt artifact; Sol Ring others -1
-5 -> Memnite; Hill Giant
: Memnite to p1; Hill Giant to p0
# Oko, the Ringleader
+1 -> Shock; Elvish Mystic
: p0 hand discarded; p0 draws 2
-1
: p0 gets Elk 3/3 [green]
-5
: p0 gets Runeclaw Bear 2/2 [green, Bear]; p0 gets Memnite 1/1 [artifact, Construct]; p0 gets Greed [black, enchantment, Enchantment, others 1]
start
to p0 combat -> Runeclaw Bear
= p0 count Bear 2
to p1 main
= Oko, the Ringleader is Planeswalker
# Oko, the Trickster
+1 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 2
0 -> Runeclaw Bear
: Oko, the Trickster turns into Runeclaw Bear
to p1 main
= Oko, the Trickster loyalty 10
-7
: p0 creatures 10/10; p0 creatures has trample
# Professor Dellian Fel
+2
: p0 life +3
0
: p0 draws 1; p0 life -1
-3 -> Hill Giant
: Hill Giant dies
-6
: p0 emblem
to p0 main
loyalty +2 -> p1
= p1 life 17
# Professor Onyx
+1 -> Serra Angel
: p0 life -1; p0 library Serra Angel to hand; p0 mills 2
-3
: Hill Giant dies; Craw Wurm dies
-8 -> 1:Cancel; 2:Divination; 1:Grizzly Bears | p1 life: 40 | p2 life: 40
: p1 discards Cancel; p1 discards Grizzly Bears; p1 life -15; p2 discards Divination; p2 life -18
start
cast Shock -> p1
= p1 life 16
= p2 life 18
= p0 life 22
# Quintorius Kand
+1
: p0 gets Spirit 3/2 [red, white]
-3 -> Mind Stone
: p0 library Serra Angel to bottom; p0 library Mind Stone to board; p1 life -2; p2 life -2; p0 life +2
-6 -> Lightning Strike; Bonesplitter
: p0 graveyard Lightning Strike to exile; p0 graveyard Bonesplitter to exile; p0 mana RR
cast Lightning Strike -> p1
= p1 life 15
# Quintorius, History Chaser
+1 -> yes; Shock
: p0 discards Shock; p0 draws 2; p0 mills 1
-4
~
start | p0 hand: Reanimate
cast Reanimate -> Savannah Lions
= p0 count Spirit 1
= Spirit 3/2
loyalty -4
= Spirit has double strike
= Spirit has vigilance
# Ral Zarek
+1 -> Hill Giant; Memnite | p0 board: Memnite (tapped)
: Hill Giant tapped; Memnite untapped
-2 -> p1
: p1 life -3
# Ral Zarek (seed 1)
-7
~ four heads
to p1 upkeep
= turn 12
# Ral Zarek (seed 3)
-7
~ one
to p1 upkeep
= turn 9
# Ral Zarek, Guest Lecturer
+1 -> Serra Angel; Mind Stone
: p0 mills 2
-1 -> p1; p2; 1:Cancel
: p1 discards Cancel; p2 discards Divination
-2 -> Savannah Lions
: p0 graveyard Savannah Lions to board
# Ral Zarek, Guest Lecturer (seed 3)
-7 -> p1
~ one
to p2 upkeep
= turn 8
to p1 upkeep
= turn 10
# Ral, Caller of Storms
+1
: p0 draws 1
-2 -> p1; Hill Giant; p1
: p1 life -1; Hill Giant damage 2
-7
: p0 draws 7; p1 creatures dies; p2 creatures dies
# Ral, Crackling Wit
+1
: p0 gets Otter 1/1 [blue, red, prowess, others 1]
cast Shock -> p1
= Ral, Crackling Wit loyalty 12
-3 -> Shock; Elvish Mystic
: p0 hand discarded; p0 draws 3
-10
: p0 draws 3; p0 emblem
cast Shock -> p1
cast Opt
= p1 life 18
# Ral, Izzet Viceroy
+1 -> Serra Angel
: p0 library Serra Angel to hand; p0 mills 1
-3 -> Hill Giant | p0 exile: Opt
: Hill Giant damage 2
-8
: p0 emblem
cast Shock -> p1; p1
= p1 life 14
= p0 hand size 3
# Ral, Monsoon Mage (seed 1)
start | p0 hand: 6 Shock
cast Shock -> p1
~
# Ral, Monsoon Mage (seed 2)
start | p0 hand: 6 Shock
cast Shock -> p1; yes
= Ral, Leyline Prodigy loyalty 3
# Ral, Leyline Prodigy
+1 | p0 hand: Divination
~
cast Divination
= p0 untapped 18
-2 -> p1; Hill Giant
: p1 life -1; Hill Giant damage 1
-2 -> p1 | p0 board: Wind Drake
: p1 life -2; p0 draws 1
-8 | p0 library: Lightning Bolt; Serra Angel; Opt; Mountain
: p0 exiles top 8
= p0 cant cast Serra Angel
cast Lightning Bolt -> p1
= p0 untapped 20
= p1 life 17
# Ral, Storm Conduit
+2 -> Serra Angel
: p0 bottoms 1
-2
~
cast Shock -> p1; p1; p1; p1
= p1 life 14
# Rowan Kenrith
+2 -> p1
~
to p1 main2
= Hill Giant tapped
= Wind Drake tapped
-2 -> p1 | p1 board: Hill Giant (tapped); Wind Drake
: Hill Giant dies
-8 -> p0 | p0 board: Prodigal Sorcerer
: p0 emblem
activate Prodigal Sorcerer -> p1; p2
= p1 life 19
= p2 life 19
# Rowan, Fearless Sparkmage
+1 -> Runeclaw Bear
: Runeclaw Bear +3/+0; Runeclaw Bear has first strike
-2 -> Hill Giant; Wind Drake
: Hill Giant damage 1; Wind Drake damage 1
attack Runeclaw Bear at p1 / Hill Giant blocks Runeclaw Bear
= p1 life 18
-9 | p1 board: Hill Giant (tapped)
: Hill Giant to p0; Hill Giant untapped; p2 creatures to p0; p0 creatures has haste
# Rowan, Scholar of Sparks
+1
: p1 life -1; p2 life -1
-4
: p0 emblem
cast Shock -> p1; yes; p2
= p1 life 18
= p2 life 18
start
activate Greed
activate Greed
activate Greed
loyalty +1
= p1 life 17
= p2 life 17
# Will, Scholar of Frost
+1 -> Hill Giant
: Hill Giant 0/2
-3
: p0 draws 2
-7 -> Hill Giant; Sol Ring; Craw Wurm
: Hill Giant exiled; Sol Ring exiled; Craw Wurm exiled; p1 gets 2 Elemental 4/4 [blue, red]; p2 gets Elemental 4/4 [blue, red]
# Saheeli Rai
+1 -> Serra Angel
: p0 bottoms 1; p1 life -1; p2 life -1
-2 -> Runeclaw Bear
: p0 gets Runeclaw Bear 2/2 [green, artifact, haste, Bear]
to p0 end
: token Runeclaw Bear gone
-7 -> Mind Stone; Sol Ring; Bonesplitter | p0 library: Mind Stone; Sol Ring; Opt; Bonesplitter
: p0 library Mind Stone to board; p0 library Sol Ring to board; p0 library Bonesplitter to board; p0 shuffles
# Saheeli, Filigree Master
+1 -> Serra Angel; yes
: p0 bottoms 1; Memnite tapped; p0 draws 1
-2
: p0 gets 2 Thopter 1/1 [artifact, flying, haste]
to p1 main
= Thopter lacks haste
-4 | p0 hand: Mind Stone
: p0 emblem; Memnite +1/+1
cast Mind Stone
= p0 untapped 19
# Saheeli, Sublime Artificer
-2 -> Mind Stone; Runeclaw Bear | p0 board: Mind Stone; Runeclaw Bear
: Mind Stone turns into Runeclaw Bear
to p1 main
= p0 board has Mind Stone
start
cast Shock -> p1
= p0 count Servo 1
# Saheeli, the Gifted
+1
: p0 gets Servo 1/1 [artifact]
+1 #2 | p0 board: Memnite; Sol Ring; Mind Stone | p0 hand: Serra Angel
~
cast Serra Angel
= p0 untapped 18
-7
: p0 gets Memnite 1/1 [artifact, Construct, haste]
to p0 end
: token Memnite gone
# Samut, Tyrant Smasher
-1 -> Hill Giant; Serra Angel
: Hill Giant +2/+1; Hill Giant has haste; p0 bottoms 1
= Runeclaw Bear has haste
# Samut, the Tested
+1 -> Runeclaw Bear
: Runeclaw Bear has double strike
-2 -> p1; Hill Giant
: p1 life -1; Hill Giant damage 1
-7 -> Serra Angel; Centaur Courser
: p0 library Serra Angel to board; p0 library Centaur Courser to board; p0 shuffles
# Sarkhan Unbroken
+1 -> green
: p0 draws 1; p0 mana G
-2
: p0 gets Dragon 4/4 [red, flying]
-8 -> Shivan Dragon | p0 library: Opt; Shivan Dragon; Serra Angel
: p0 library Shivan Dragon to board; p0 shuffles
# Sarkhan Vol
+1
: p0 creatures +1/+1; p0 creatures has haste
-2 -> Hill Giant | p1 board: Hill Giant (tapped)
: Hill Giant to p0; Hill Giant untapped; Hill Giant has haste
-6
: p0 gets 5 Dragon 4/4 [red, flying]
# Sarkhan the Mad
0
: p0 draws 1; Sarkhan the Mad counter loyalty -5
-2 -> Hill Giant
: Hill Giant dies; p1 gets Dragon 5/5 [red, flying]
-4 -> p1 | p0 board: Shivan Dragon; Memnite
: p1 life -5
# Sarkhan the Masterless
+1 | p0 board: Koth of the Hammer
: Koth of the Hammer 4/4; Koth of the Hammer is creature, Dragon, red; Koth of the Hammer isnt planeswalker, Koth; Koth of the Hammer has flying; Sarkhan the Masterless 4/4; Sarkhan the Masterless is creature, Dragon, red; Sarkhan the Masterless isnt planeswalker, Sarkhan; Sarkhan the Masterless has flying
-3
: p0 gets Dragon 4/4 [red, flying]
start | p0 board: Shivan Dragon
to p1 main
attack Hill Giant at p0
= Hill Giant damage 1
# Sarkhan, Dragonsoul
+2
: p1 life -1; p2 life -1; Hill Giant damage 1; Wind Drake damage 1; Craw Wurm damage 1; Ornithopter damage 1
-3 -> p1
: p1 life -4
-9 -> Shivan Dragon | p0 library: Opt; Shivan Dragon; Serra Angel
: p0 library Shivan Dragon to board; p0 shuffles
# Sarkhan, Fireblood
+1 -> yes; Shock
: p0 discards Shock; p0 draws 1
+1 #2 -> red; green
: p0 mana RG
-7
: p0 gets 4 Dragon 5/5 [red, flying]
# Sarkhan, the Dragonspeaker
+1
: Sarkhan, the Dragonspeaker 4/4; Sarkhan, the Dragonspeaker is creature, Dragon; Sarkhan, the Dragonspeaker isnt planeswalker, Sarkhan; Sarkhan, the Dragonspeaker has flying, indestructible, haste
-3 -> Craw Wurm
: Craw Wurm dies
-6
: p0 emblem
to p0 end
: p0 hand discarded
to p0 main
= p0 hand size 3
# Serra the Benevolent
+2 | p0 board: Ornithopter; Memnite
: Ornithopter +1/+1
-3
: p0 gets Angel 4/4 [white, flying, vigilance]
-6 | p0 life: 1 | p1 hand: Shock
: p0 emblem
p1 cast Shock -> p0
= p0 life 1
# Sivitri, Dragon Master
+1
~
to p1 main
attack Hill Giant at p0
= p1 life 18
= p0 life 17
-3 -> Shivan Dragon | p0 library: Opt; Shivan Dragon; Serra Angel
: p0 library Shivan Dragon to hand; p0 shuffles
-7 | p0 board: Shivan Dragon; Memnite
: Memnite dies; p1 creatures dies; p2 creatures dies
# Sorin Markov
+2 -> p1
: p1 life -2; p0 life +2
-3 -> p1
: p1 life -10
# Sorin Markov
-7 -> p1
~
to p1 main
= p0 decides for p1
cast Grizzly Bears
= p1 count Grizzly Bears 1
to p2 main
= p2 decides for p2
# Sorin of House Markov
start | p0 hand: Radiant Fountain; Ancestral Tribute
cast Ancestral Tribute
to p0 main2
= Sorin, Ravenous Neonate loyalty 3
# Sorin, Ravenous Neonate
+2
: p0 gets Food [artifact, others 1]
-1 -> p1
~
-6 -> Hill Giant
: Hill Giant to p0; Hill Giant is Vampire
# Sorin, Ravenous Neonate
start | p0 hand: Angel's Mercy; Shock
cast Angel's Mercy -> no
= p0 life 27
loyalty -1 -> p1
= p1 life 13
start | p0 hand: Angel's Mercy; Shock
cast Angel's Mercy -> yes
= p1 life 19
= p0 life 29
loyalty -1 -> Hill Giant
= no Hill Giant
# Sorin the Mirthless
+1 -> yes
: p0 library Serra Angel to hand; p0 life -5
+1 -> no
~ may
-2
: p0 gets Vampire 2/3 [black, flying, lifelink]
-7 -> p1
: p1 life -13; p0 life +13
# Sorin, Grim Nemesis
+1
: p0 library Serra Angel to hand; p1 life -5; p2 life -5
-X X=3 -> Hill Giant
: Hill Giant dies; p0 life +3
-9 | p0 life: 3 | p1 life: 4 | p2 life: 2
: p0 gets 4 Vampire Knight 1/1 [black, lifelink]
# Sorin, Imperious Bloodlord
+1 -> Runeclaw Bear
: Runeclaw Bear has deathtouch, lifelink
+1 -> Vampire Interloper | p0 board: Vampire Interloper
: Vampire Interloper has deathtouch, lifelink; Vampire Interloper counter +1/+1 1
+1 #2 -> yes; p1 | p0 board: Vampire Interloper; Memnite
: Vampire Interloper dies; p1 life -3; p0 life +3
-3 -> Vampire Interloper | p0 hand: Vampire Interloper; Hill Giant
: p0 hand Vampire Interloper to board
# Sorin, Lord of Innistrad
+1
: p0 gets Vampire 1/1 [black, lifelink]
-2
: p0 emblem; p0 creatures +1/+0
-6 -> Hill Giant; Wind Drake; Koth of the Hammer | p1 board: Hill Giant; Wind Drake; Koth of the Hammer
?
= p0 board has Hill Giant; Wind Drake; Koth of the Hammer
= p1 graveyard size 2
= Koth of the Hammer loyalty 3
# Sorin, Solemn Visitor
+1
: p0 creatures +1/+0; p0 creatures has lifelink
-2
: p0 gets Vampire 2/2 [black, flying]
-6
: p0 emblem
to p1 upkeep -> 1:Wind Drake
= p1 graveyard has Wind Drake
= p1 board has Hill Giant
# Sorin, Vampire Lord
+1 -> Runeclaw Bear
: Runeclaw Bear +2/+0
-2 -> p1
: p1 life -4; p0 life +4
-8 | p0 board: Vampire Interloper; Memnite
: Vampire Interloper others +1
activate Vampire Interloper -> Hill Giant
: Vampire Interloper tapped; Hill Giant to p0
# Sorin, Vengeful Bloodlord
+2 -> p1
: p1 life -1; p0 life +1
= Runeclaw Bear has lifelink
to p1 main
= Runeclaw Bear lacks lifelink
-X X=1 -> Savannah Lions
: p0 graveyard Savannah Lions to board
= Savannah Lions is Vampire
= Savannah Lions is Cat
# Space Beleren
start
resolve -> Alpha; Beta; Alpha; Beta; Alpha; Beta
loyalty -1 -> Alpha
: Space Beleren counter loyalty -1; Runeclaw Bear counter +1/+1 1; Hill Giant counter +1/+1 1; Craw Wurm counter +1/+1 1
start
resolve -> Alpha; Beta; Alpha; Beta; Alpha; Beta
loyalty -5 -> Beta
: Space Beleren counter loyalty -5; Memnite dies; Wind Drake dies; Ornithopter dies
start
resolve -> Alpha; Beta; Alpha; Beta; Alpha; Beta
loyalty +1
attack Runeclaw Bear at p1 / Wind Drake blocks Runeclaw Bear
= p1 life 18
start
resolve -> Alpha; Beta; Alpha; Beta; Alpha; Beta
loyalty +1
attack Runeclaw Bear at p1 / Hill Giant blocks Runeclaw Bear
= p1 life 20
# Tamiyo, Collector of Tales
+1 -> Opt | p0 library: Opt; Shock; Opt; Mountain; Opt
: p0 library Opt to hand; p0 library Opt to hand; p0 mills 2
-3 -> Bonesplitter
: p0 graveyard Bonesplitter to hand
start | p1 hand: Raven's Crime
to p1 main
p1 cast Raven's Crime -> p0
= p0 hand size 2
# Tamiyo, Compleated Sage
+1 -> Hill Giant
: Hill Giant tapped
to p1 main
= Hill Giant tapped
to p0 main
to p1 main
= Hill Giant untapped
-X X=1 -> Savannah Lions
: p0 graveyard Savannah Lions to exile; p0 gets Savannah Lions 2/1 [white, Cat]
-7
: p0 gets Tamiyo's Notebook [legendary, artifact, Book, others 2]
# Tamiyo, Field Researcher
+1 -> Runeclaw Bear; Hill Giant
~
attack Runeclaw Bear at p1; Memnite at p1
= p0 hand size 3
to p1 main
attack Hill Giant at p2
= p0 hand size 4
-2 -> Hill Giant; Sol Ring
: Hill Giant tapped; Sol Ring tapped
to p1 main
= Hill Giant tapped
= Sol Ring tapped
-7
: p0 draws 3; p0 emblem
cast Serra Angel -> Alternative cost 3
= p0 untapped 20
# Tamiyo, Inquisitive Student
start | p0 board: Greed; Runeclaw Bear
activate Greed
activate Greed
= Tamiyo, Inquisitive Student 0/3
activate Greed
= Tamiyo, Seasoned Scholar loyalty 2
# Tamiyo, Seasoned Scholar
+2
~
to p1 main
attack Hill Giant at p0; Wind Drake at Tamiyo, Seasoned Scholar
= p0 life 18
= Tamiyo, Seasoned Scholar loyalty 11
-3 -> Lightning Strike
: p0 graveyard Lightning Strike to hand
-3 -> Giant Growth; blue | p0 graveyard: Giant Growth
: p0 graveyard Giant Growth to hand; p0 mana U
-7
: p0 draws 14; p0 emblem
to p1 main
= p0 hand size 16
# Tamiyo, the Moon Sage
+1 -> Hill Giant
: Hill Giant tapped
to p1 main
= Hill Giant tapped
-2 -> p1 | p1 board: Hill Giant (tapped); Wind Drake (tapped); Ornithopter
: p0 draws 2
-8
: p0 emblem
cast Shock -> p1; yes
= p0 hand Shock; Elvish Mystic
# Tasha, the Witch Queen
+1 -> Lightning Bolt | p1 graveyard: Lightning Bolt; Scathe Zombies
: p0 draws 1; p1 graveyard Lightning Bolt to exile
to p0 main
loyalty -3 -> Lightning Bolt; p1
= p1 life 17
= p0 count Demon 1
= Demon 3/3
# Teferi, Hero of Dominaria
+1 | p0 lands: 3 Island (tapped)
: p0 draws 1
to p0 end -> Island; Island
= p0 untapped 2
-3 -> Hill Giant
: Hill Giant to third
-8
: p0 emblem
activate Greed -> Hill Giant
= p1 exile Hill Giant
# Teferi, Master of Time
+1 -> Shock
: p0 draws 1; p0 discards Shock
start
to p1 main
loyalty +1 -> Shock
: p0 draws 1; p0 discards Shock; Teferi, Master of Time counter loyalty 1
-3 -> Wind Drake
: Wind Drake gone
to p1 main
= p1 board has Wind Drake
-10 | p1 board: Hill Giant (tapped)
~
to p0 main
to p0 main
= Hill Giant tapped
to p1 main
= Hill Giant untapped
# Teferi, Temporal Archmage
+1 -> Serra Angel
: p0 library Serra Angel to hand; p0 bottoms 1
-1 -> Runeclaw Bear; Memnite; Forest; Greed | p0 board: Runeclaw Bear (tapped); Memnite (tapped); Greed (tapped) | p0 lands: Forest (tapped); Island (tapped)
: Runeclaw Bear untapped; Memnite untapped; Greed untapped; Forest untapped
-10
: p0 emblem
to p1 main
loyalty +1 -> Serra Angel
= Teferi, Temporal Archmage loyalty 11
# Teferi, Temporal Pilgrim
0
: p0 draws 1; Teferi, Temporal Pilgrim counter loyalty 1
-2
: p0 gets Spirit 2/2 [blue, vigilance, others 1]
activate Greed
= Spirit 3/3
-12 -> p1; 1:Island
?
= p1 board none
= p1 hand size 3
= p1 hand has Island
= p1 library size 26
# Teferi, Time Raveler
+1 | p0 hand: Divination | p1 hand: Shock
~
= p1 cant cast Shock
to p1 upkeep
cast Divination
= p0 hand size 2
-3 -> Hill Giant
: Hill Giant to hand; p0 draws 1
# Teferi, Timebender
+2 -> Memnite | p0 board: Memnite (tapped)
: Memnite untapped
-3
: p0 life +2; p0 draws 2
-9 | p1 board: Hill Giant (tapped)
~
to p0 main
= Hill Giant tapped
to p1 main
= Hill Giant untapped
# Teferi, Timeless Voyager
+1
: p0 draws 1
-3 -> Hill Giant
: Hill Giant to top
-8 -> p1
: p1 creatures gone
to p1 main
= p1 board Sol Ring
to p0 main
to p1 main
= p1 board Hill Giant; Wind Drake; Sol Ring
# Teferi, Who Slows the Sunset
+1 -> Sol Ring; Memnite; Forest | p0 board: Memnite (tapped) | p0 lands: Forest (tapped); Island (tapped)
: Sol Ring tapped; Memnite untapped; Forest untapped; p0 life +2
-2 -> Opt
: p0 library Opt to hand; p0 bottoms 2 any
-7 | p0 board: Memnite (tapped)
: p0 emblem
to p1 main
= Memnite untapped
= p0 hand size 3
to p2 main
= p0 hand size 4
# Tevesh Szat, Doom of Fools
+2
: p0 gets 2 Thrull 0/1 [black]
+1 -> Memnite
: Memnite dies; p0 draws 2
+1 -> Memnite | p0 board: Memnite (commander)
?
= p0 hand size 5
-10 | p1 board: Hill Giant (commander); Wind Drake
: Hill Giant to p0
# Teyo, Geometric Tactician (hand)
start
cast Teyo, Geometric Tactician
= Wall 0/4
= Wall has defender
= Wall has flying
# Teyo, Geometric Tactician
+1 -> p1
: p0 draws 1; p1 draws 1
-2 -> left
~
to p1 main
= p1 cant attack Hill Giant at Teyo, Geometric Tactician
to p2 main
= p2 can attack Craw Wurm at Teyo, Geometric Tactician
-2 -> right
~
to p1 main
= p1 can attack Hill Giant at Teyo, Geometric Tactician
to p2 main
= p2 cant attack Craw Wurm at Teyo, Geometric Tactician
# Teyo, the Shieldmage
-2 | p1 hand: Shock
: p0 gets Wall 0/3 [white, defender]
= p1 cant aim Shock at p0
# Tezzeret the Schemer
+1
: p0 gets Etherium Cell [Artifact, others 1]
-2 -> Hill Giant | p0 board: Memnite; Sol Ring
: Hill Giant +2/-2
-7 | p0 board: Sol Ring; Runeclaw Bear
: p0 emblem
to p0 combat -> Sol Ring
: Sol Ring is creature; Sol Ring 5/5
to p1 main
= Sol Ring is Creature
# Tezzeret the Seeker
+1 -> Memnite; Sol Ring | p0 board: Memnite (tapped); Sol Ring (tapped)
: Memnite untapped; Sol Ring untapped
-X X=1 -> Bonesplitter | p0 library: Mind Stone; Bonesplitter
: p0 library Bonesplitter to board; p0 shuffles
-5 | p0 board: Memnite; Sol Ring; Runeclaw Bear
: Memnite 5/5; Sol Ring 5/5; Sol Ring is creature
# Tezzeret, Agent of Bolas
+1 -> Mind Stone
: p0 library Mind Stone to hand; p0 bottoms 4 any
-1 -> Sol Ring
: Sol Ring is creature; Sol Ring 5/5
-4 -> p1 | p0 board: Memnite; Sol Ring; Greed
: p1 life -4; p0 life +4
# Tezzeret, Artifice Master
+1
: p0 gets Thopter 1/1 [artifact, flying]
0
: p0 draws 1
0 | p0 board: Memnite; Sol Ring; Mind Stone
: p0 draws 2
-9
: p0 emblem
to p0 end -> Serra Angel
: p0 library Serra Angel to board; p0 shuffles
# Tezzeret, Betrayer of Flesh
+1 -> yes; Memnite | p0 hand: Memnite; Shock
: p0 draws 2; p0 discards Memnite
+1 -> no; Shock; Elvish Mystic
: p0 draws 2; p0 discards Shock; p0 discards Elvish Mystic
-2 -> Sol Ring
: Sol Ring is creature; Sol Ring 4/4
-6 | p0 board: Sol Ring; Contagion Clasp
: p0 emblem
activate Contagion Clasp
= p0 hand size 3
= p0 untapped 18
# Tezzeret, Cruel Captain
0 -> Memnite | p0 board: Memnite (tapped)
: Memnite untapped; Memnite counter +1/+1 1
0 -> Runeclaw Bear | p0 board: Runeclaw Bear (tapped)
: Runeclaw Bear untapped
-3 -> Bonesplitter | p0 library: Opt; Bonesplitter
: p0 library Bonesplitter to hand; p0 shuffles
-7 | p0 board: Sol Ring; Runeclaw Bear
: p0 emblem
to p0 combat -> Sol Ring
: Sol Ring is creature, Robot; Sol Ring 0/0; Sol Ring counter +1/+1 3
start | p0 hand: Memnite
cast Memnite
= Tezzeret, Cruel Captain loyalty 11
# Tezzeret, Cruel Machinist
+1
: p0 draws 1
0 -> Sol Ring | p0 board: Sol Ring; Memnite
: Sol Ring is creature; Sol Ring 5/5
-7 -> Shock; Elvish Mystic
?
= p0 hand size 0
= p0 count artifact 3
# Tezzeret, Master of Metal
+1
: p0 library Mind Stone to hand; p0 bottoms 1
-3 -> p1 | p0 board: Memnite; Sol Ring; Greed
: p1 life -2
-8 -> p1
: Hill Giant to p0; Wind Drake to p0; Sol Ring to p0
# Tezzeret, Master of the Bridge
+2 | p0 board: Memnite; Sol Ring; Greed
: p1 life -2; p2 life -2; p0 life +2
-3 -> Bonesplitter
: p0 graveyard Bonesplitter to hand
-8 | p0 library: Mind Stone; Opt; Memnite; Shock; Mountain
: p0 exiles top 10; p0 exile Mind Stone to board; p0 exile Memnite to board
start | p0 hand: Serra Angel | p0 board: Memnite; Sol Ring; Mind Stone
cast Serra Angel
= p0 untapped 18
# The Aetherspark
+1 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 1
attack Runeclaw Bear at p1
= The Aetherspark loyalty 14
to p1 main
= p1 cant attack Hill Giant at The Aetherspark
-5
: p0 draws 2
-10 -> red
: p0 mana RRRRRRRRRR
# The Eternal Wanderer
+1 -> Hill Giant
: Hill Giant exiled
to p1 main
= p1 board Wind Drake; Sol Ring
to p2 upkeep
= p1 board has Hill Giant
0
: p0 gets Samurai 2/2 [white, double strike]
-4 -> Memnite; Wind Drake; Ornithopter
: Runeclaw Bear dies; Hill Giant dies; Craw Wurm dies
# The Royal Scions
+1 -> Shock
: p0 draws 1; p0 discards Shock
+1 #2 -> Runeclaw Bear
: Runeclaw Bear +2/+0; Runeclaw Bear has first strike, trample
-8 -> p1
: p0 draws 4; p1 life -6
# The Theorist, Jace Beleren
+1
: p0 gets Illusion 1/1 [blue]
to p1 main
= p0 hand size 3
-2 -> Hill Giant; Craw Wurm
: Hill Giant to hand; Craw Wurm to hand
-6
: p0 draws 3; p0 creatures counter +1/+1 5
# The Wanderer
-2 -> Craw Wurm | p1 hand: Shock; Shock | p1 lands: 2 Mountain
: Craw Wurm exiled
p1 cast Shock -> p0
= p0 life 20
p1 cast Shock -> Runeclaw Bear
= p0 board has Runeclaw Bear
# The Wandering Emperor
+1 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 1; Runeclaw Bear has first strike
-1
: p0 gets Samurai 2/2 [white, vigilance]
-2 -> Hill Giant | p1 board: Hill Giant (tapped); Wind Drake
: Hill Giant exiled; p0 life +2
# The Wandering Emperor (hand)
start
to p1 main
cast The Wandering Emperor
loyalty -1
= Samurai 2/2
= The Wandering Emperor loyalty 2
# Tibalt, Rakish Instigator
-2
: p0 gets Devil 1/1 [red, others 1]
cast Shock -> Devil; p1
= p1 life 19
# Tibalt, the Fiend-Blooded
+1
?
= p0 hand size 2
= p0 graveyard size 4
-4 -> p1
: p1 life -2
-6 | p1 board: Hill Giant (tapped)
: Hill Giant to p0; Hill Giant untapped; p2 creatures to p0; p0 creatures has haste
# Tyvar Kell
+1 -> Elvish Mystic | p0 board: Elvish Mystic (tapped); Memnite
: Elvish Mystic untapped; Elvish Mystic counter +1/+1 1; Elvish Mystic has deathtouch
0
: p0 gets Elf Warrior 1/1 [green, others 1]
-6
: p0 emblem
cast Elvish Mystic
= Elvish Mystic has haste
= p0 hand size 3
# Tyvar, Jubilant Brawler
+1 -> Runeclaw Bear | p0 board: Runeclaw Bear (tapped)
: Runeclaw Bear untapped
-2 -> Savannah Lions
: p0 mills 3; p0 graveyard Savannah Lions to board
start
cast Elvish Mystic
activate Elvish Mystic
= Elvish Mystic tapped
# Ugin, Eye of the Storms
+2
: p0 life +3; p0 draws 1
0
: p0 mana CCC
-11 -> Mind Stone; Memnite | p0 library: Mind Stone; Opt; Memnite; Shock
: p0 library Mind Stone to exile; p0 library Memnite to exile; p0 shuffles
cast Mind Stone -> Hill Giant
= p1 exile Hill Giant
= p0 untapped 20
# Ugin, the Ineffable
+1
?
= Spirit 2/2
= Spirit is colorless
= p0 library size 26
cast Shock -> Spirit
= p0 hand Elvish Mystic; Serra Angel
-3 -> Hill Giant
: Hill Giant dies
# Ugin, the Spirit Dragon
+2 -> p1
: p1 life -3
-X X=4
: Runeclaw Bear exiled; Greed exiled; Hill Giant exiled; Wind Drake exiled
-10 -> Serra Angel; Mind Stone; Elvish Mystic
: p0 life +7; p0 draws 7; p0 hand Serra Angel to board; p0 hand Mind Stone to board; p0 hand Elvish Mystic to board
# Valki, God of Lies (hand)
start
cast Valki, God of Lies -> Grizzly Bears
= p1 hand Cancel
= p1 exile Grizzly Bears
activate Valki, God of Lies -> 2; Grizzly Bears
= p0 count Grizzly Bears 1
# Tibalt, Cosmic Impostor (hand)
start
cast Tibalt, Cosmic Impostor
= Tibalt, Cosmic Impostor loyalty 5
loyalty +2
= p1 exile Air Elemental
= p2 exile Murder
= p0 exile Serra Angel
cast Air Elemental
= p0 board has Air Elemental
# Tibalt, Cosmic Impostor
+2
: p0 exiles top 1; p1 exiles top 1; p2 exiles top 1
-3 -> Sol Ring
: Sol Ring exiled
-8
: p0 graveyard exiled; p1 graveyard exiled; p2 graveyard exiled; p0 mana RRR
# Venser, the Sojourner
+2 -> Memnite
: Memnite exiled
to p0 end
: p0 exile Memnite to board
-1
~
attack Runeclaw Bear at p1 / Hill Giant blocks Runeclaw Bear
= p1 life 18
-8
: p0 emblem
cast Shock -> p1; Hill Giant
= p1 exile Hill Giant
# Vivien Reid
+1 -> Serra Angel
: p0 library Serra Angel to hand; p0 bottoms 3 any
-3 -> Wind Drake
: Wind Drake dies
-8
: p0 emblem; p0 creatures +2/+2; p0 creatures has vigilance, trample, indestructible
# Vivien of the Arkbow
+2 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 2
-3 -> Runeclaw Bear; Wind Drake
: Wind Drake dies
-9
: p0 creatures +4/+4; p0 creatures has trample
# Vivien on the Hunt
+2 -> yes; Runeclaw Bear; Centaur Courser
: Runeclaw Bear dies; p0 library Centaur Courser to board; p0 shuffles
+1 -> Serra Angel; Centaur Courser
: p0 mills 5; p0 graveyard Serra Angel to hand; p0 graveyard Centaur Courser to hand
-1
: p0 gets Rhino Warrior 4/4 [green]
# Vivien, Arkbow Ranger
+1 -> Runeclaw Bear; Memnite
: Runeclaw Bear counter +1/+1 1; Memnite counter +1/+1 1; Runeclaw Bear has trample; Memnite has trample
-3 -> Runeclaw Bear; Koth of the Hammer | p1 board: Koth of the Hammer
: Koth of the Hammer counter loyalty -2
-5
~ nothing outside the game
# Vivien, Champion of the Wilds
+1 -> Runeclaw Bear
: Runeclaw Bear has reach, vigilance
-2 -> Serra Angel
?
= p0 library size 26
cast Serra Angel
= p0 board has Serra Angel
start
to p1 main
cast Elvish Mystic
= p0 board has Elvish Mystic
# Vivien, Monsters' Advocate
+1 -> trample
: p0 gets Beast 3/3 [green]; Beast counter trample 1; Beast has trample
-2 | p0 hand: Centaur Courser | p0 library: Opt; Elvish Mystic; Serra Angel
~
cast Centaur Courser -> Elvish Mystic
= p0 board has Centaur Courser; Elvish Mystic
start
cast Serra Angel
= p0 board has Serra Angel
# Vivien, Nature's Avenger
+1 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 3
-1 | p0 library: Opt; Mind Stone; Serra Angel; Shock
: p0 library Serra Angel to hand; p0 bottoms 2 any
-6 -> Runeclaw Bear
: Runeclaw Bear +10/+10; Runeclaw Bear has trample
# Vraska the Unseen
+1
~
to p1 main
attack Hill Giant at Vraska the Unseen; Wind Drake at p0
= p1 graveyard has Hill Giant
= p1 board has Wind Drake
= Vraska the Unseen loyalty 8
-3 -> Sol Ring
: Sol Ring dies
-7
: p0 gets 3 Assassin 1/1 [black, others 1]
to p0 main
attack Assassin at p1
= p1 lost
# Vraska, Betrayal's Sting
0 -> Vraska, Betrayal's Sting
: p0 draws 1; p0 life -1; Vraska, Betrayal's Sting counter loyalty 1
-2 -> Wind Drake
?
= Wind Drake is Treasure
= Wind Drake is Artifact
= Wind Drake isnt Creature
= Wind Drake isnt Drake
= Wind Drake lacks flying
= Wind Drake is Blue
-9 -> p1
: p1 counter poison +9
# Vraska, Golgari Queen
+2 -> yes; Memnite
: Memnite dies; p0 life +1; p0 draws 1
-3 -> Wind Drake
: Wind Drake dies
-9
: p0 emblem
attack Runeclaw Bear at p1
= p1 lost
# Vraska, Regal Gorgon
+2 -> Runeclaw Bear
: Runeclaw Bear counter +1/+1 1; Runeclaw Bear has menace
-3 -> Hill Giant
: Hill Giant dies
-10 | p0 graveyard: Savannah Lions; Hill Giant; Shock
: p0 creatures counter +1/+1 2
# Vraska, Relic Seeker
+2
: p0 gets Pirate 2/2 [black, menace]
-3 -> Sol Ring
: Sol Ring dies; p0 gets Treasure [artifact, others 1]
-10 -> p1
: p1 life -19
# Vraska, Scheming Gorgon
+2
: p0 creatures +1/+0
-3 -> Hill Giant
: Hill Giant dies
-10
: p0 creatures has deathtouch; p0 creatures others +1
attack Runeclaw Bear at p1
= p1 lost
# Vraska, Swarm's Eminence
-2
: p0 gets Assassin 1/1 [black, deathtouch, others 1]
to p0 main
attack Assassin at p1
= Assassin +1/+1 1
# Vronos, Masked Inquisitor
+1 -> Koth of the Hammer | p0 board: Koth of the Hammer; Memnite
~
to p0 end
: Koth of the Hammer gone
to p0 main
= p0 board has Koth of the Hammer
-2 -> Hill Giant; Craw Wurm
: Hill Giant to hand; Craw Wurm to hand
-7 -> Sol Ring | p0 board: Sol Ring; Memnite
: Sol Ring 9/9; Sol Ring is creature, Construct; Sol Ring has vigilance, indestructible; Sol Ring others +1
# Will Kenrith
+2 -> Wind Drake; Hill Giant
: Wind Drake 0/3; Hill Giant 0/3; Wind Drake lacks flying
-2 -> p0 | p0 hand: Divination
: p0 draws 2
cast Divination
= p0 untapped 19
-8 -> p0
: p0 emblem
cast Shock -> p1; p2
= p1 life 18
= p2 life 18
# Wrenn and Realmbreaker
+1 -> Forest
: Forest 3/3; Forest is creature, Elemental; Forest has vigilance, hexproof, haste
-2 -> Serra Angel
: p0 mills 3; p0 graveyard Serra Angel to hand
-7
: p0 emblem
cast Savannah Lions
= p0 board has Savannah Lions
= p0 cant cast Lightning Strike
# Wrenn and Seven
+1
: p0 library Mountain to hand; p0 mills 3
0 -> Forest; Swamp | p0 hand: Forest; Swamp; Shock
?
= p0 hand Shock
= p0 untapped 20
= p0 count land 22
-3 | p0 lands: 3 Forest
: p0 gets Treefolk 3/3 [green, reach, others 1]
-8
: p0 graveyard Savannah Lions to hand; p0 graveyard Bonesplitter to hand; p0 emblem
# Wrenn and Seven
-8 | p0 hand: 9 Shock
?
to p1 upkeep
= p0 hand size 11
# Wrenn and Six
+1 -> Forest | p0 graveyard: Forest; Shock
: p0 graveyard Forest to hand
-1 -> p1
: p1 life -1
-7 | p0 hand: Forest
: p0 emblem
cast Lightning Strike -> p1
= p1 life 17
= p0 graveyard has Forest; Lightning Strike
# Xenagos, the Reveler
+1 -> red; green
: p0 mana RG
0
: p0 gets Satyr 2/2 [red, green, haste]
-6 -> Serra Angel; Mountain; Centaur Courser
: p0 exiles top 7; p0 exile Serra Angel to board; p0 exile Mountain to board; p0 exile Centaur Courser to board
# Zariel, Archduke of Avernus
+1
: p0 creatures +1/+0; p0 creatures has haste
0
: p0 gets Devil 1/1 [red, others 1]
-6
: p0 emblem
attack Runeclaw Bear at p1 -> Runeclaw Bear
= p1 life 16
"""


def test_no_planeswalker_is_missing() -> None:
    there = {re.sub(r"( \([^()]*\))+$", "", row.card) for row in rows(TABLE)}
    lacking = [
        face for card, face, _ in WALKERS if face not in there and {card, front(card)} & KNOWN
    ]
    assert not lacking


GROUPS: dict[str, list[Row]] = {}
for _row in rows(TABLE):
    GROUPS.setdefault(re.sub(r"( \([^()]*\))+$", "", _row.card), []).append(_row)


@pytest.mark.parametrize("name", GROUPS)
def test_each_loyalty_ability(name: str) -> None:
    said, wrong = set[str](), []
    for row in GROUPS[name]:
        texts, found = play(row)
        said.update(texts)
        wrong += [f"{row.title}: {x}" for x in found]
    assert not wrong
    assert not [line for line in loyalties(name) if line not in said], "never activated"


# ---- What is the same for all ----


@pytest.mark.parametrize("card", FRONTS)
def test_cast_and_activated_once_as_a_sorcery(card: str) -> None:
    """[CR 306.5b,606.3]"""
    name = front(card)
    if not {card, name} & KNOWN:
        pytest.skip("not among the cards")
    setup = {"p0 hand": "Memnite", "p1 board": "Hill Giant (tapped); Wind Drake; Sol Ring"}
    t = Played(Row(f"{name} (hand)", setup, "start"))
    t.cast(name, *(["4"] if name == "Nissa, Steward of Elements" else []))
    face = (TEXTS.cards[card].get("card_faces") or [TEXTS.cards[card]])[0]
    counters = on_the_table(t)
    assert counters is not None
    has = OTHERWISE.get(name) or int(face["loyalty"])
    assert counters["loyalty"] == has
    # No more loyalty can be paid than there is; what isn't offered may lack a target.
    offered = [plain(x) for x in t.offered()]
    assert offered
    assert set(offered) <= set(loyalties(name))
    for line in offered:
        cost = line.split(":")[0].replace("−", "-")
        assert cost == "-X" or int(cost) >= -has
    # Not while something is on the stack, unless it is said.
    late = t.copy()
    late.cast("Memnite", hold=True)
    assert late.view()["stack"]
    entered = name == "The Wandering Emperor"
    assert bool(late.offered()) == (name in ANY_TURN or entered)
    t.cost = offered[0].split(":")[0].replace("−", "-")
    t.nth, t.x, t.picks = 0, 0, []
    t.loyal()
    if on_the_table(t) is None:
        return
    if name != "Comet, Stellar Pup":
        assert t.offered() == []
    # The turn of another player, when nothing has been activated yet.
    late = t.copy()
    late.until("main", active=1)
    late.turn_to(0)
    if on_the_table(late) is not None:
        assert bool(late.offered()) == (name in ANY_TURN)


PHYREXIAN = [card for card in FRONTS if "/P" in (TEXTS.cards[card].get("mana_cost") or "")]


@pytest.mark.parametrize("name", PHYREXIAN)
def test_compleated(name: str) -> None:
    """[CR 702.150a]"""
    card = TEXTS.cards[name]
    for n in range(card["mana_cost"].count("/P") + 1):
        t = Played(Row(f"{name} (hand)", {}, "start"))
        t.cast(name, *["life"] * n)
        counters = on_the_table(t)
        assert counters is not None
        assert counters["loyalty"] == int(card["loyalty"]) - 2 * n
        assert t.view()["players"][0]["life"] == 20 - 2 * n


def test_what_a_wrong_table_says() -> None:
    """That the table is really compared."""
    right = "# Koth of the Hammer\n-2 | p0 lands: 3 Mountain\n: p0 mana RRR"
    for table, wrong in (
        (right, 0),
        (right.replace("RRR", "RR"), 1),
        (right.replace(": p0 mana RRR", ": p0 mana RRR; p1 life -1"), 1),
        (right.replace(": p0 mana RRR", "~"), 1),
    ):
        [row] = rows(table)
        assert len(play(row)[1]) == wrong, table
