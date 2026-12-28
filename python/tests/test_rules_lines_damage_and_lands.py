"""A fourth part of what single cards say, played.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest
from test_rules_lines_combat_and_counters import play

from mtg_cards import Parser

#: Type, mana cost, power and toughness or loyalty, and text.
CARDS = {
    "Acidic Dagger": (
        "Artifact",
        "{4}",
        "",
        "{4}, {T}: Whenever target creature deals combat damage to a non-Wall creature this "
        "turn, destroy that non-Wall creature. When the targeted creature leaves the battlefield "
        "this turn, sacrifice this artifact. Activate only before blockers are declared.",
    ),
    "Arcum's Weathervane": (
        "Artifact",
        "{2}",
        "",
        "{2}, {T}: Target snow land is no longer snow.\n"
        "{2}, {T}: Target nonsnow basic land becomes snow.",
    ),
    "Autumn Willow": (
        "Legendary Creature — Avatar",
        "{4}{G}{G}",
        "4/4",
        "Shroud (This creature can't be the target of spells or abilities.)\n"
        "{G}: Until end of turn, Autumn Willow can be the target of spells and abilities "
        "controlled by target player as though it didn't have shroud.",
    ),
    "Balduvian Shaman": (
        "Creature — Human Cleric Shaman",
        "{U}",
        "1/1",
        "{T}: Change the text of target white enchantment you control that doesn't have "
        "cumulative upkeep by replacing all instances of one color word with another. (For "
        'example, you may change "black creatures can\'t attack" to "blue creatures can\'t '
        'attack.") That enchantment gains "Cumulative upkeep {1}." (At the beginning of its '
        "controller's upkeep, that player puts an age counter on it, then sacrifices it unless "
        "they pay its upkeep cost for each age counter on it.)",
    ),
    "Basalt Golem": (
        "Artifact Creature — Golem",
        "{5}",
        "2/4",
        "This creature can't be blocked by artifact creatures.\n"
        "Whenever this creature becomes blocked by a creature, that creature's controller "
        "sacrifices it at end of combat. If the player does, they create a 0/2 colorless Wall "
        "artifact creature token with defender.",
    ),
    "Blademane Baku": (
        "Creature — Spirit",
        "{1}{R}",
        "1/1",
        "Whenever you cast a Spirit or Arcane spell, you may put a ki counter on this creature.\n"
        "{1}, Remove X ki counters from this creature: For each counter removed, this creature "
        "gets +2/+0 until end of turn.",
    ),
    "Bramble Elemental": (
        "Creature — Elemental",
        "{3}{G}{G}",
        "4/4",
        "Whenever an Aura becomes attached to this creature, create two 1/1 green Saproling "
        "creature tokens.",
    ),
    "Brine Hag": (
        "Creature — Hag",
        "{2}{U}{U}",
        "2/2",
        "When this creature dies, the base power and toughness of each creature that dealt "
        "damage to it this turn become 0/2. (This effect lasts indefinitely.)",
    ),
    "Brood Keeper": (
        "Creature — Human Shaman",
        "{3}{R}",
        "2/3",
        "Whenever an Aura becomes attached to this creature, create a 2/2 red Dragon creature "
        'token with flying. It has "{R}: This creature gets +1/+0 until end of turn."',
    ),
    "Call to Arms": (
        "Enchantment",
        "{1}{W}",
        "",
        "As this enchantment enters, choose a color and an opponent.\n"
        "White creatures get +1/+1 as long as the chosen color is the most common color among "
        "nontoken permanents the chosen player controls but isn't tied for most common.\n"
        "When the chosen color isn't the most common color among nontoken permanents the chosen "
        "player controls or is tied for most common, sacrifice this enchantment.",
    ),
    "Carry Away": (
        "Enchantment — Aura",
        "{U}{U}",
        "",
        "Enchant Equipment\n"
        "When this Aura enters, unattach enchanted Equipment.\n"
        "You control enchanted Equipment.",
    ),
    "Catacomb Dragon": (
        "Creature — Dragon",
        "{4}{B}{B}",
        "4/4",
        "Flying\n"
        "Whenever this creature becomes blocked by a nonartifact, non-Dragon creature, that "
        "creature gets -X/-0 until end of turn, where X is half the creature's power, rounded "
        "down.",
    ),
    "Chaos Lord": (
        "Creature — Human",
        "{4}{R}{R}{R}",
        "7/7",
        "First strike\n"
        "At the beginning of your upkeep, target opponent gains control of this creature if the "
        "number of permanents is even.\n"
        "This creature can attack as though it had haste unless it entered this turn.",
    ),
    "Chemister's Trick": (
        "Instant",
        "{U}{R}",
        "",
        "Target creature you don't control gets -2/-0 until end of turn and attacks this turn if "
        "able.\n"
        "Overload {3}{U}{R} (You may cast this spell for its overload cost. If you do, change "
        '"target" in its text to "each.")',
    ),
    "Cinder Cloud": (
        "Instant",
        "{3}{R}{R}",
        "",
        "Destroy target creature. If a white creature dies this way, Cinder Cloud deals damage "
        "to that creature's controller equal to the creature's power.",
    ),
    "Coalborn Entity": (
        "Creature — Elemental",
        "{4}{R}",
        "4/4",
        "{2}{R}: This creature deals 1 damage to target creature token, player, or planeswalker.",
    ),
    "Code of Constraint": (
        "Instant",
        "{2}{U}",
        "",
        "Target creature gets -4/-0 until end of turn.\n"
        "Draw a card.\n"
        "Addendum — If you cast this spell during your main phase, tap that creature and it "
        "doesn't untap during its controller's next untap step.",
    ),
    "Consuming Ferocity": (
        "Enchantment — Aura",
        "{1}{R}",
        "",
        "Enchant non-Wall creature\n"
        "Enchanted creature gets +1/+0.\n"
        "At the beginning of your upkeep, put a +1/+0 counter on enchanted creature. If that "
        "creature has three or more +1/+0 counters on it, it deals damage equal to its power to "
        "its controller, then destroy that creature and it can't be regenerated.",
    ),
    "Corrosion": (
        "Enchantment",
        "{1}{B}{R}",
        "",
        "Cumulative upkeep {1} (At the beginning of your upkeep, put an age counter on this "
        "permanent, then sacrifice it unless you pay its upkeep cost for each age counter on "
        "it.)\n"
        "At the beginning of your upkeep, put a rust counter on each artifact target opponent "
        "controls. Then destroy each artifact with mana value less than or equal to the number "
        "of rust counters on it. Artifacts destroyed this way can't be regenerated.\n"
        "When this enchantment leaves the battlefield, remove all rust counters from all "
        "permanents.",
    ),
    "Cosmic Horror": (
        "Creature — Horror",
        "{3}{B}{B}{B}",
        "7/7",
        "First strike\n"
        "At the beginning of your upkeep, destroy this creature unless you pay {3}{B}{B}{B}. If "
        "this creature is destroyed this way, it deals 7 damage to you.",
    ),
    "Creepy Puppeteer": (
        "Creature — Human Rogue",
        "{3}{R}",
        "4/3",
        "Haste\n"
        "Whenever this creature attacks, if you attacked with exactly one other creature this "
        "combat, you may have that creature's base power and toughness become 4/3 until end of "
        "turn.",
    ),
    "Cyclone": (
        "Enchantment",
        "{2}{G}{G}",
        "",
        "At the beginning of your upkeep, put a wind counter on this enchantment, then sacrifice "
        "this enchantment unless you pay {G} for each wind counter on it. If you pay, this "
        "enchantment deals damage equal to the number of wind counters on it to each creature "
        "and each player.",
    ),
    "Dead Ringers": (
        "Sorcery",
        "{4}{B}",
        "",
        "Destroy two target nonblack creatures unless either one is a color the other isn't. "
        "They can't be regenerated.",
    ),
    "Demonic Hordes": (
        "Creature — Demon",
        "{3}{B}{B}{B}",
        "5/5",
        "{T}: Destroy target land.\n"
        "At the beginning of your upkeep, unless you pay {B}{B}{B}, tap this creature and "
        "sacrifice a land of an opponent's choice.",
    ),
    "Doorman": (
        "Legendary Creature — Mutant Hero",
        "{1}{G}",
        "2/3",
        "{T}: Until end of turn, target creature can't be blocked by creatures with power 2 or "
        "less and/or Walls.",
    ),
    "Dracoplasm": (
        "Creature — Shapeshifter",
        "{U}{R}",
        "0/0",
        "Flying\n"
        "As this creature enters, sacrifice any number of creatures. This creature's power "
        "becomes the total power of those creatures and its toughness becomes their total "
        "toughness.\n"
        "{R}: This creature gets +1/+0 until end of turn.",
    ),
    "Escaped Shapeshifter": (
        "Creature — Shapeshifter",
        "{3}{U}{U}",
        "3/4",
        "As long as an opponent controls a creature with flying not named Escaped Shapeshifter, "
        "this creature has flying. The same is true for first strike, trample, and protection "
        "from any color.",
    ),
    "Even the Odds": (
        "Instant",
        "{2}{W}",
        "",
        "Cast this spell only if you control fewer creatures than each opponent.\n"
        "Create three 1/1 white Soldier creature tokens.",
    ),
    "Excavator": (
        "Artifact",
        "{2}",
        "",
        "{T}, Sacrifice a basic land: Target creature gains landwalk of each of the land types "
        "of the sacrificed land until end of turn. (It can't be blocked as long as defending "
        "player controls a land of any of those types.)",
    ),
    "Farrel's Mantle": (
        "Enchantment — Aura",
        "{2}{W}",
        "",
        "Enchant creature\n"
        "Whenever enchanted creature attacks and isn't blocked, its controller may have it deal "
        "damage equal to its power plus 2 to another target creature. If that player does, the "
        "attacking creature assigns no combat damage this turn.",
    ),
    "Feint": (
        "Instant",
        "{R}",
        "",
        "Tap all creatures blocking target attacking creature. Prevent all combat damage that "
        "would be dealt this turn by that creature and each creature blocking it.",
    ),
    "Flash Conscription": (
        "Instant",
        "{5}{R}",
        "",
        "Untap target creature and gain control of it until end of turn. That creature gains "
        "haste until end of turn. If {W} was spent to cast this spell, the creature gains "
        '"Whenever this creature deals combat damage, you gain that much life" until end of turn.',
    ),
    "Forsworn Paladin": (
        "Creature — Human Knight",
        "{B}",
        "1/1",
        "Menace\n"
        "{1}{B}, {T}, Pay 1 life: Create a Treasure token.\n"
        "{2}{B}: Target creature gets +2/+0 until end of turn. If mana from a Treasure was spent "
        "to activate this ability, that creature also gains deathtouch until end of turn.",
    ),
    "Freyalise's Winds": (
        "Enchantment",
        "{2}{G}{G}",
        "",
        "Whenever a permanent becomes tapped, put a wind counter on it.\n"
        "If a permanent with a wind counter on it would untap during its controller's untap "
        "step, remove all wind counters from it instead.",
    ),
    "Gaea's Liege": (
        "Creature — Avatar",
        "{3}{G}{G}{G}",
        "*/*",
        "As long as Gaea's Liege isn't attacking, its power and toughness are each equal to the "
        "number of Forests you control. As long as Gaea's Liege is attacking, its power and "
        "toughness are each equal to the number of Forests defending player controls.\n"
        "{T}: Target land becomes a Forest until this creature leaves the battlefield.",
    ),
    "Gargantuan Gorilla": (
        "Creature — Ape",
        "{4}{G}{G}{G}",
        "7/7",
        "At the beginning of your upkeep, you may sacrifice a Forest. If you sacrifice a snow "
        "Forest this way, this creature gains trample until end of turn. If you don't sacrifice "
        "a Forest, sacrifice this creature and it deals 7 damage to you.\n"
        "{T}: This creature deals damage equal to its power to another target creature. That "
        "creature deals damage equal to its power to this creature.",
    ),
    "Giant Albatross": (
        "Creature — Bird",
        "{1}{U}",
        "1/1",
        "Flying\n"
        "When this creature dies, you may pay {1}{U}. If you do, for each creature that dealt "
        "damage to this creature this turn, destroy that creature unless its controller pays 2 "
        "life. A creature destroyed this way can't be regenerated.",
    ),
    "Graceful Antelope": (
        "Creature — Antelope",
        "{2}{W}{W}",
        "1/4",
        "Plainswalk (This creature can't be blocked as long as defending player controls a "
        "Plains.)\n"
        "Whenever this creature deals combat damage to a player, you may have target land become "
        "a Plains until this creature leaves the battlefield.",
    ),
    "Hellfire": (
        "Sorcery",
        "{2}{B}{B}{B}",
        "",
        "Destroy all nonblack creatures. Hellfire deals X plus 3 damage to you, where X is the "
        "number of creatures that died this way.",
    ),
    "Impelled Giant": (
        "Creature — Giant Warrior",
        "{4}{R}{R}",
        "3/3",
        "Trample\n"
        "Tap an untapped red creature you control other than this creature: This creature gets "
        "+X/+0 until end of turn, where X is the power of the creature tapped this way.",
    ),
    "Inferno Trap": (
        "Instant — Trap",
        "{3}{R}",
        "",
        "If you've been dealt damage by two or more creatures this turn, you may pay {R} rather "
        "than pay this spell's mana cost.\n"
        "Inferno Trap deals 4 damage to target creature.",
    ),
    "Jabari's Influence": (
        "Instant",
        "{3}{W}{W}",
        "",
        "Cast this spell only after combat.\n"
        "Gain control of target nonartifact, nonblack creature that attacked you this turn and "
        "put a -1/-0 counter on it.",
    ),
    "Jetmir's Fixer": (
        "Creature — Cat Warrior",
        "{R}{G}",
        "2/2",
        "{R}{G}: This creature gets +1/+1 until end of turn. If mana from a Treasure was spent "
        "to activate this ability, put a +1/+1 counter on this creature instead.",
    ),
    "Joint Assault": (
        "Instant",
        "{G}",
        "",
        "Target creature gets +2/+2 until end of turn. If it's paired with a creature, that "
        "creature also gets +2/+2 until end of turn.",
    ),
    "Keeper of the Beasts": (
        "Creature — Human Wizard",
        "{G}{G}",
        "1/2",
        "{G}, {T}: Choose target opponent who controls more creatures than you do as you "
        "activate this ability. Create a 2/2 green Beast creature token.",
    ),
    "Keeper of the Flame": (
        "Creature — Human Wizard",
        "{R}{R}",
        "1/2",
        "{R}, {T}: Choose target opponent who has more life than you do as you activate this "
        "ability. This creature deals 2 damage to that player.",
    ),
    "Keeper of the Light": (
        "Creature — Human Wizard",
        "{W}{W}",
        "1/2",
        "{W}, {T}: Choose target opponent who has more life than you do as you activate this "
        "ability. You gain 3 life.",
    ),
    "Keeper of the Mind": (
        "Creature — Human Wizard",
        "{U}{U}",
        "1/2",
        "{U}, {T}: Choose target opponent who has at least two more cards in hand than you do as "
        "you activate this ability. Draw a card.",
    ),
    "Keldon Battlewagon": (
        "Artifact Creature — Juggernaut",
        "{5}",
        "0/3",
        "Trample\n"
        "This creature can't block.\n"
        "When this creature attacks, sacrifice it at end of combat.\n"
        "Tap an untapped creature you control: This creature gets +X/+0 until end of turn, where "
        "X is the power of the creature tapped this way.",
    ),
    "Knight of the Mists": (
        "Creature — Human Knight",
        "{2}{U}",
        "2/2",
        "Flanking (Whenever a creature without flanking blocks this creature, the blocking "
        "creature gets -1/-1 until end of turn.)\n"
        "When this creature enters, you may pay {U}. If you don't, destroy target Knight and it "
        "can't be regenerated.",
    ),
    "Kudzu": (
        "Enchantment — Aura",
        "{1}{G}{G}",
        "",
        "Enchant land\n"
        "When enchanted land becomes tapped, destroy it. That land's controller may attach this "
        "Aura to a land of their choice.",
    ),
    "Ley Line": (
        "Enchantment",
        "{3}{G}",
        "",
        "At the beginning of each player's upkeep, that player may put a +1/+1 counter on target "
        "creature of their choice.",
    ),
    "Marsh Casualties": (
        "Sorcery",
        "{B}{B}",
        "",
        "Kicker {3} (You may pay an additional {3} as you cast this spell.)\n"
        "Creatures target player controls get -1/-1 until end of turn. If this spell was kicked, "
        "those creatures get -2/-2 until end of turn instead.",
    ),
    "Mind Whip": (
        "Enchantment — Aura",
        "{2}{B}{B}",
        "",
        "Enchant creature\n"
        "At the beginning of the upkeep of enchanted creature's controller, that player may pay "
        "{3}. If they don't, this Aura deals 2 damage to that player and you tap that creature.",
    ),
    "Monsoon": (
        "Enchantment",
        "{2}{R}{G}",
        "",
        "At the beginning of each player's end step, tap all untapped Islands that player "
        "controls and this enchantment deals X damage to the player, where X is the number of "
        "Islands tapped this way.",
    ),
    "Opal Titan": (
        "Enchantment",
        "{2}{W}{W}",
        "",
        "When an opponent casts a creature spell, if this permanent is an enchantment, it "
        "becomes a 4/4 Giant creature with protection from each of that spell's colors.",
    ),
    "Orcish Farmer": (
        "Creature — Orc",
        "{1}{R}{R}",
        "2/2",
        "{T}: Target land becomes a Swamp until its controller's next untap step.",
    ),
    "Paragon of Modernity": (
        "Artifact Creature — Angel Warrior",
        "{4}",
        "2/2",
        "Flying\n"
        "{3}: This creature gets +1/+1 until end of turn. If exactly three colors of mana were "
        "spent to activate this ability, put a +1/+1 counter on it instead.",
    ),
    "Phantasmal Mount": (
        "Creature — Illusion Horse",
        "{1}{U}",
        "1/1",
        "Flying\n"
        "{T}: Target creature you control with toughness 2 or less gets +1/+1 and gains flying "
        "until end of turn. When this creature leaves the battlefield this turn, sacrifice that "
        "creature. When the creature leaves the battlefield this turn, sacrifice this creature.",
    ),
    "Premature Burial": (
        "Sorcery",
        "{1}{B}",
        "",
        "Destroy target nonblack creature that entered since your last turn ended.",
    ),
    "Primitive Justice": (
        "Sorcery",
        "{1}{R}",
        "",
        "As an additional cost to cast this spell, you may pay {1}{R} and/or {1}{G} any number "
        "of times.\n"
        "Destroy target artifact. For each additional {1}{R} you paid, destroy another target "
        "artifact. For each additional {1}{G} you paid, destroy another target artifact, and you "
        "gain 1 life.",
    ),
    "Primordial Ooze": (
        "Creature — Ooze",
        "{R}",
        "1/1",
        "This creature attacks each combat if able.\n"
        "At the beginning of your upkeep, put a +1/+1 counter on this creature. Then you may pay "
        "{X}, where X is the number of +1/+1 counters on it. If you don't, tap this creature and "
        "it deals X damage to you.",
    ),
    "Pygmy Hippo": (
        "Creature — Hippo",
        "{G}{U}",
        "2/2",
        "Whenever this creature attacks and isn't blocked, you may have defending player "
        "activate a mana ability of each land they control and lose all unspent mana. If you do, "
        "this creature assigns no combat damage this turn and at the beginning of your next main "
        "phase this turn, you add an amount of {C} equal to the amount of mana that player lost "
        "this way.",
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
    "Rapid Fire": (
        "Instant",
        "{3}{W}",
        "",
        "Cast this spell only before blockers are declared.\n"
        "Target creature gains first strike until end of turn. If it doesn't have rampage, that "
        "creature gains rampage 2 until end of turn. (Whenever the creature becomes blocked, it "
        "gets +2/+2 until end of turn for each creature blocking it beyond the first.)",
    ),
    "Reign of Terror": (
        "Sorcery",
        "{3}{B}{B}",
        "",
        "Destroy all green creatures or all white creatures. They can't be regenerated. You lose "
        "2 life for each creature that died this way.",
    ),
    "Rhystic Circle": (
        "Enchantment",
        "{2}{W}{W}",
        "",
        "{1}: Any player may pay {1}. If no one does, the next time a source of your choice "
        "would deal damage to you this turn, prevent that damage.",
    ),
    "Rhystic Lightning": (
        "Instant",
        "{2}{R}",
        "",
        "Rhystic Lightning deals 4 damage to any target unless that permanent's controller or "
        "that player pays {2}. If they do, Rhystic Lightning deals 2 damage to the permanent or "
        "player.",
    ),
    "Riptide Chronologist": (
        "Creature — Human Wizard",
        "{3}{U}{U}",
        "1/3",
        "{U}, Sacrifice this creature: Untap all creatures of the creature type of your choice.",
    ),
    "Rogue Skycaptain": (
        "Creature — Human Rogue Mercenary",
        "{2}{R}",
        "3/4",
        "Flying\n"
        "At the beginning of your upkeep, put a wage counter on this creature. You may pay {2} "
        "for each wage counter on it. If you don't, remove all wage counters from this creature "
        "and an opponent gains control of it.",
    ),
    "Rumbling Ruin": (
        "Creature — Elemental",
        "{5}{R}",
        "6/6",
        "When this creature enters, count the number of +1/+1 counters on creatures you control. "
        "Creatures your opponents control with power less than or equal to that number can't "
        "block this turn.",
    ),
    "Shambling Swarm": (
        "Creature — Horror",
        "{1}{B}{B}{B}",
        "3/3",
        "When this creature dies, distribute three -1/-1 counters among one, two, or three "
        "target creatures. For each -1/-1 counter you put on a creature this way, remove a -1/-1 "
        "counter from that creature at the beginning of the next end step.",
    ),
    "Sideswipe": (
        "Instant",
        "{1}{R}",
        "",
        "You may change any targets of target Arcane spell.",
    ),
    "Skulking Killer": (
        "Creature — Vampire Assassin",
        "{3}{B}",
        "4/2",
        "When this creature enters, target creature an opponent controls gets -2/-2 until end of "
        "turn if that opponent controls no other creatures.",
    ),
    "Spike Tiller": (
        "Creature — Spike",
        "{3}{G}{G}",
        "0/0",
        "This creature enters with three +1/+1 counters on it.\n"
        "{2}, Remove a +1/+1 counter from this creature: Put a +1/+1 counter on target creature.\n"
        "{2}, Remove a +1/+1 counter from this creature: Target land becomes a 2/2 creature "
        "that's still a land. Put a +1/+1 counter on it.",
    ),
    "Splintering Wind": (
        "Enchantment",
        "{2}{G}{G}",
        "",
        "{2}{G}: This enchantment deals 1 damage to target creature. Create a 1/1 green Splinter "
        'creature token. It has flying and "Cumulative upkeep {G}." When it leaves the '
        "battlefield, it deals 1 damage to you and each creature you control. (At the beginning "
        "of its controller's upkeep, that player puts an age counter on it, then sacrifices it "
        "unless they pay its upkeep cost for each age counter on it.)",
    ),
    "Steam Vines": (
        "Enchantment — Aura",
        "{1}{R}{R}",
        "",
        "Enchant land\n"
        "When enchanted land becomes tapped, destroy it and this Aura deals 1 damage to that "
        "land's controller. That player attaches this Aura to a land of their choice.",
    ),
    "Sworn Defender": (
        "Creature — Human Knight",
        "{2}{W}{W}",
        "1/3",
        "{1}: This creature's power becomes the toughness of target creature blocking or being "
        "blocked by this creature minus 1 until end of turn, and its toughness becomes 1 plus "
        "the power of that creature until end of turn.",
    ),
    "Taste of Paradise": (
        "Sorcery",
        "{3}{G}",
        "",
        "As an additional cost to cast this spell, you may pay {1}{G} any number of times.\n"
        "You gain 3 life plus an additional 3 life for each additional {1}{G} you paid.",
    ),
    "Taunt": (
        "Sorcery",
        "{U}",
        "",
        "During target player's next turn, creatures that player controls attack you if able.",
    ),
    "Tidal Flats": (
        "Enchantment",
        "{U}",
        "",
        "{U}{U}: For each attacking creature without flying, its controller may pay {1}. If that "
        "player doesn't, creatures you control blocking that creature gain first strike until "
        "end of turn.",
    ),
    "Touch of the Eternal": (
        "Enchantment",
        "{5}{W}{W}",
        "",
        "At the beginning of your upkeep, count the number of permanents you control. Your life "
        "total becomes that number.",
    ),
    "Veiled Sentry": (
        "Enchantment",
        "{U}",
        "",
        "When an opponent casts a spell, if this permanent is an enchantment, it becomes an "
        "Illusion creature with power and toughness each equal to that spell's mana value.",
    ),
    "Veteran's Voice": (
        "Enchantment — Aura",
        "{R}",
        "",
        "Enchant creature you control\n"
        "Tap enchanted creature: Target creature other than the creature tapped this way gets "
        "+2/+1 until end of turn. Activate only if enchanted creature is untapped.",
    ),
    "Virtual Assistant": (
        "Artifact Creature — Illusion Advisor",
        "{1}{U}",
        "3/3",
        "Defender\n"
        "Whenever you cast a spell using teamwork, create a 1/1 colorless Robot Hero artifact "
        "creature token with flying.",
    ),
    "Wellspring": (
        "Enchantment — Aura",
        "{1}{G}{W}",
        "",
        "Enchant land\n"
        "When this Aura enters, gain control of enchanted land until end of turn.\n"
        "At the beginning of your upkeep, untap enchanted land. You gain control of that land "
        "until end of turn.",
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
    "Worms of the Earth": (
        "Enchantment",
        "{2}{B}{B}{B}",
        "",
        "Players can't play lands.\n"
        "Lands can't enter the battlefield.\n"
        "At the beginning of each upkeep, any player may sacrifice two lands of their choice or "
        "have this enchantment deal 5 damage to that player. If a player does either, destroy "
        "this enchantment.",
    ),
}

GAMES = {
    "Virtual Assistant": """
        me: Virtual Assistant; Hill Giant
        opp: Serra Angel
        me hand: Quantum Reduction; Shock
        cast Shock -> opp
        = me count Robot 0
        cast Quantum Reduction -> kicked 2; Serra Angel; Hill Giant
        = me count Robot 1
    """,
    "Primitive Justice": """
        me hand: Primitive Justice
        me lands: 6 Mountain; 6 Forest
        opp: Sol Ring; Memnite; Bonesplitter; Ornithopter; Hill Giant
        cast Primitive Justice -> kicked 1; kicked 2; kicked 2; Sol Ring; Memnite; Bonesplitter; Ornithopter
        = opp board Hill Giant
        = me life 22
    """,
    "Primitive Justice alone": """
        me hand: Primitive Justice
        opp: Sol Ring; Memnite
        cast Primitive Justice -> Sol Ring
        = opp board Memnite
        = me life 20
    """,
    "Arcum's Weathervane": """
        me: Arcum's Weathervane; Snow-Covered Swamp; Withering Wisps; Hill Giant
        = me can activate Withering Wisps
        activate Arcum's Weathervane -> Snow-Covered Swamp
        = me cant activate Withering Wisps
        = Snow-Covered Swamp isnt snow
    """,
    "Basalt Golem": """
        me: Basalt Golem
        opp: Hill Giant; Memnite
        attack Basalt Golem | Hill Giant blocks Basalt Golem
        = opp board Memnite; Wall
        = Wall 0/2
        = Wall has defender
        = Wall is artifact
    """,
    "Blademane Baku": """
        me: Blademane Baku (ki 3)
        activate Blademane Baku -> 2
        = Blademane Baku 5/1
        = Blademane Baku ki 1
    """,
    "Brood Keeper": """
        me: Brood Keeper
        me hand: Holy Strength
        cast Holy Strength -> Brood Keeper
        = Dragon 2/2
        = Dragon has flying
        activate Dragon
        = Dragon 3/2
    """,
    "Bramble Elemental": """
        me: Bramble Elemental; Hill Giant
        me hand: 2 Holy Strength
        cast Holy Strength -> Hill Giant
        = me count Saproling 0
        cast Holy Strength -> Bramble Elemental
        = me count Saproling 2
    """,
    "Carry Away": """
        me: Memnite
        opp: Craw Wurm; Bonesplitter (on Craw Wurm)
        me hand: Carry Away
        cast Carry Away -> Bonesplitter
        = Craw Wurm 6/4
        = me board Bonesplitter; Carry Away; Memnite
        activate Bonesplitter -> Memnite
        = Memnite 3/1
    """,
    "Catacomb Dragon": """
        me: Catacomb Dragon
        opp: Wind Drake; Cloud Elemental
        attack Catacomb Dragon | Wind Drake blocks Catacomb Dragon
        = Catacomb Dragon damage 1
        = opp graveyard Wind Drake
    """,
    "Chaos Lord, even": """
        me: Chaos Lord; Hill Giant
        start: my upkeep
        to my main
        = opp board Chaos Lord
        = me board Hill Giant
        to opp main
        = me board Chaos Lord; Hill Giant
    """,
    "Chaos Lord, odd": """
        me: Chaos Lord
        start: my upkeep
        to my main
        = me board Chaos Lord
    """,
    "Chaos Lord as it enters": """
        me hand: Chaos Lord
        cast Chaos Lord
        = me cant attack Chaos Lord
    """,
    "Chemister's Trick": """
        me hand: Chemister's Trick
        opp: Hill Giant; Craw Wurm
        start: opp main
        cast Chemister's Trick -> alt 3
        = Hill Giant 1/3
        = Craw Wurm 4/4
        to my main
        = me life 15
    """,
    "Cinder Cloud": """
        me hand: 2 Cinder Cloud
        me lands: 10 Mountain
        opp: Serra Angel; Hill Giant
        cast Cinder Cloud -> Serra Angel
        = opp life 16
        cast Cinder Cloud -> Hill Giant
        = opp life 16
        = opp board none
    """,
    "Code of Constraint": """
        me hand: Code of Constraint
        opp: Craw Wurm
        cast Code of Constraint -> Craw Wurm
        = Craw Wurm 2/4
        = Craw Wurm tapped
        = me hand Wastes
        to opp main
        = Craw Wurm tapped
        = Craw Wurm 6/4
    """,
    "Code of Constraint in another's turn": """
        me hand: Code of Constraint
        opp: Craw Wurm
        start: opp main
        cast Code of Constraint -> Craw Wurm
        = Craw Wurm 2/4
        = Craw Wurm untapped
        = me hand Wastes
    """,
    "Coalborn Entity": """
        me: Coalborn Entity
        opp: Hill Giant
        me hand: Raise the Alarm
        cast Raise the Alarm
        = activate Coalborn Entity targets Soldier; Soldier; me; opp
        activate Coalborn Entity -> opp
        = opp life 19
    """,
    "Consuming Ferocity": """
        me: Craw Wurm; Consuming Ferocity (on Craw Wurm)
        = Craw Wurm 7/4
        to my upkeep
        to my main
        = Craw Wurm 8/4
        to opp main
        to my main
        = Craw Wurm 9/4
        to opp main
        to my main
        = me board none
        = me life 10
    """,
    "Corrosion": """
        me: Corrosion
        opp: Memnite; Sol Ring; Rod of Ruin; Hill Giant
        start: my upkeep
        to my main
        = opp board Hill Giant; Rod of Ruin
        = Rod of Ruin rust 1
        to opp main
        to my upkeep -> no
        to my main
        = me graveyard Corrosion
        = Rod of Ruin rust 0
    """,
    "Cosmic Horror": """
        me: Cosmic Horror
        me lands: 6 Swamp
        start: my upkeep
        to my main
        = me board Cosmic Horror
        = me untapped 0
        = me life 20
    """,
    "Cosmic Horror without mana": """
        me: Cosmic Horror
        me lands: 5 Swamp
        start: my upkeep
        to my main
        = me board none
        = me life 13
    """,
    "Creepy Puppeteer": """
        me: Creepy Puppeteer; Memnite; Craw Wurm
        attack Creepy Puppeteer; Memnite
        = opp life 12
        = Memnite 4/3
    """,
    "Creepy Puppeteer with two": """
        me: Creepy Puppeteer; Memnite; Craw Wurm
        attack Creepy Puppeteer; Memnite; Craw Wurm
        = opp life 9
        = Memnite 1/1
    """,
    "Cyclone": """
        me: Cyclone (wind 1); Hill Giant
        opp: Memnite; Craw Wurm
        me lands: 2 Forest
        start: my upkeep
        to my main
        = me life 18
        = opp life 18
        = Hill Giant damage 2
        = opp board Craw Wurm
        to opp main
        to my main
        = me board Hill Giant
        = me life 18
    """,
    "Dead Ringers": """
        me hand: 2 Dead Ringers
        me lands: 10 Swamp
        opp: Hill Giant; Goblin Piker; Craw Wurm
        cast Dead Ringers -> Hill Giant; Craw Wurm
        = opp board Craw Wurm; Goblin Piker; Hill Giant
        cast Dead Ringers -> Hill Giant; Goblin Piker
        = opp board Craw Wurm
    """,
    "Dead Ringers without colors": """
        me hand: Dead Ringers
        opp: Memnite; Ornithopter; Murderous Redcap
        = cast Dead Ringers targets Memnite; Ornithopter
        cast Dead Ringers
        = opp board Murderous Redcap
    """,
    "Demonic Hordes": """
        me: Demonic Hordes; Maze of Ith
        me lands: 3 Mountain
        start: my upkeep
        to my main -> opp; Maze of Ith
        = me board Demonic Hordes
        = Demonic Hordes tapped
        = me graveyard Maze of Ith
        = me untapped 3
    """,
    "Doorman": """
        me: Doorman; Hill Giant
        opp: Memnite; Wall of Stone; Craw Wurm
        activate Doorman -> Hill Giant
        attack Hill Giant | Memnite cant block Hill Giant
        = opp life 17
    """,
    "Doorman and a Wall": """
        me: Doorman; Hill Giant
        opp: Wall of Stone; Craw Wurm
        activate Doorman -> Hill Giant
        attack Hill Giant | Wall of Stone cant block Hill Giant
        = opp life 17
    """,
    "Doorman and something strong": """
        me: Doorman; Hill Giant
        opp: Wall of Stone; Craw Wurm
        activate Doorman -> Hill Giant
        attack Hill Giant | Craw Wurm blocks Hill Giant
        = me graveyard Hill Giant
    """,
    "Dracoplasm": """
        me: Hill Giant; Memnite; Craw Wurm
        me hand: Dracoplasm
        cast Dracoplasm -> Hill Giant; Craw Wurm
        = me board Dracoplasm; Memnite
        = Dracoplasm 9/7
        = Dracoplasm has flying
        activate Dracoplasm
        = Dracoplasm 10/7
    """,
    "Dracoplasm alone": """
        me: Hill Giant
        me hand: Dracoplasm
        cast Dracoplasm
        = me board Hill Giant
        = me graveyard Dracoplasm
    """,
    "Marsh Casualties": """
        me hand: Marsh Casualties
        opp: Craw Wurm; Hill Giant; Grizzly Bears
        me: Memnite
        cast Marsh Casualties -> kicked 2; opp
        = Craw Wurm 4/2
        = Hill Giant 1/1
        = opp graveyard Grizzly Bears
        = Memnite 1/1
    """,
    "Escaped Shapeshifter": """
        me: Escaped Shapeshifter; Serra Angel
        opp: Black Knight
        = Escaped Shapeshifter has first strike
        = Escaped Shapeshifter lacks flying
        = Escaped Shapeshifter lacks trample
    """,
    "Even the Odds": """
        me: Memnite
        opp: Hill Giant; Craw Wurm
        me hand: 2 Even the Odds
        cast Even the Odds
        = me count Soldier 3
        = me cant cast Even the Odds
    """,
    "Excavator": """
        me: Excavator; Hill Giant
        me lands: 2 Island
        opp: Craw Wurm
        opp lands: Island
        activate Excavator -> Hill Giant
        attack Hill Giant | Craw Wurm cant block Hill Giant
        = opp life 17
    """,
    "Farrel's Mantle": """
        me: Hill Giant; Farrel's Mantle (on Hill Giant)
        opp: Craw Wurm
        attack Hill Giant -> Craw Wurm; yes
        = opp graveyard Craw Wurm
        = opp life 20
    """,
    "Farrel's Mantle unused": """
        me: Hill Giant; Farrel's Mantle (on Hill Giant)
        opp: Craw Wurm
        attack Hill Giant -> Craw Wurm; no
        = opp board Craw Wurm
        = opp life 17
    """,
    "Feint": """
        me: Hill Giant; Lure (on Hill Giant)
        opp: Craw Wurm; Grizzly Bears
        opp hand: Feint
        attack Hill Giant ...
        to blocks
        opp cast Feint -> Hill Giant
        = Craw Wurm tapped
        = Grizzly Bears tapped
        to main2
        = Hill Giant damage 0
        = Craw Wurm damage 0
        = Grizzly Bears damage 0
    """,
    "Flash Conscription": """
        opp: Craw Wurm (tapped)
        me hand: Flash Conscription
        me lands: 5 Mountain; Plains
        cast Flash Conscription -> Craw Wurm
        attack Craw Wurm
        = opp life 14
        = me life 26
        to opp main
        = opp board Craw Wurm
    """,
    "Flash Conscription without white": """
        opp: Craw Wurm (tapped)
        me hand: Flash Conscription
        me lands: 6 Mountain
        cast Flash Conscription -> Craw Wurm
        attack Craw Wurm
        = opp life 14
        = me life 20
    """,
    "Forsworn Paladin": """
        me: Forsworn Paladin
        me lands: 2 Swamp
        = me can activate Forsworn Paladin
    """,
    "Forsworn Paladin and a Treasure": """
        me: Forsworn Paladin
        me lands: 4 Swamp
        activate Forsworn Paladin
        = me board Forsworn Paladin; Treasure
        = me life 19
        activate Forsworn Paladin -> Forsworn Paladin
        = Forsworn Paladin 3/1
        = Forsworn Paladin has deathtouch
        = me board Forsworn Paladin
    """,
    "Forsworn Paladin with lands only": """
        me: Forsworn Paladin
        me lands: 5 Swamp
        activate Forsworn Paladin #2 -> Forsworn Paladin
        = Forsworn Paladin 3/1
        = Forsworn Paladin lacks deathtouch
    """,
    "Jetmir's Fixer": """
        me: Jetmir's Fixer
        activate Jetmir's Fixer
        = Jetmir's Fixer 3/3
        = Jetmir's Fixer +1/+1 0
    """,
    "Jetmir's Fixer and a Treasure": """
        me: Jetmir's Fixer; Forsworn Paladin
        me lands: 2 Swamp; 2 Forest
        activate Forsworn Paladin
        activate Jetmir's Fixer -> red
        = Jetmir's Fixer 3/3
        = Jetmir's Fixer +1/+1 1
    """,
    "Paragon of Modernity": """
        me: Paragon of Modernity
        me lands: Island; Swamp; Mountain
        activate Paragon of Modernity
        = Paragon of Modernity +1/+1 1
    """,
    "Paragon of Modernity with two colors": """
        me: Paragon of Modernity
        me lands: Island; Swamp; Swamp
        activate Paragon of Modernity
        = Paragon of Modernity +1/+1 0
        = Paragon of Modernity 3/3
    """,
    "Freyalise's Winds": """
        me: Freyalise's Winds; Hill Giant
        attack Hill Giant
        = Hill Giant wind 1
        to opp main
        to my main
        = Hill Giant tapped
        = Hill Giant wind 0
        to opp main
        to my main
        = Hill Giant untapped
    """,
    "Gaea's Liege": """
        me: Gaea's Liege
        me lands: 5 Forest
        opp lands: 2 Forest; 2 Swamp
        = Gaea's Liege 5/5
        activate Gaea's Liege -> Swamp
        = Gaea's Liege 5/5
        to my main
        attack Gaea's Liege
        = opp life 17
    """,
    "Graceful Antelope": """
        me: Graceful Antelope
        opp lands: Swamp
        opp hand: Murder
        attack Graceful Antelope -> Swamp
        = opp life 19
        = Swamp is Plains
        = Swamp isnt Swamp
    """,
    "Gargantuan Gorilla": """
        me: Gargantuan Gorilla; Snow-Covered Forest
        start: my upkeep
        to my main -> yes; Snow-Covered Forest
        = Gargantuan Gorilla has trample
        = me life 20
        = me graveyard Snow-Covered Forest
    """,
    "Gargantuan Gorilla without a Forest": """
        me: Gargantuan Gorilla
        me lands: Swamp
        start: my upkeep
        to my main
        = me life 13
        = me graveyard Gargantuan Gorilla
    """,
    "Gargantuan Gorilla fights": """
        me: Gargantuan Gorilla
        opp: Craw Wurm
        activate Gargantuan Gorilla -> Craw Wurm
        = opp graveyard Craw Wurm
        = Gargantuan Gorilla damage 6
    """,
    "Giant Albatross": """
        me: Giant Albatross
        opp: Cloud Elemental; Wind Drake
        start: opp main
        opp attack Cloud Elemental | Giant Albatross blocks Cloud Elemental
        = me graveyard Giant Albatross
        = opp life 18
        = me untapped 18
    """,
    "Giant Albatross unless": """
        me: Giant Albatross
        opp: Cloud Elemental; Wind Drake
        start: opp main
        opp attack Cloud Elemental | Giant Albatross blocks Cloud Elemental -> yes; no
        = opp board Wind Drake
        = opp life 20
    """,
    "Brine Hag": """
        me: Brine Hag
        opp: Black Knight; Hill Giant
        start: opp main
        opp attack Black Knight | Brine Hag blocks Black Knight
        = me graveyard Brine Hag
        = opp board Black Knight; Hill Giant
        = Black Knight 0/2
    """,
    "Hellfire": """
        me: Memnite; Black Knight
        opp: Hill Giant; Craw Wurm; Darksteel Myr
        me hand: Hellfire
        cast Hellfire
        = me board Black Knight
        = opp board Darksteel Myr
        = me life 14
    """,
    "Hellfire and Rest in Peace": """
        me: Memnite; Rest in Peace
        opp: Hill Giant
        me hand: Hellfire
        cast Hellfire
        = me life 17
        = opp exile Hill Giant
    """,
    "Reign of Terror": """
        me hand: Reign of Terror
        opp: Craw Wurm; Grizzly Bears; Serra Angel; Drudge Skeletons
        cast Reign of Terror -> green
        = opp board Drudge Skeletons; Serra Angel
        = me life 16
    """,
    "Impelled Giant": """
        me: Impelled Giant; Hill Giant; Craw Wurm
        activate Impelled Giant
        = Impelled Giant 6/3
        = Hill Giant tapped
        = me cant activate Impelled Giant
    """,
    "Keldon Battlewagon": """
        me: Keldon Battlewagon; Craw Wurm
        attack Keldon Battlewagon ...
        activate Keldon Battlewagon
        = Keldon Battlewagon 6/3
        to main2
        = opp life 14
        = me board Craw Wurm
        = Craw Wurm tapped
    """,
    "Inferno Trap": """
        me: Serra Angel
        me hand: Inferno Trap
        me lands: Mountain
        opp: Hill Giant; Memnite; Craw Wurm
        start: opp main
        = me cant cast Inferno Trap
        opp attack Hill Giant; Memnite
        = me life 16
        cast Inferno Trap -> Craw Wurm
        = opp graveyard Craw Wurm
    """,
    "Inferno Trap after one creature": """
        me hand: Inferno Trap
        me lands: Mountain
        opp: Hill Giant; Memnite; Craw Wurm
        start: opp main
        opp attack Hill Giant
        = me life 17
        = me cant cast Inferno Trap
    """,
    "Jabari's Influence": """
        me hand: Jabari's Influence
        opp: Hill Giant; Craw Wurm
        start: opp main
        = me cant cast Jabari's Influence
        opp attack Hill Giant
        = cast Jabari's Influence targets Hill Giant
        cast Jabari's Influence
        = me board Hill Giant
        = Hill Giant 2/3
    """,
    "Joint Assault": """
        me: Hill Giant
        me hand: Wingcrafter; 2 Joint Assault
        cast Joint Assault -> Hill Giant
        = Hill Giant 5/5
        cast Wingcrafter -> Hill Giant
        cast Joint Assault -> Hill Giant
        = Hill Giant 7/7
        = Wingcrafter 3/3
    """,
    "Keeper of the Beasts": """
        me: Keeper of the Beasts; Memnite
        opp: Hill Giant; Craw Wurm; Grizzly Bears
        activate Keeper of the Beasts
        = Beast 2/2
    """,
    "Keeper of the Beasts with as many": """
        me: Keeper of the Beasts; Memnite
        opp: Hill Giant; Craw Wurm
        = me cant activate Keeper of the Beasts
    """,
    "Keeper of the Beasts, no longer more": """
        me: Keeper of the Beasts
        opp: Hill Giant; Craw Wurm
        opp hand: Murder
        activate Keeper of the Beasts ...
        opp cast Murder -> Craw Wurm
        = me board Beast; Keeper of the Beasts
    """,
    "Keeper of the Flame": """
        me: Keeper of the Flame
        me life: 18
        activate Keeper of the Flame
        = opp life 18
        to my main
        = me cant activate Keeper of the Flame
    """,
    "Keeper of the Light": """
        me: Keeper of the Light
        me life: 10
        activate Keeper of the Light
        = me life 13
    """,
    "Keeper of the Mind": """
        me: Keeper of the Mind
        me hand: Shock
        opp hand: 3 Shock
        activate Keeper of the Mind
        = me hand Shock; Wastes
        = opp hand 3 Shock
    """,
    "Keeper of the Mind with one more": """
        me: Keeper of the Mind
        me hand: Shock
        opp hand: 2 Shock
        = me cant activate Keeper of the Mind
    """,
    "Knight of the Mists": """
        me hand: 2 Knight of the Mists
        opp: Black Knight; Hill Giant
        cast Knight of the Mists -> Black Knight; no
        = opp board Hill Giant
        cast Knight of the Mists -> yes
        = me count Knight 2
    """,
    "Kudzu": """
        me hand: Kudzu
        me: Maze of Ith; Karn's Bastion
        opp: Hill Giant
        cast Kudzu -> Maze of Ith
        attack
        = me board has Kudzu
    """,
    "Kudzu and its land tapped": """
        me: Maze of Ith; Kudzu (on Maze of Ith)
        opp: Hill Giant
        start: opp main
        opp attack Hill Giant ...
        activate Maze of Ith -> Hill Giant; Island
        = me board Kudzu
        = me graveyard Maze of Ith
        to opp main2
        = me life 20
    """,
    "Steam Vines": """
        me: Maze of Ith; Steam Vines (on Maze of Ith)
        opp: Hill Giant
        start: opp main
        opp attack Hill Giant ...
        activate Maze of Ith -> Hill Giant; Forest
        = me board Steam Vines
        = me graveyard Maze of Ith
        = me life 19
    """,
    "Ley Line": """
        me: Ley Line; Hill Giant
        opp: Craw Wurm
        start: opp upkeep
        to opp main -> Craw Wurm; yes
        = Craw Wurm +1/+1 1
        to my main -> Hill Giant; yes
        = Hill Giant +1/+1 1
    """,
    "Mind Whip": """
        me: Hill Giant; Mind Whip (on Hill Giant)
        start: my upkeep
        to my main -> no
        = me life 18
        = Hill Giant tapped
    """,
    "Mind Whip paid": """
        me: Hill Giant; Mind Whip (on Hill Giant)
        start: my upkeep
        to my main -> yes
        = me life 20
        = me untapped 17
        = Hill Giant untapped
    """,
    "Monsoon": """
        me: Monsoon
        me lands: 3 Island; Forest
        me hand: Opt
        cast Opt
        to my end
        = me life 18
        = me untapped 1
        = opp life 20
    """,
    "Opal Titan": """
        me: Opal Titan
        opp hand: Memnite; Hill Giant; Shock
        start: opp main
        opp cast Memnite
        = Opal Titan 4/4
        = Opal Titan is Giant
        = Opal Titan isnt enchantment
    """,
    "Opal Titan and a red creature": """
        me: Opal Titan
        opp lands: 5 Mountain
        opp hand: Goblin Piker; Shock
        start: opp main
        opp cast Shock -> me
        = Opal Titan isnt creature
        opp cast Goblin Piker
        = Opal Titan is creature
        to my main
        attack Opal Titan | Goblin Piker cant block Opal Titan
        = opp life 16
    """,
    "Veiled Sentry": """
        me: Veiled Sentry
        opp hand: Divination; Craw Wurm
        opp lands: 10 Island
        start: opp main
        opp cast Divination
        = Veiled Sentry 3/3
        = Veiled Sentry is Illusion
        = Veiled Sentry isnt enchantment
    """,
    "Orcish Farmer": """
        me: Orcish Farmer
        opp: Karn's Bastion
        = opp can activate Karn's Bastion #2
        activate Orcish Farmer -> Karn's Bastion
        = Karn's Bastion is Swamp
        = opp cant activate Karn's Bastion #2
        to opp upkeep
        = Karn's Bastion isnt Swamp
        = opp can activate Karn's Bastion #2
    """,
    "Phantasmal Mount": """
        me: Phantasmal Mount; Memnite; Hill Giant
        opp hand: Murder
        = activate Phantasmal Mount targets Phantasmal Mount; Memnite
        activate Phantasmal Mount -> Memnite
        = Memnite 2/2
        = Memnite has flying
        opp cast Murder -> Memnite
        = me board Hill Giant
    """,
    "Phantasmal Mount gone": """
        me: Phantasmal Mount; Memnite; Hill Giant
        opp hand: Murder
        activate Phantasmal Mount -> Memnite
        opp cast Murder -> Phantasmal Mount
        = me board Hill Giant
    """,
    "Phantasmal Mount a turn later": """
        me: Phantasmal Mount; Memnite; Hill Giant
        opp hand: Murder
        activate Phantasmal Mount -> Memnite
        to opp main
        opp cast Murder -> Phantasmal Mount
        = me board Hill Giant; Memnite
        = Memnite 1/1
    """,
    "Premature Burial": """
        me hand: Premature Burial
        opp hand: Memnite; Grizzly Bears
        opp: Craw Wurm
        me: Hill Giant
        start: opp main
        opp cast Grizzly Bears
        to my main
        = cast Premature Burial targets Grizzly Bears
        cast Premature Burial
        = opp board Craw Wurm
    """,
    "Primordial Ooze": """
        me: Primordial Ooze (+1/+1 1)
        me lands: 2 Wastes
        start: my upkeep
        to my main
        = Primordial Ooze 3/3
        = me untapped 0
        = Primordial Ooze untapped
        to opp main
        to my main
        = Primordial Ooze 4/4
        = Primordial Ooze tapped
        = me life 17
    """,
    "Pygmy Hippo": """
        me: Pygmy Hippo
        me hand: Darksteel Colossus
        me lands: none
        opp lands: 11 Island
        attack Pygmy Hippo
        = opp life 20
        = me can cast Darksteel Colossus
        cast Darksteel Colossus
        = me board Darksteel Colossus; Pygmy Hippo
    """,
    "Rapid Fire": """
        me: Hill Giant
        opp: Memnite; Grizzly Bears
        me hand: Rapid Fire
        cast Rapid Fire -> Hill Giant
        attack Hill Giant | Memnite blocks Hill Giant; Grizzly Bears blocks Hill Giant -> 1 to Memnite
        = Hill Giant 5/5
        = Hill Giant damage 0
        = opp board none
    """,
    "Rhystic Circle against a spell": """
        me: Rhystic Circle
        opp hand: Lava Axe
        opp lands: 5 Mountain
        start: opp main
        opp cast Lava Axe -> me ...
        activate Rhystic Circle -> no; Lava Axe
        = me life 20
    """,
    "Rhystic Circle paid": """
        me: Rhystic Circle
        opp hand: Lava Axe
        start: opp main
        opp cast Lava Axe -> me ...
        activate Rhystic Circle -> yes
        = me life 15
        = opp untapped 14
    """,
    "Rhystic Lightning": """
        me hand: 2 Rhystic Lightning
        opp: Craw Wurm
        opp lands: 2 Wastes
        cast Rhystic Lightning -> opp; yes
        = opp life 18
        cast Rhystic Lightning -> Craw Wurm
        = opp graveyard Craw Wurm
    """,
    "Riptide Chronologist": """
        me: Riptide Chronologist; Goblin Piker (tapped); Craw Wurm (tapped)
        opp: Mogg Fanatic (tapped)
        activate Riptide Chronologist -> Goblin
        = Goblin Piker untapped
        = Mogg Fanatic untapped
        = Craw Wurm tapped
    """,
    "Rogue Skycaptain": """
        me: Rogue Skycaptain (wage 1)
        me lands: 4 Wastes
        start: my upkeep
        to my main
        = Rogue Skycaptain wage 2
        = me untapped 0
    """,
    "Rogue Skycaptain unpaid": """
        me: Rogue Skycaptain (wage 1)
        me lands: 3 Wastes
        start: my upkeep
        to my main
        = opp board Rogue Skycaptain
        = Rogue Skycaptain wage 0
        to opp main
        = Rogue Skycaptain wage 1
        = opp untapped 18
    """,
    "Rumbling Ruin": """
        me hand: Rumbling Ruin
        me: Hill Giant (+1/+1 2); Memnite (+1/+1 1)
        opp: Hill Giant; Craw Wurm; Grizzly Bears
        cast Rumbling Ruin
        attack my Hill Giant | Grizzly Bears cant block Hill Giant
        = opp life 15
    """,
    "Shambling Swarm": """
        me: Shambling Swarm
        opp: Craw Wurm; Hill Giant; Memnite
        opp hand: Murder
        opp cast Murder -> Shambling Swarm; Craw Wurm; Hill Giant; 2 to Craw Wurm
        = Craw Wurm 4/2
        = Hill Giant 2/2
        to end
        = Craw Wurm 6/4
        = Hill Giant 3/3
        = Craw Wurm -1/-1 0
    """,
    "Sideswipe": """
        me: Craw Wurm
        opp: Hill Giant
        me hand: Sideswipe
        opp hand: Glacial Ray
        opp cast Glacial Ray -> me ...
        cast Sideswipe -> Hill Giant
        = me life 20
        = opp board Hill Giant
        = Hill Giant damage 2
    """,
    "Skulking Killer": """
        me hand: 2 Skulking Killer
        opp: Grizzly Bears; Craw Wurm
        me lands: 8 Swamp
        cast Skulking Killer -> Craw Wurm
        = Craw Wurm 6/4
    """,
    "Skulking Killer and one creature": """
        me hand: Skulking Killer
        opp: Craw Wurm; Sol Ring
        cast Skulking Killer
        = Craw Wurm 4/2
    """,
    "Spike Tiller": """
        me hand: Spike Tiller
        me: Maze of Ith
        cast Spike Tiller
        = Spike Tiller 3/3
        activate Spike Tiller #2 -> Maze of Ith
        = Maze of Ith 3/3
        = Maze of Ith is land
        = Spike Tiller 2/2
        to opp main
        = Maze of Ith 3/3
    """,
    "Splintering Wind": """
        me: Splintering Wind; Hill Giant
        opp: Memnite
        opp hand: Shock
        activate Splintering Wind -> Memnite
        = opp board none
        = Splinter 1/1
        = Splinter has flying
        opp cast Shock -> Splinter
        = me life 19
        = Hill Giant damage 1
    """,
    "Splintering Wind and its upkeep": """
        me: Splintering Wind
        me lands: 4 Forest
        opp: Craw Wurm
        activate Splintering Wind -> Craw Wurm
        to opp main
        to my main
        = me untapped 3
        = Splinter age 1
    """,
    "Sworn Defender": """
        me: Sworn Defender; Lure (on Sworn Defender)
        opp: Craw Wurm
        attack Sworn Defender ...
        to blocks
        activate Sworn Defender
        = Sworn Defender 3/7
        activate Sworn Defender
        = Sworn Defender 3/7
        to main2
        = Craw Wurm damage 3
        = me board Lure; Sworn Defender
        to opp main
        = Sworn Defender 1/3
    """,
    "Taste of Paradise": """
        me hand: Taste of Paradise
        me lands: 8 Forest
        cast Taste of Paradise -> kicked; kicked
        = me life 29
        = me untapped 0
    """,
    "Taste of Paradise alone": """
        me hand: Taste of Paradise
        cast Taste of Paradise
        = me life 23
    """,
    "Taunt": """
        me hand: Taunt
        opp: Hill Giant; Craw Wurm (tapped)
        cast Taunt -> opp
        to opp main
        to opp end
        = me life 11
        to opp main
        to opp end
        = me life 11
    """,
    "Tidal Flats": """
        me: Tidal Flats; Hill Giant
        opp: Goblin Piker; Lure (on Goblin Piker)
        opp lands: Wastes
        start: opp main
        opp attack Goblin Piker ...
        to opp blocks
        activate Tidal Flats -> no
        = Hill Giant has first strike
    """,
    "Touch of the Eternal": """
        me: Touch of the Eternal; Hill Giant
        me lands: 5 Plains
        start: my upkeep
        to my main
        = me life 7
    """,
    "Veteran's Voice": """
        me: Hill Giant (sick); Veteran's Voice (on Hill Giant); Memnite
        = activate Veteran's Voice targets Memnite
        activate Veteran's Voice
        = Memnite 3/2
        = Hill Giant tapped
        = me cant activate Veteran's Voice
    """,
    "Wellspring": """
        opp: Maze of Ith
        me hand: Wellspring
        cast Wellspring -> Maze of Ith
        = me board Maze of Ith; Wellspring
        to opp main
        = opp board Maze of Ith
        = me board Wellspring
        to my main
        = me board Maze of Ith; Wellspring
        = Maze of Ith untapped
    """,
    "Worms of the Earth": """
        me: Worms of the Earth
        me hand: Forest; Rampant Growth
        = me cant play Forest
        cast Rampant Growth
        = me untapped 18
    """,
    "Worms of the Earth and damage": """
        me: Worms of the Earth
        start: my upkeep
        to my main -> no; yes
        = me life 15
        = me board none
    """,
    "Worms of the Earth and lands": """
        me: Worms of the Earth
        me lands: 4 Swamp
        start: my upkeep
        to my main -> yes
        = me life 20
        = me board none
        = me untapped 2
    """,
    "Worms of the Earth, nobody": """
        me: Worms of the Earth
        start: my upkeep
        to my main -> no; no; no; no
        = me life 20
        = opp life 20
        = me board Worms of the Earth
    """,
    "Acidic Dagger": """
        me: Acidic Dagger; Memnite
        opp: Craw Wurm; Wall of Stone
        activate Acidic Dagger -> Memnite
        attack Memnite | Craw Wurm blocks Memnite
        = opp graveyard Craw Wurm
        = me graveyard Acidic Dagger; Memnite
    """,
    "Acidic Dagger and a Wall": """
        me: Acidic Dagger; Memnite
        opp: Wall of Stone
        activate Acidic Dagger -> Memnite
        attack Memnite | Wall of Stone blocks Memnite
        = me board Acidic Dagger; Memnite
        = opp board Wall of Stone
    """,
    "Autumn Willow": """
        me: Autumn Willow; Memnite
        opp hand: Shock; Giant Growth
        = opp cast Shock targets Memnite; me; opp
        activate Autumn Willow -> opp
        = opp cast Shock targets Autumn Willow; Memnite; me; opp
        opp cast Shock -> Autumn Willow
        = Autumn Willow damage 2
    """,
    "Balduvian Shaman": """
        me: Balduvian Shaman; Crusade; Memnite; Black Knight
        = Black Knight 2/2
        activate Balduvian Shaman -> Crusade; White; Black
        = Black Knight 3/3
        to opp main
        to my main
        = Crusade age 1
        = me untapped 19
    """,
    "Call to Arms": """
        me hand: Call to Arms
        me: Serra Angel; Hill Giant
        opp: Goblin Piker; Mogg Fanatic; Craw Wurm
        opp hand: Grizzly Bears
        cast Call to Arms -> Red; opp
        = Serra Angel 5/5
        = Hill Giant 3/3
        to opp main
        opp cast Grizzly Bears
        = me board Hill Giant; Serra Angel
        = Serra Angel 4/4
    """,
    "Chaos Lord taken": """
        me hand: Control Magic
        opp: Chaos Lord
        cast Control Magic
        = me can attack Chaos Lord
    """,
    "Brine Hag and two that hit it": """
        me: Brine Hag; Wall of Stone
        opp: Craw Wurm; Hill Giant
        opp hand: Giant Growth
        start: opp main
        opp cast Giant Growth -> Craw Wurm
        opp attack Craw Wurm | Brine Hag blocks Craw Wurm
        = me graveyard Brine Hag
        = Craw Wurm 3/5
        = Hill Giant 3/3
        to my main
        = Craw Wurm 0/2
    """,
    "Tidal Flats paid": """
        me: Tidal Flats; Hill Giant
        opp: Goblin Piker; Lure (on Goblin Piker)
        opp lands: Wastes
        start: opp main
        opp attack Goblin Piker ...
        to opp blocks
        activate Tidal Flats -> yes
        = opp untapped 0
        = Hill Giant lacks first strike
    """,
}

KINDS = [
    "Advisor",
    "Angel",
    "Antelope",
    "Ape",
    "Arcane",
    "Assassin",
    "Aura",
    "Avatar",
    "Beast",
    "Bird",
    "Cat",
    "Cleric",
    "Demon",
    "Dragon",
    "Elemental",
    "Equipment",
    "Forest",
    "Giant",
    "Golem",
    "Hag",
    "Hero",
    "Hippo",
    "Horror",
    "Horse",
    "Human",
    "Illusion",
    "Island",
    "Juggernaut",
    "Knight",
    "Mercenary",
    "Mountain",
    "Mutant",
    "Ooze",
    "Orc",
    "Plains",
    "Robot",
    "Rogue",
    "Saproling",
    "Shaman",
    "Shapeshifter",
    "Soldier",
    "Spike",
    "Spirit",
    "Swamp",
    "Trap",
    "Treasure",
    "Vampire",
    "Wall",
    "Warrior",
    "Wizard",
]

PARSER = Parser(KINDS)


@pytest.mark.parametrize("title", GAMES)
def test_games(title: str) -> None:
    play(title, GAMES[title], CARDS, PARSER)
