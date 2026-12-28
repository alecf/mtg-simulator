"""Single lines about cards that move, are cast from elsewhere, or are remembered.

What is expected here was written from the texts, the rulings and the rules, not from the definitions.
"""

import pytest
from combat_texts import new
from test_rules_library_newer import play

GAMES: dict[str, tuple[str, str]] = {
    "all three": (
        "Kosei, Penitent Warlord",
        """
        me: Kosei, Penitent Warlord (+1/+1 1); Holy Strength (on Kosei, Penitent Warlord); Bonesplitter (on Kosei, Penitent Warlord)
        attack Kosei, Penitent Warlord
        = opp life 16
        = me hand 4 Wastes
    """,
    ),
    "no counter": (
        "Kosei, Penitent Warlord",
        """
        me: Kosei, Penitent Warlord; Holy Strength (on Kosei, Penitent Warlord); Bonesplitter (on Kosei, Penitent Warlord)
        attack Kosei, Penitent Warlord
        = opp life 17
        = me hand none
    """,
    ),
    "the greatest spell of the turn": (
        "Rootha, Mastering the Moment",
        """
        me: Rootha, Mastering the Moment
        me hand: Divination; Shock; Hill Giant
        cast Hill Giant
        cast Divination
        cast Shock -> opp
        to combat
        = Elemental 3/3
        = Elemental has haste
    """,
    ),
    "no spell this turn": (
        "Rootha, Mastering the Moment",
        """
        me: Rootha, Mastering the Moment
        me hand: Hill Giant
        cast Hill Giant
        to combat
        = me count Elemental 0
    """,
    ),
    "the same types [CR 205.2a]": (
        "Demonic Covenant",
        """
        me: Demonic Covenant
        me library: Memnite; Ornithopter
        to end
        = me board Demon
    """,
    ),
    "one type in common": (
        "Demonic Covenant",
        """
        me: Demonic Covenant
        me library: Memnite; Hill Giant
        to end
        = me board Demon; Demonic Covenant
        = me graveyard Hill Giant; Memnite
    """,
    ),
    "three of its symbols": (
        "Omnath, Locus of All",
        """
        me: Omnath, Locus of All
        me lands: Swamp
        me library: Shock; Phyrexian Obliterator
        start: my upkeep
        to my main
        = me hand Phyrexian Obliterator; Shock
        cast Phyrexian Obliterator
        = me untapped 0
    """,
    ),
    "too few symbols": (
        "Omnath, Locus of All",
        """
        me: Omnath, Locus of All
        me lands: Swamp
        me library: Shock; Hill Giant
        start: my upkeep
        to my main
        = me hand Hill Giant; Shock
        = me cant cast Hill Giant
    """,
    ),
    "a smaller hand": (
        "Inspired Idea",
        """
        me hand: Inspired Idea; 3 Shock
        cast Inspired Idea
        = me hand 3 Shock; 3 Wastes
        to opp main
        = me count Shock 0
        = me library 27
        to my upkeep
        = me graveyard has Inspired Idea
        = me cant cast Opt
    """,
    ),
    "from any graveyard": (
        "Coram, the Undertaker",
        """
        me: Coram, the Undertaker
        me library: Hill Giant
        opp library: Forest
        opp graveyard: Ornithopter
        = me cant cast Ornithopter
        attack Coram, the Undertaker
        = me cant cast Ornithopter
        cast Hill Giant
        play Forest
        = me board has Hill Giant
    """,
    ),
    "one of them each turn": (
        "Coram, the Undertaker",
        """
        me: Coram, the Undertaker
        me library: Memnite
        opp library: Ornithopter
        attack Coram, the Undertaker
        cast Ornithopter
        = me cant cast Memnite
    """,
    ),
    "not their own": (
        "Ian Malcolm, Chaotician",
        """
        me: Ian Malcolm, Chaotician
        me hand: Divination
        me library: Shock; Shock; Hill Giant
        opp hand: Divination
        opp lands: 8 Island
        opp library: Memnite; Shock; Opt; Ornithopter
        cast Divination
        = me exile Hill Giant
        = me cant cast Hill Giant
        to opp main
        = opp can cast Hill Giant
        opp cast Divination
        = opp exile Ornithopter
        = opp cant cast Ornithopter
        opp cast Hill Giant
        = opp board has Hill Giant
        to my main
        cast Ornithopter
        = me board has Ornithopter
    """,
    ),
    "a mask": (
        "Uba Mask",
        """
        me: Uba Mask
        me hand: Divination
        me library: Shock; Forest; Memnite
        opp library: Ornithopter
        cast Divination
        = me hand none
        = me exile Forest; Shock
        play Forest
        to opp main
        = opp exile Ornithopter
        = me cant cast Ornithopter
        = me cant cast Shock
        opp cast Ornithopter
        = opp board has Ornithopter
        to my main
        = me cant cast Shock
        cast Memnite
        = me board has Memnite
    """,
    ),
    "an ambush": (
        "Qasali Ambusher",
        """
        start: opp main
        opp: Hill Giant
        me lands: Forest; Plains
        me hand: Qasali Ambusher
        = me cant cast Qasali Ambusher
        opp attack Hill Giant ...
        cast Qasali Ambusher
        = me board has Qasali Ambusher
        = me untapped 2
    """,
    ),
    "not for its mana cost": (
        "Qasali Ambusher",
        """
        start: opp main
        opp: Hill Giant
        me lands: 2 Forest; Tundra
        me hand: Qasali Ambusher
        opp attack Hill Giant ...
        = me can cast Qasali Ambusher
    """,
    ),
    "no Plains": (
        "Qasali Ambusher",
        """
        start: opp main
        opp: Hill Giant
        me lands: 4 Forest; Mox Pearl
        me hand: Qasali Ambusher
        opp attack Hill Giant ...
        = me cant cast Qasali Ambusher
    """,
    ),
    "teamwork at any time": (
        "Quantum Reduction",
        """
        start: opp main
        me: Hill Giant
        opp: Serra Angel
        me hand: Quantum Reduction
        cast Quantum Reduction -> Serra Angel; Hill Giant
        = Serra Angel -1/4
        = Hill Giant tapped
    """,
    ),
    "nobody to help": (
        "Quantum Reduction",
        """
        start: opp main
        opp: Serra Angel
        me hand: Quantum Reduction
        = me cant cast Quantum Reduction
    """,
    ),
    "until the last is a land": (
        "Rally the Horde",
        """
        me hand: Rally the Horde
        me library: Forest; Shock; Opt; Memnite; Shock; Forest; Hill Giant
        cast Rally the Horde
        = me count Warrior 4
        = me exile lacks Hill Giant
    """,
    ),
    "a modified one": (
        "Lethal Throwdown",
        """
        me: Hill Giant (+1/+1 1); Memnite
        opp: Serra Angel
        me hand: Lethal Throwdown
        cast Lethal Throwdown -> Pay with 2; Serra Angel
        = opp graveyard Serra Angel
        = me hand Wastes
    """,
    ),
    "a plain one": (
        "Lethal Throwdown",
        """
        me: Hill Giant (+1/+1 1); Memnite
        opp: Serra Angel
        me hand: Lethal Throwdown
        cast Lethal Throwdown -> Pay with 1; Serra Angel; Memnite
        = opp graveyard Serra Angel
        = me hand none
    """,
    ),
    "instead of losing": (
        "Lich's Mirror",
        """
        start: opp main
        me life: 2
        me: Lich's Mirror
        opp: Memnite
        me hand: Opt
        me graveyard: Memnite
        opp hand: Shock
        opp cast Shock -> me
        = me life 20
        = me board none
        = me graveyard none
        = me library 46
        = opp board Memnite
    """,
    ),
    "as many as Elves": (
        "Maralen, Fae Ascendant",
        """
        me: Maralen, Fae Ascendant
        me hand: Llanowar Elves; Elvish Mystic
        opp library: Divination; Opt; Grizzly Bears; Memnite
        cast Llanowar Elves
        = opp exile Divination; Opt
        = me cant cast Divination
        cast Elvish Mystic
        = me can cast Divination
        cast Grizzly Bears
        = me board has Grizzly Bears
        = me untapped 18
        = me cant cast Memnite
    """,
    ),
    "only of this turn": (
        "Maralen, Fae Ascendant",
        """
        me: Maralen, Fae Ascendant
        me hand: Llanowar Elves
        opp library: Memnite; Ornithopter
        cast Llanowar Elves
        = me can cast Memnite
        to my main
        = me cant cast Memnite
    """,
    ),
    "types in common": (
        "Cemetery Prowler",
        """
        me hand: Cemetery Prowler; Gold Myr; Hill Giant; Divination
        me graveyard: Ornithopter
        cast Cemetery Prowler
        = me exile Ornithopter
        = me untapped 17
        cast Gold Myr
        = me untapped 17
        cast Hill Giant
        = me untapped 14
        cast Divination
        = me untapped 11
    """,
    ),
    "the first of each turn": (
        "Weftwalking",
        """
        me: Weftwalking
        me hand: Hill Giant; Divination; Shock
        opp hand: Hill Giant
        cast Hill Giant -> alt
        = me untapped 20
        cast Divination
        = me untapped 17
        to opp main
        cast Shock -> opp
        = me untapped 16
        opp cast Hill Giant -> alt
        = opp untapped 20
    """,
    ),
    "paid energy": (
        "Blaster Hulk",
        """
        me hand: Aether Chaser; Blaster Hulk
        cast Aether Chaser
        to my main
        attack Aether Chaser
        = me count Servo 1
        cast Blaster Hulk
        = me untapped 14
    """,
    ),
    "four energy": (
        "Izzet Generatorium",
        """
        me: Izzet Generatorium
        me hand: 2 Aether Chaser
        cast Aether Chaser
        = me energy 3
        cast Aether Chaser
        to my main
        = me cant activate Izzet Generatorium
        attack Aether Chaser; Aether Chaser
        = me energy 2
        activate Izzet Generatorium
        = me hand 2 Wastes
    """,
    ),
    "too little energy": (
        "Izzet Generatorium",
        """
        me: Izzet Generatorium
        me hand: Aether Chaser
        cast Aether Chaser
        to my main
        attack Aether Chaser
        = me energy 1
        = me cant activate Izzet Generatorium
    """,
    ),
    "against its colors": (
        "Opal Titan",
        """
        start: opp main
        me: Opal Titan
        me hand: Shock
        opp hand: Hill Giant
        opp cast Hill Giant
        = Opal Titan 4/4
        = Opal Titan is Giant
        = Opal Titan isnt enchantment
        = cast Shock targets me; opp; Hill Giant
    """,
    ),
    "both tops": (
        "Naya Soulbeast",
        """
        me hand: Naya Soulbeast
        me library: Hill Giant
        opp library: Shock
        cast Naya Soulbeast
        = Naya Soulbeast 5/5
        = Naya Soulbeast has trample
        = me saw Shock
    """,
    ),
    "a parent": (
        "Cherished Hatchling",
        """
        start: opp main
        me: Cherished Hatchling
        opp: Ornithopter; Hill Giant
        me hand: Shock; Raptor Companion
        = me cant cast Raptor Companion
        cast Shock -> Cherished Hatchling
        cast Raptor Companion -> Ornithopter; yes
        = opp board Hill Giant
        = me board Raptor Companion
    """,
    ),
    "X is its mana value": (
        "Relentless Dead",
        """
        me: Relentless Dead
        me hand: Shock
        me lands: 5 Swamp; Mountain
        me graveyard: Gravedigger; Hill Giant
        cast Shock -> Relentless Dead
        = me board Gravedigger
        = me untapped 0
        = me hand has Relentless Dead
    """,
    ),
    "one of each": (
        "Võx, Child of the Collective",
        """
        me hand: Võx, Child of the Collective; 2 Gold Myr
        cast Võx, Child of the Collective
        = me untapped 15
        cast Gold Myr
        = me untapped 14
        cast Gold Myr
        = me untapped 12
    """,
    ),
    "under my control": (
        "Lagrella, the Magpie",
        """
        me: Hill Giant
        opp: Memnite; Ornithopter
        me hand: Lagrella, the Magpie; Murder
        cast Lagrella, the Magpie -> Hill Giant; Memnite
        = me board Lagrella, the Magpie
        = opp board Ornithopter
        cast Murder -> Lagrella, the Magpie
        = Hill Giant 5/5
        = Memnite 1/1
    """,
    ),
    "a turn for them": (
        "Eon Frolicker",
        """
        me hand: Eon Frolicker
        opp hand: Shock
        cast Eon Frolicker
        to opp main
        = opp cast Shock targets opp; Eon Frolicker
        to opp main
        = me library 30
        = opp library 28
        to my main
        = me library 29
        to opp main
        = opp cast Shock targets me; opp; Eon Frolicker
    """,
    ),
    "a present": (
        "Dack Fayden, Helping Hand",
        """
        me hand: Dack Fayden, Helping Hand
        me library: Shock; Hill Giant; Memnite
        cast Dack Fayden, Helping Hand
        = opp board Hill Giant
        = Hill Giant is goaded
        = me board Dack Fayden, Helping Hand
        = me library 32
    """,
    ),
    "a pile": (
        "Parallel Thoughts",
        """
        me hand: Parallel Thoughts
        me library: 7 Shock; Opt
        cast Parallel Thoughts -> Shock; Shock; Shock; Shock; Shock; Shock; Shock
        = me library 31
        to my main
        = me library 31
        = me hand Shock
    """,
    ),
    "with somebody's help": (
        "Aradesh, the Founder",
        """
        me: Aradesh, the Founder (+1/+1 3); Hill Giant
        attack Aradesh, the Founder -> yes
        = opp life 6
        = me hand Wastes
    """,
    ),
    "alone": (
        "Aradesh, the Founder",
        """
        me: Aradesh, the Founder; Hill Giant (tapped)
        attack Aradesh, the Founder
        = opp life 19
        = me hand none
    """,
    ),
    "the other": (
        "Spellweaver Helix",
        """
        me hand: Spellweaver Helix; Divination
        opp graveyard: Divination; Lava Spike; Shock
        cast Spellweaver Helix -> Divination; Lava Spike
        cast Divination -> yes; Lava Spike; opp
        = opp life 17
        = me hand 2 Wastes
    """,
    ),
    "somebody pays": (
        "Ice Cave",
        """
        start: opp main
        me: Ice Cave
        opp hand: Hill Giant
        opp cast Hill Giant
        = opp graveyard Hill Giant
        = me untapped 16
    """,
    ),
    "nobody pays": (
        "Ice Cave",
        """
        start: opp main
        me: Ice Cave
        me lands: 4 Forest
        opp hand: Hill Giant
        opp cast Hill Giant
        = opp board Hill Giant
    """,
    ),
    "one of those that left": (
        "Spirit of Resilience",
        """
        me: Spirit of Resilience
        me hand: Raise Dead
        me graveyard: Hill Giant
        cast Raise Dead
        = me board Hill Giant
        = Hill Giant 4/4
        to opp main
        = Spirit of Resilience 3/3
    """,
    ),
    "for two each": (
        "Feather, Radiant Arbiter",
        """
        me: Feather, Radiant Arbiter; Hill Giant; Memnite; Grizzly Bears
        me hand: Giant Growth
        cast Giant Growth -> Feather, Radiant Arbiter; Hill Giant; Memnite
        = Hill Giant 6/6
        = Memnite 4/4
        = Grizzly Bears 2/2
        = Feather, Radiant Arbiter 7/6
        = me untapped 15
    """,
    ),
    "in secret fire": (
        "Gandalf of the Secret Fire",
        """
        start: opp main
        me: Gandalf of the Secret Fire
        me hand: Shock; Opt
        cast Shock -> opp
        = me exile Shock
        to my main
        cast Opt
        = me graveyard Opt
        to opp main
        to my main
        = opp life 18
        to opp main
        to my draw -> Shock; opp
        = opp life 16
        = me graveyard has Shock
    """,
    ),
    "nine cards": (
        "Wiretapping",
        """
        me hand: Wiretapping; 7 Shock
        me library: Hill Giant
        cast Wiretapping -> Hill Giant
        to my main -> Hill Giant
        = me board has Hill Giant
        = me library 28
    """,
    ),
    "a bare hand": (
        "Stromgald Spy",
        """
        me: Stromgald Spy
        opp hand: Shock
        attack Stromgald Spy
        = opp life 20
        = me saw Shock
    """,
    ),
    "a turn later": (
        "Meandering Towershell",
        """
        me: Meandering Towershell
        attack Meandering Towershell
        = me exile Meandering Towershell
        = opp life 20
        to my main
        = me exile Meandering Towershell
        to main2
        = Meandering Towershell tapped
        = opp life 15
        = me exile none
    """,
    ),
    "another blocker": (
        "Aetherplasm",
        """
        start: opp main
        me: Aetherplasm
        me hand: Serra Angel
        opp: Hill Giant
        opp attack Hill Giant | Aetherplasm blocks Hill Giant -> yes; Serra Angel
        = me hand Aetherplasm
        = me board Serra Angel
        = opp graveyard Hill Giant
        = me life 20
    """,
    ),
    "from the depths": (
        "Panglacial Wurm",
        """
        me hand: Rampant Growth
        me library: Panglacial Wurm; Forest
        cast Rampant Growth -> Panglacial Wurm; Forest
        = me board Panglacial Wurm
    """,
    ),
    "enchant creature": (
        "Rootwater Shaman",
        """
        start: opp main
        me: Rootwater Shaman
        me hand: Holy Strength; Utopia Sprawl
        = me can cast Holy Strength
        = me cant cast Utopia Sprawl
    """,
    ),
    "given back": (
        "Pure Intentions",
        """
        start: opp main
        me hand: Pure Intentions; Shock; Opt
        opp hand: Mind Rot
        cast Pure Intentions
        opp cast Mind Rot -> me
        = me hand Opt; Shock
    """,
    ),
    "it comes back itself": (
        "Pure Intentions",
        """
        start: opp main
        me hand: Pure Intentions; Shock
        opp hand: Mind Rot
        opp cast Mind Rot -> me
        = me graveyard Pure Intentions; Shock
        to end
        = me hand Pure Intentions
    """,
    ),
    "for eight more": (
        "Mavinda, Students' Advocate",
        """
        me: Mavinda, Students' Advocate
        me graveyard: Shock
        = me cant cast Shock
        activate Mavinda, Students' Advocate
        cast Shock -> opp
        = me untapped 11
        = me exile Shock
        = opp life 18
    """,
    ),
    "for a friend": (
        "Mavinda, Students' Advocate",
        """
        me: Mavinda, Students' Advocate
        me graveyard: Giant Growth
        activate Mavinda, Students' Advocate
        cast Giant Growth -> Mavinda, Students' Advocate
        = me untapped 19
        = Mavinda, Students' Advocate 5/6
    """,
    ),
    "for life": (
        "Marshland Bloodcaster",
        """
        me: Marshland Bloodcaster
        me hand: Hill Giant; Divination
        activate Marshland Bloodcaster
        cast Hill Giant -> alt
        = me life 16
        = me untapped 18
        cast Divination
        = me life 16
        = me untapped 15
    """,
    ),
    "face up": (
        "Hauntwoods Shrieker",
        """
        me: Hauntwoods Shrieker
        me library: Hill Giant; Shock
        attack Hauntwoods Shrieker -> Hill Giant
        = Hill Giant 2/2
        activate Hauntwoods Shrieker -> yes
        = Hill Giant 3/3
    """,
    ),
    "no creature card": (
        "Hauntwoods Shrieker",
        """
        me: Hauntwoods Shrieker
        me library: Hill Giant; Shock
        attack Hauntwoods Shrieker -> Shock
        activate Hauntwoods Shrieker
        = Shock 2/2
    """,
    ),
    "one of four": (
        "Flowstone Sculpture",
        """
        me: Flowstone Sculpture
        me hand: 2 Shock
        activate Flowstone Sculpture -> first strike
        = Flowstone Sculpture 4/4
        = Flowstone Sculpture has first strike
        = Flowstone Sculpture lacks flying
        activate Flowstone Sculpture -> +1/+1 counter
        = Flowstone Sculpture 5/5
        to opp main
        = Flowstone Sculpture has first strike
    """,
    ),
    "a blessing": (
        "Nature's Blessing",
        """
        me: Nature's Blessing; Memnite
        me hand: Shock
        activate Nature's Blessing -> trample
        = Memnite has trample
        = Memnite 1/1
    """,
    ),
    "shards": (
        "Niko, Light of Hope",
        """
        me: Hill Giant
        me hand: Niko, Light of Hope
        cast Niko, Light of Hope
        = me count Shard 2
        to my main
        activate Niko, Light of Hope
        = me count Hill Giant 2
        = me exile Hill Giant
        to opp main
        = me count Hill Giant 1
        = me count Shard 2
        = me exile none
    """,
    ),
    "all the swords": (
        "Sword of the Ages",
        """
        me: Sword of the Ages; Hill Giant; Memnite; Ornithopter
        activate Sword of the Ages -> opp; Hill Giant; Memnite
        = opp life 16
        = me exile Hill Giant; Memnite; Sword of the Ages
        = me board Ornithopter
    """,
    ),
    "only flashback": (
        "Altar of the Lost",
        """
        me: Altar of the Lost
        me lands: none
        me hand: Shock
        me graveyard: Deep Analysis
        = me cant cast Shock
        cast Deep Analysis -> me
        = me life 17
        = me hand has 2 Wastes
    """,
    ),
    "only enchantments": (
        "Creeping Peeper",
        """
        me: Creeping Peeper
        me lands: none
        me hand: Curiosity; Opt
        = me cant cast Opt
        = me can cast Curiosity
    """,
    ),
    "or kicked": (
        "Volshe Tideturner",
        """
        me: Volshe Tideturner
        me lands: none
        me hand: Opt; Curiosity
        = me can cast Opt
        = me cant cast Curiosity
    """,
    ),
    "six cards from the past": (
        "Garth One-Eye",
        """
        me: Garth One-Eye
        activate Garth One-Eye -> Shivan Dragon; Shivan Dragon
        = me board Garth One-Eye; Shivan Dragon
        = me untapped 14
        to my main
        activate Garth One-Eye -> Black Lotus; Black Lotus
        = me board Black Lotus; Garth One-Eye; Shivan Dragon
    """,
    ),
    "what he foretells": (
        "Alaundo the Seer",
        """
        me: Alaundo the Seer
        me hand: Grizzly Bears
        me library: 8 Forest
        activate Alaundo the Seer -> Grizzly Bears
        = me exile Grizzly Bears
        to my main
        activate Alaundo the Seer -> Forest
        = me board Alaundo the Seer
        to my main
        activate Alaundo the Seer -> Forest; Grizzly Bears
        = me board Alaundo the Seer; Grizzly Bears
        = Grizzly Bears has haste
    """,
    ),
    "sewn together": (
        "Sutured Ghoul",
        """
        me hand: Sutured Ghoul
        me graveyard: Hill Giant; Serra Angel; Memnite; Shock
        cast Sutured Ghoul -> Hill Giant; Serra Angel
        = Sutured Ghoul 7/7
        = me graveyard Memnite; Shock
    """,
    ),
    "the first draw": (
        "Scion of Halaster",
        """
        me: Scion of Halaster; Hill Giant (commander)
        me hand: Divination
        me library: Shock; Opt; Memnite
        cast Divination -> Shock
        = me hand Memnite; Opt
        = me graveyard Divination; Shock
    """,
    ),
    "a lesson": (
        "Retriever Phoenix",
        """
        me: Memnite
        me hand: Arcane Subtraction
        me graveyard: Retriever Phoenix
        cast Arcane Subtraction
        = me board has Retriever Phoenix
    """,
    ),
    "ashes in hand": (
        "Firestorm Phoenix",
        """
        me: Firestorm Phoenix
        opp hand: Shock
        me hand: Shock
        cast Shock -> Firestorm Phoenix
        = me hand Firestorm Phoenix
        = opp saw Firestorm Phoenix
        = me cant cast Firestorm Phoenix
        to opp main
        to my main
        = me can cast Firestorm Phoenix
    """,
    ),
    "silver spoons": (
        "Lobelia, Defender of Bag End",
        """
        me: Memnite
        me hand: Lobelia, Defender of Bag End
        opp library: Shivan Dragon
        cast Lobelia, Defender of Bag End
        = opp unseen Shivan Dragon
        = me cant cast Shivan Dragon
        to my main
        activate Lobelia, Defender of Bag End -> mode 1
        cast Shivan Dragon
        = me board has Shivan Dragon
        = me untapped 20
    """,
    ),
    "into the collective": (
        "Borg Queen, Perfection Manifest",
        """
        me hand: Borg Queen, Perfection Manifest
        me graveyard: Memnite
        opp graveyard: Hill Giant
        cast Borg Queen, Perfection Manifest
        = Hill Giant 6/4
        = Hill Giant is Borg
        = Hill Giant isnt Giant
    """,
    ),
}


@pytest.mark.parametrize("title", GAMES)
def test_single_lines(title: str) -> None:
    name, lines = GAMES[title]
    play(lines, name)


def test_less_than_the_roll() -> None:
    """Priority Boarding: any result is more than nothing."""
    roll = new("Test Roll", "Roll a d20. You gain life equal to the result.", "Sorcery")
    play(
        f"""
      me: Priority Boarding
      me hand: {roll}
      me library: Memnite; Shock
      cast {roll}
      = me exile Memnite
      cast Memnite
      = me board has Memnite
    """,
        "Priority Boarding",
    )
