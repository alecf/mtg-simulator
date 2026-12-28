"""A fifth part of what single cards say, played.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest
from test_rules_tail_single import play

from mtg_cards import Parser

#: Type, mana cost, power and toughness or loyalty, and text.
CARDS = {
    "Aradesh, the Founder": (
        "Legendary Creature — Human Soldier",
        "{2}{W}",
        "1/4",
        "Enlist (As this creature attacks, you may tap a nonattacking creature you control "
        "without summoning sickness. When you do, add its power to this creature's until end of "
        "turn.)\n"
        "Whenever a creature you control attacks, if it enlisted a creature this combat, the "
        "creature that attacked gains double strike until end of turn. If that creature's power "
        "is 4 or greater, draw a card.",
    ),
    "Blood of the Martyr": (
        "Instant",
        "{W}{W}{W}",
        "",
        "Until end of turn, if damage would be dealt to any creature, you may have that damage "
        "dealt to you instead.",
    ),
    "Cherished Hatchling": (
        "Creature — Dinosaur",
        "{1}{G}",
        "2/1",
        "When this creature dies, you may cast Dinosaur spells this turn as though they had "
        'flash, and whenever you cast a Dinosaur spell this turn, it gains "When this creature '
        'enters, you may have it fight another target creature."',
    ),
    "Cover of Winter": (
        "Snow Enchantment",
        "{2}{W}",
        "",
        "Cumulative upkeep {S} (At the beginning of your upkeep, put an age counter on this "
        "permanent, then sacrifice it unless you pay its upkeep cost for each age counter on it. "
        "{S} can be paid with one mana from a snow source.)\n"
        "If a creature would deal combat damage to you and/or one or more creatures you control, "
        "prevent X of that damage, where X is the number of age counters on this enchantment.\n"
        "{S}: Put an age counter on this enchantment.",
    ),
    "Dancing Sword": (
        "Artifact — Equipment",
        "{1}{W}",
        "",
        "Equipped creature gets +2/+1.\n"
        "When equipped creature dies, you may have this Equipment become a 2/1 Construct "
        "artifact creature with flying and ward {1}. If you do, it isn't an Equipment.\n"
        "Equip {1}",
    ),
    "Delaying Shield": (
        "Enchantment",
        "{3}{W}",
        "",
        "If damage would be dealt to you, put that many delay counters on this enchantment "
        "instead.\n"
        "At the beginning of your upkeep, remove all delay counters from this enchantment. For "
        "each delay counter removed this way, you lose 1 life unless you pay {1}{W}.",
    ),
    "Diligent Zookeeper": (
        "Creature — Human Citizen Ally",
        "{3}{G}",
        "4/4",
        "Each non-Human creature you control gets +1/+1 for each of its creature types, to a "
        "maximum of 10.",
    ),
    "Dominion Saboteur": (
        "Creature — Shapeshifter",
        "{4}{U}",
        "3/3",
        "You may have this creature enter as a copy of any artifact or creature on the "
        "battlefield, except it isn't legendary. If you do, it enters with additional counters "
        "on it equal to the same number and kinds of counters the copied permanent has on it.",
    ),
    "Ellie, Vengeful Hunter": (
        "Legendary Creature — Human Survivor",
        "{1}{B}{R}",
        "3/1",
        "Pay 2 life, Sacrifice another creature: Ellie deals 2 damage to target player and gains "
        "indestructible until end of turn.\n"
        "Partner—Survivors (You can have two commanders if both have this ability.)",
    ),
    "Eon Frolicker": (
        "Creature — Elemental Otter",
        "{2}{U}{U}",
        "5/5",
        "Flying\n"
        "When this creature enters, if you cast it, target opponent takes an extra turn after "
        "this one. Until your next turn, you and planeswalkers you control gain protection from "
        "that player. (You and planeswalkers you control can't be targeted, dealt damage, or "
        "enchanted by anything controlled by that player.)",
    ),
    "Errant Minion": (
        "Enchantment — Aura",
        "{2}{U}",
        "",
        "Enchant creature\n"
        "At the beginning of the upkeep of enchanted creature's controller, that player may pay "
        "any amount of mana. This Aura deals 2 damage to that player. Prevent X of that damage, "
        "where X is the amount of mana that player paid this way.",
    ),
    "Esix, Fractal Bloom": (
        "Legendary Creature — Fractal",
        "{4}{G}{U}",
        "4/4",
        "Flying\n"
        "The first time you would create one or more tokens during each of your turns, you may "
        "instead choose a creature other than Esix and create that many tokens that are copies "
        "of that creature.",
    ),
    "Faces of the Past": (
        "Enchantment",
        "{2}{U}",
        "",
        "Whenever a creature dies, tap all untapped creatures that share a creature type with it "
        "or untap all tapped creatures that share a creature type with it.",
    ),
    "False Cure": (
        "Instant",
        "{B}{B}",
        "",
        "Until end of turn, whenever a player gains life, that player loses 2 life for each 1 "
        "life they gained.",
    ),
    "Fastbond": (
        "Enchantment",
        "{G}",
        "",
        "You may play any number of lands on each of your turns.\n"
        "Whenever you play a land, if it wasn't the first land you played this turn, this "
        "enchantment deals 1 damage to you.",
    ),
    "Feather, Radiant Arbiter": (
        "Legendary Creature — Angel",
        "{R}{W}{W}",
        "4/3",
        "Flying, lifelink\n"
        "Whenever you cast a noncreature spell that targets only Feather, you may choose any "
        "number of other creatures that spell could target and pay {2} for each of those "
        "creatures. If you do, for each of those creatures, copy that spell. The copy targets "
        "that creature. (Copies of permanent spells become tokens.)",
    ),
    "Flowstone Sculpture": (
        "Artifact Creature — Shapeshifter",
        "{6}",
        "4/4",
        "{2}, Discard a card: Put a +1/+1 counter on this creature or this creature gains "
        "flying, first strike, or trample. (This effect lasts indefinitely.)",
    ),
    "Gilt-Leaf Winnower": (
        "Creature — Elf Warrior",
        "{3}{B}{B}",
        "4/3",
        "Menace (This creature can't be blocked except by two or more creatures.)\n"
        "When this creature enters, you may destroy target non-Elf creature whose power and "
        "toughness aren't equal.",
    ),
    "Glamer Spinners": (
        "Creature — Faerie Wizard",
        "{4}{W/U}",
        "2/4",
        "Flash\n"
        "Flying\n"
        "When this creature enters, attach all Auras enchanting target permanent to another "
        "permanent with the same controller.",
    ),
    "Glyph of Delusion": (
        "Instant",
        "{U}",
        "",
        "Put X glyph counters on target creature that target Wall blocked this turn, where X is "
        "the power of that blocked creature. The creature gains \"This creature doesn't untap "
        'during your untap step if it has a glyph counter on it" and "At the beginning of your '
        'upkeep, remove a glyph counter from this creature."',
    ),
    "Halfdane": (
        "Legendary Creature — Shapeshifter",
        "{1}{W}{U}{B}",
        "3/3",
        "At the beginning of your upkeep, Halfdane's base power and toughness become equal to "
        "the power and toughness of target creature other than Halfdane until the end of your "
        "next upkeep.",
    ),
    "Hankyu": (
        "Artifact — Equipment",
        "{1}",
        "",
        'Equipped creature has "{T}: Put an aim counter on Hankyu" and "{T}, Remove all aim '
        "counters from Hankyu: This creature deals damage to any target equal to the number of "
        'aim counters removed this way."\n'
        "Equip {4} ({4}: Attach to target creature you control. Equip only as a sorcery.)",
    ),
    "Ice Cave": (
        "Enchantment",
        "{3}{U}{U}",
        "",
        "Whenever a player casts a spell, any other player may pay that spell's mana cost. If a "
        "player does, counter the spell. (Mana cost includes color.)",
    ),
    "Infernal Denizen": (
        "Creature — Demon",
        "{7}{B}",
        "5/7",
        "At the beginning of your upkeep, sacrifice two Swamps. If you can't, tap this creature, "
        "and an opponent may gain control of a creature you control of their choice for as long "
        "as this creature remains on the battlefield.\n"
        "{T}: Gain control of target creature for as long as this creature remains on the "
        "battlefield.",
    ),
    "Keldon Twilight": (
        "Enchantment",
        "{1}{B}{R}",
        "",
        "At the beginning of each player's end step, if no creatures attacked this turn, that "
        "player sacrifices a creature of their choice that they controlled since the beginning "
        "of the turn.",
    ),
    "Land Equilibrium": (
        "Enchantment",
        "{2}{U}{U}",
        "",
        "If an opponent who controls at least as many lands as you do would put a land onto the "
        "battlefield, that player instead puts that land onto the battlefield then sacrifices a "
        "land of their choice.",
    ),
    "Lantern Flare": (
        "Instant",
        "{1}{W}",
        "",
        "Cleave {X}{R}{W} (You may cast this spell for its cleave cost. If you do, remove the "
        "words in square brackets.)\n"
        "Lantern Flare deals X damage to target creature or planeswalker and you gain X life. [X "
        "is the number of creatures you control.]",
    ),
    "Light Up the Night": (
        "Sorcery",
        "{X}{R}",
        "",
        "Light Up the Night deals X damage to any target. It deals X plus 1 damage instead if "
        "that target is a creature or planeswalker.\n"
        "Flashback—{3}{R}, Remove X loyalty counters from among planeswalkers you control. If "
        "you cast this spell this way, X can't be 0. (You may cast this card from your graveyard "
        "for its flashback cost. Then exile it.)",
    ),
    "Maddening Imp": (
        "Creature — Imp",
        "{2}{B}",
        "1/1",
        "Flying\n"
        "{T}: Non-Wall creatures the active player controls attack this turn if able. At the "
        "beginning of the next end step, destroy each of those creatures that didn't attack this "
        "turn. Activate only during an opponent's turn and only before combat.",
    ),
    "Marshland Bloodcaster": (
        "Creature — Vampire Warlock",
        "{4}{B}",
        "3/5",
        "Flying\n"
        "{1}{B}, {T}: Rather than pay the mana cost of the next spell you cast this turn, you "
        "may pay life equal to that spell's mana value.",
    ),
    "Mr. House, President and CEO": (
        "Legendary Artifact Creature — Human",
        "{R}{W}{B}",
        "0/4",
        "Whenever you roll a 4 or higher, create a 3/3 colorless Robot artifact creature token. "
        "If you rolled 6 or higher, instead create that token and a Treasure token.\n"
        "{4}, {T}: Roll a six-sided die plus an additional six-sided die for each mana from "
        "Treasures spent to activate this ability.",
    ),
    "Muck Drubb": (
        "Creature — Beast",
        "{3}{B}{B}",
        "3/3",
        "Flash\n"
        "When this creature enters, change the target of target spell that targets only a single "
        "creature to this creature.\n"
        "Madness {2}{B} (If you discard this card, discard it into exile. When you do, cast it "
        "for its madness cost or put it into your graveyard.)",
    ),
    "Nature's Blessing": (
        "Enchantment",
        "{2}{G}{W}",
        "",
        "{G}{W}, Discard a card: Put a +1/+1 counter on target creature or that creature gains "
        "banding, first strike, or trample. (This effect lasts indefinitely. Any creatures with "
        "banding, and up to one without, can attack in a band. Bands are blocked as a group. If "
        "any creatures with banding a player controls are blocking or being blocked by a "
        "creature, that player divides that creature's combat damage, not its controller, among "
        "any of the creatures it's being blocked by or is blocking.)",
    ),
    "Nihiloor": (
        "Legendary Creature — Horror",
        "{2}{W}{U}{B}",
        "3/5",
        "When Nihiloor enters, for each opponent, tap up to one untapped creature you control. "
        "When you do, gain control of target creature that player controls with power less than "
        "or equal to the tapped creature's power for as long as you control Nihiloor.\n"
        "Whenever you attack with a creature an opponent owns, you gain 2 life and that player "
        "loses 2 life.",
    ),
    "Oath of Lim-Dûl": (
        "Enchantment",
        "{3}{B}",
        "",
        "Whenever you lose life, for each 1 life you lost, sacrifice a permanent other than this "
        "enchantment unless you discard a card. (Damage dealt to you causes you to lose life.)\n"
        "{B}{B}: Draw a card.",
    ),
    "Pledge of Loyalty": (
        "Enchantment — Aura",
        "{1}{W}",
        "",
        "Enchant creature\n"
        "Enchanted creature has protection from each color among permanents you control. This "
        "effect doesn't remove this Aura.",
    ),
    "Power Leak": (
        "Enchantment — Aura",
        "{1}{U}",
        "",
        "Enchant enchantment\n"
        "At the beginning of the upkeep of enchanted enchantment's controller, that player may "
        "pay any amount of mana. This Aura deals 2 damage to that player. Prevent X of that "
        "damage, where X is the amount of mana that player paid this way.",
    ),
    "Rebbec, Architect of Ascension": (
        "Legendary Creature — Human Artificer",
        "{3}{W}",
        "3/4",
        "Artifacts you control have protection from each mana value among artifacts you control.\n"
        "Partner (You can have two commanders if both have partner.)",
    ),
    "Revealing Wind": (
        "Instant",
        "{2}{G}",
        "",
        "Prevent all combat damage that would be dealt this turn. You may look at each face-down "
        "creature that's attacking or blocking.",
    ),
    "Rock Hydra": (
        "Creature — Hydra",
        "{X}{R}{R}",
        "0/0",
        "This creature enters with X +1/+1 counters on it.\n"
        "For each 1 damage that would be dealt to this creature, if it has a +1/+1 counter on "
        "it, remove a +1/+1 counter from it and prevent that 1 damage.\n"
        "{R}: Prevent the next 1 damage that would be dealt to this creature this turn.\n"
        "{R}{R}{R}: Put a +1/+1 counter on this creature. Activate only during your upkeep.",
    ),
    "Rootwater Shaman": (
        "Creature — Merfolk Shaman",
        "{2}{U}",
        "2/2",
        "You may cast Aura spells with enchant creature as though they had flash.",
    ),
    "Sands of Time": (
        "Artifact",
        "{4}",
        "",
        "Each player skips their untap step.\n"
        "At the beginning of each player's upkeep, that player simultaneously untaps each tapped "
        "artifact, creature, and land they control and taps each untapped artifact, creature, "
        "and land they control.",
    ),
    "Scheming Fence": (
        "Creature — Human Citizen",
        "{W}{U}",
        "2/3",
        "As this creature enters, you may choose a nonland permanent.\n"
        "Activated abilities of the chosen permanent can't be activated.\n"
        "This creature has all activated abilities of the chosen permanent except for loyalty "
        "abilities. You may spend mana as though it were mana of any color to activate those "
        "abilities.",
    ),
    "Silumgar Scavenger": (
        "Creature — Zombie Bird",
        "{4}{B}",
        "2/3",
        "Flying\n"
        "Exploit (When this creature enters, you may sacrifice a creature.)\n"
        "Whenever another creature you control dies, put a +1/+1 counter on this creature. It "
        "gains haste until end of turn if it exploited that creature.",
    ),
    "Sita Varma, Masked Racer": (
        "Legendary Creature — Human Rogue",
        "{G}{U}",
        "2/3",
        "Exhaust — {X}{G}{G}{U}: Put X +1/+1 counters on Sita Varma. Then you may have the base "
        "power and toughness of each other creature you control become equal to Sita Varma's "
        "power until end of turn. (Activate each exhaust ability only once.)",
    ),
    "Sizzling Soloist": (
        "Creature — Human Citizen",
        "{3}{R}",
        "3/2",
        "Alliance — Whenever another creature you control enters, target creature an opponent "
        "controls can't block this turn. If this is the second time this ability has resolved "
        "this turn, that creature attacks during its controller's next combat phase if able.",
    ),
    "Smoke Teller": (
        "Creature — Human Shaman",
        "{1}{G}",
        "2/2",
        "{1}{U}: Look at target face-down creature.",
    ),
    "Storyweave": (
        "Instant",
        "{2}{G}",
        "",
        "Choose one —\n"
        "• Put two +1/+1 counters on target creature you control.\n"
        "• Put two lore counters on target Saga you control. The next time one or more "
        "enchantment creatures you control enter this turn, each enters with two additional "
        "+1/+1 counters on it.",
    ),
    "Street Spasm": (
        "Instant",
        "{X}{R}",
        "",
        "Street Spasm deals X damage to target creature without flying you don't control.\n"
        "Overload {X}{X}{R}{R} (You may cast this spell for its overload cost. If you do, change "
        '"target" in its text to "each.")',
    ),
    "Swirl the Mists": (
        "Enchantment",
        "{2}{U}{U}",
        "",
        "As this enchantment enters, choose a color word.\n"
        "All instances of color words in the text of spells and permanents are changed to the "
        "chosen color word.",
    ),
    "The Guardian of Forever": (
        "Legendary Artifact Creature — Construct",
        "{3}",
        "0/6",
        "Defender\n"
        "{4}, Sacrifice another nontoken creature: Return that card to the battlefield under its "
        "owner's control at the beginning of the next end step.",
    ),
    "Torrent of Lava": (
        "Sorcery",
        "{X}{R}{R}",
        "",
        "Torrent of Lava deals X damage to each creature without flying.\n"
        'As long as Torrent of Lava is on the stack, each creature has "{T}: Prevent the next 1 '
        'damage that would be dealt to this creature by Torrent of Lava this turn."',
    ),
    "Uphill Battle": (
        "Enchantment",
        "{2}{R}",
        "",
        "Creatures played by your opponents enter tapped.",
    ),
    "Urgent Necropsy": (
        "Instant",
        "{2}{B}{G}",
        "",
        "As an additional cost to cast this spell, collect evidence X, where X is the total mana "
        "value of the permanents this spell targets.\n"
        "Destroy up to one target artifact, up to one target creature, up to one target "
        "enchantment, and up to one target planeswalker.",
    ),
    "Volcano Hellion": (
        "Creature — Hellion",
        "{2}{R}{R}",
        "6/5",
        "This creature has echo {X}, where X is your life total. (At the beginning of your "
        "upkeep, if this came under your control since the beginning of your last upkeep, "
        "sacrifice it unless you pay its echo cost.)\n"
        "When this creature enters, it deals an amount of damage of your choice to you and "
        "target creature. The damage can't be prevented.",
    ),
    "Võx, Child of the Collective": (
        "Legendary Artifact Creature — Borg",
        "{4}{U}",
        "3/3",
        "When Võx enters and at the beginning of your first main phase, the next artifact "
        "creature spell and the next Spacecraft spell you cast this turn have undaunted. (They "
        "cost {1} less to cast for each opponent.)",
    ),
    "Whims of the Fates": (
        "Sorcery",
        "{5}{R}",
        "",
        "Starting with you, each player separates all permanents they control into three piles. "
        "Then each player chooses one of their piles at random and sacrifices those permanents. "
        "(Piles can be empty.)",
    ),
    "Winter's Chill": (
        "Instant",
        "{X}{U}",
        "",
        "Cast this spell only during combat before blockers are declared.\n"
        "X can't be greater than the number of snow lands you control.\n"
        "Choose X target attacking creatures. For each of those creatures, its controller may "
        "pay {1} or {2}. If that player doesn't, destroy that creature at end of combat. If that "
        "player pays only {1}, prevent all combat damage that would be dealt to and dealt by "
        "that creature this combat.",
    ),
    "Wolverine, Fierce Fighter": (
        "Legendary Creature — Mutant Berserker Hero",
        "{2}{R}{G}",
        "3/5",
        "Haste\n"
        "When Wolverine enters, he fights up to one other target creature.\n"
        "If damage would be dealt to Wolverine, instead that damage is dealt, but all other "
        "damage already dealt to him is healed.",
    ),
    "Zygon Infiltrator": (
        "Creature — Alien Shapeshifter Soldier",
        "{2}{U}",
        "3/2",
        "Body-print — {2}{U}: Tap another target creature and put a stun counter on it. This "
        "creature becomes a copy of that creature for as long as that creature remains tapped. "
        "Activate only as a sorcery. (If a permanent with a stun counter would become untapped, "
        "remove one from it instead.)",
    ),
}

GAMES = {
    # Played in test_rules_tail_three_last.py: Smoke Teller.
    "Blood of the Martyr": """
        me: Hill Giant
        me hand: Blood of the Martyr; 2 Shock
        cast Blood of the Martyr
        cast Shock -> Hill Giant; yes
        = me life 18
        = Hill Giant damage 0
        cast Shock -> Hill Giant; no
        = Hill Giant damage 2
        = me life 18
    """,
    "Cover of Winter": """
        me: Cover of Winter (age 2); Wall of Stone
        opp: Craw Wurm; Memnite
        me lands: 2 Snow-Covered Plains
        start: opp main
        opp attack Craw Wurm; Memnite | Wall of Stone blocks Memnite
        = me life 16
        = Wall of Stone damage 0
    """,
    "Cover of Winter grows": """
        me: Cover of Winter (age 1)
        me lands: 2 Snow-Covered Plains
        activate Cover of Winter
        = Cover of Winter age 2
    """,
    "Delaying Shield": """
        me: Delaying Shield
        me lands: 4 Plains
        me hand: none
        opp: Craw Wurm
        opp hand: Shock
        start: opp main
        opp attack Craw Wurm
        = me life 20
        = Delaying Shield delay 6
        to my upkeep -> 2
        to my main
        = Delaying Shield delay 0
        = me life 16
        = me untapped 0
    """,
    "Errant Minion": """
        me hand: Errant Minion
        opp: Hill Giant
        opp lands: 3 Island
        cast Errant Minion -> Hill Giant
        to opp upkeep -> 1
        to opp main
        = opp life 19
        = opp untapped 2
    """,
    "Errant Minion, too much": """
        me hand: Errant Minion
        opp: Hill Giant
        opp lands: 3 Island
        cast Errant Minion -> Hill Giant
        to opp upkeep -> 3
        to opp main
        = opp life 20
    """,
    "Errant Minion, nothing paid": """
        me hand: Errant Minion
        opp: Hill Giant
        cast Errant Minion -> Hill Giant
        to opp upkeep -> no
        to opp main
        = opp life 18
    """,
    "Power Leak": """
        me hand: Power Leak
        opp: Glorious Anthem
        cast Power Leak -> Glorious Anthem
        to opp upkeep -> 1
        to opp main
        = opp life 19
    """,
    "Rock Hydra": """
        me hand: Rock Hydra; Lightning Bolt; Shock
        cast Rock Hydra -> 4
        = Rock Hydra 4/4
        cast Lightning Bolt -> Rock Hydra
        = Rock Hydra 1/1
        = Rock Hydra damage 0
        cast Shock -> Rock Hydra
        = me board none
    """,
    "Rock Hydra protected": """
        me: Rock Hydra; Glorious Anthem
        me hand: Shock
        activate Rock Hydra
        activate Rock Hydra
        cast Shock -> Rock Hydra
        = Rock Hydra 1/1
    """,
    "Wolverine, Fierce Fighter": """
        me: Wolverine, Fierce Fighter (damage 4)
        me hand: Lightning Bolt
        cast Lightning Bolt -> Wolverine, Fierce Fighter
        = Wolverine, Fierce Fighter damage 3
    """,
    "Volcano Hellion": """
        me hand: Volcano Hellion
        opp: Craw Wurm; Hill Giant
        me life: 3
        cast Volcano Hellion -> Craw Wurm; 2
        = me life 1
        = Craw Wurm damage 2
        to my upkeep -> yes
        to my main
        = me board Volcano Hellion
        = me untapped 19
    """,
    "Volcano Hellion's echo": """
        me hand: Volcano Hellion
        me lands: 4 Mountain
        opp: Craw Wurm
        cast Volcano Hellion -> Craw Wurm; 4
        = me life 16
        = opp graveyard Craw Wurm
        to my upkeep
        to my main
        = me graveyard Volcano Hellion
    """,
    "Torrent of Lava": """
        me hand: Torrent of Lava
        opp: Hill Giant; Craw Wurm; Serra Angel
        cast Torrent of Lava -> 3 ...
        opp activate Hill Giant ...
        resolve
        resolve
        = Hill Giant damage 2
        = Craw Wurm damage 3
        = Serra Angel damage 0
        = Craw Wurm untapped
    """,
    "Flowstone Sculpture": """
        me: Flowstone Sculpture
        me hand: 2 Shock
        activate Flowstone Sculpture -> +1/+1 counter
        = Flowstone Sculpture 5/5
        activate Flowstone Sculpture -> first strike
        = Flowstone Sculpture 5/5
        to opp main
        = Flowstone Sculpture has first strike
        = Flowstone Sculpture lacks flying
    """,
    "Nature's Blessing": """
        me: Nature's Blessing
        opp: Hill Giant
        me hand: 2 Shock
        activate Nature's Blessing -> Hill Giant; banding
        = Hill Giant has banding
        = Hill Giant 3/3
        activate Nature's Blessing -> Hill Giant; +1/+1 counter
        = Hill Giant 4/4
    """,
    "Diligent Zookeeper": """
        me: Diligent Zookeeper; Grizzly Bears; Goblin Piker; Memnite; Avian Changeling
        = Diligent Zookeeper 4/4
        = Grizzly Bears 3/3
        = Goblin Piker 4/3
        = Memnite 2/2
        = Avian Changeling 2/2
    """,
    "Silumgar Scavenger": """
        me hand: Silumgar Scavenger; Murder
        me: Hill Giant; Memnite
        cast Silumgar Scavenger -> yes; Hill Giant
        = me board Memnite; Silumgar Scavenger
        = Silumgar Scavenger 3/4
        = Silumgar Scavenger has haste
    """,
    "Silumgar Scavenger and another's death": """
        me hand: Silumgar Scavenger; Murder
        me: Hill Giant; Memnite
        cast Silumgar Scavenger -> no
        cast Murder -> Hill Giant
        = Silumgar Scavenger 3/4
        = Silumgar Scavenger lacks haste
    """,
    "Sita Varma, Masked Racer": """
        me: Sita Varma, Masked Racer; Craw Wurm; Memnite
        opp: Hill Giant
        activate Sita Varma, Masked Racer -> 2; yes
        = Sita Varma, Masked Racer 4/5
        = Craw Wurm 4/4
        = Memnite 4/4
        = Hill Giant 3/3
        to opp main
        = Craw Wurm 6/4
    """,
    "Ellie, Vengeful Hunter": """
        me: Ellie, Vengeful Hunter; Hill Giant
        me hand: Murder
        activate Ellie, Vengeful Hunter -> opp
        = me life 18
        = opp life 18
        = me graveyard Hill Giant
        cast Murder -> Ellie, Vengeful Hunter
        = me board Ellie, Vengeful Hunter
    """,
    "Rebbec, Architect of Ascension": """
        me: Rebbec, Architect of Ascension; Sol Ring; Memnite; Rod of Ruin
        opp hand: Shock; Shatter; Murder
        start: opp main
        = opp cast Shock targets Rebbec, Architect of Ascension; me; opp
        = opp cast Shatter targets Sol Ring; Memnite; Rod of Ruin
        = opp cast Murder targets Rebbec, Architect of Ascension; Memnite
    """,
    "Pledge of Loyalty": """
        me: Hill Giant; Pledge of Loyalty (on Hill Giant); Grizzly Bears
        opp hand: Shock; Giant Growth; Murder
        start: opp main
        = me board Grizzly Bears; Hill Giant; Pledge of Loyalty
        = opp cast Giant Growth targets Grizzly Bears
        = opp cast Murder targets Grizzly Bears; Hill Giant
        = opp cast Shock targets Grizzly Bears; me; opp
    """,
    "Võx, Child of the Collective": """
        me hand: Võx, Child of the Collective; 2 Hill Giant; 2 Steel Golem
        me lands: 9 Island
        cast Võx, Child of the Collective
        cast Steel Golem
        = me untapped 2
    """,
    "Cherished Hatchling": """
        me: Cherished Hatchling
        opp: Hill Giant
        me hand: Shock; Ancient Brontodon
        me lands: 1 Mountain; 8 Forest
        start: opp main
        = me cant cast Ancient Brontodon
        cast Shock -> Cherished Hatchling
        cast Ancient Brontodon -> Hill Giant; yes
        = opp graveyard Hill Giant
        = Ancient Brontodon damage 3
    """,
    "Maddening Imp": """
        me: Maddening Imp
        opp: Hill Giant; Wall of Stone; Craw Wurm (sick)
        start: opp upkeep
        activate Maddening Imp
        opp attack Hill Giant
        = me life 17
        to my upkeep
        = opp board Hill Giant; Wall of Stone
    """,
    "Maddening Imp too late": """
        me: Maddening Imp
        opp: Hill Giant
        = me cant activate Maddening Imp
        to opp main2
        = me cant activate Maddening Imp
    """,
    "Revealing Wind": """
        me hand: Revealing Wind
        me: Hill Giant
        attack Hill Giant ...
        cast Revealing Wind
        to my main2
        = opp life 20
    """,
    "Keldon Twilight": """
        me: Keldon Twilight; Hill Giant
        me hand: Memnite
        opp: Craw Wurm
        cast Memnite
        to opp upkeep
        = me board Keldon Twilight; Memnite
        to opp main
        opp attack Craw Wurm
        to my upkeep
        = opp board Craw Wurm
    """,
    "Nihiloor": """
        me: Hill Giant; Memnite
        me hand: Nihiloor
        opp: Craw Wurm; Goblin Piker
        cast Nihiloor -> Hill Giant; Goblin Piker
        = me board Goblin Piker; Hill Giant; Memnite; Nihiloor
        = Hill Giant tapped
        to opp main
        to my main
        attack Goblin Piker; Memnite
        = me life 22
        = opp life 15
    """,
    "Nihiloor leaves": """
        me: Hill Giant
        me hand: Nihiloor; Murder
        opp: Goblin Piker
        cast Nihiloor -> Hill Giant; Goblin Piker
        cast Murder -> Nihiloor
        = opp board Goblin Piker
    """,
    "Sizzling Soloist": """
        me: Sizzling Soloist
        me hand: 2 Memnite
        opp: Craw Wurm; Hill Giant
        cast Memnite -> Craw Wurm
        cast Memnite -> Hill Giant
        attack Sizzling Soloist | Craw Wurm cant block Sizzling Soloist
        = opp life 17
    """,
    "Glyph of Delusion": """
        me: Wall of Stone
        opp: Craw Wurm; Hill Giant
        me hand: Glyph of Delusion
        start: opp main
        opp attack Craw Wurm; Hill Giant | Wall of Stone blocks Craw Wurm
        = cast Glyph of Delusion targets Wall of Stone
        cast Glyph of Delusion -> Wall of Stone; Craw Wurm
        = Craw Wurm glyph 6
        to my main
        to opp main
        = Craw Wurm tapped
        = Hill Giant untapped
        = Craw Wurm glyph 5
    """,
    "Winter's Chill": """
        me hand: Winter's Chill
        me lands: 1 Snow-Covered Island; 1 Snow-Covered Plains; 4 Island
        opp: Hill Giant; Craw Wurm
        opp lands: 1 Plains
        start: opp main
        opp attack Hill Giant; Craw Wurm ...
        cast Winter's Chill -> 2; Hill Giant; Craw Wurm; yes
        to opp main2
        = me life 14
        = opp board Hill Giant
    """,
    "Winter's Chill paid in full": """
        me hand: Winter's Chill
        me lands: 1 Snow-Covered Island; 4 Island
        opp: Hill Giant
        opp lands: 2 Plains
        start: opp main
        opp attack Hill Giant ...
        cast Winter's Chill -> 1; Hill Giant; yes
        to opp main2
        = me life 17
        = opp board Hill Giant
    """,
    "Feather, Radiant Arbiter": """
        me: Feather, Radiant Arbiter; Hill Giant; Memnite; Grizzly Bears
        me hand: Giant Growth
        me lands: 1 Forest; 4 Plains
        cast Giant Growth -> Feather, Radiant Arbiter; Hill Giant; Memnite; yes
        = Feather, Radiant Arbiter 7/6
        = Hill Giant 6/6
        = Memnite 4/4
        = Grizzly Bears 2/2
        = me untapped 0
    """,
    "Ice Cave": """
        me: Ice Cave
        me hand: Shock
        opp lands: 1 Mountain
        cast Shock -> opp; yes
        = opp life 20
        = opp untapped 0
        = me graveyard Shock
    """,
    "Ice Cave, not paid": """
        me: Ice Cave
        me hand: Shock
        opp lands: 1 Island
        cast Shock -> opp
        = opp life 18
    """,
    "Ice Cave and X": """
        me: Ice Cave
        opp hand: Blaze
        me lands: 3 Mountain
        start: opp main
        opp cast Blaze -> 3; me
        = me life 17
        = me untapped 3
    """,
    "Muck Drubb": """
        me: Memnite
        me hand: Muck Drubb
        opp hand: Shock
        start: opp main
        opp cast Shock -> Memnite ...
        cast Muck Drubb
        = me board Memnite; Muck Drubb
        = Muck Drubb damage 2
    """,
    "Marshland Bloodcaster": """
        me: Marshland Bloodcaster
        me hand: Craw Wurm; Hill Giant
        me lands: 2 Swamp
        activate Marshland Bloodcaster
        cast Craw Wurm
        = me life 14
        = me cant cast Hill Giant
        = me board Craw Wurm; Marshland Bloodcaster
    """,
    "Marshland Bloodcaster in a turn without a spell": """
        me: Marshland Bloodcaster
        me hand: Craw Wurm
        me lands: 2 Swamp
        activate Marshland Bloodcaster
        to opp main
        to my main
        = me cant cast Craw Wurm
    """,
    "Rootwater Shaman": """
        me: Rootwater Shaman
        me hand: Holy Strength; Wild Growth; Hill Giant
        start: opp main
        = me can cast Holy Strength
        = me cant cast Wild Growth
        = me cant cast Hill Giant
    """,
    "Swirl the Mists": """
        me hand: Swirl the Mists; Doom Blade
        opp: Black Knight; White Knight; Hill Giant
        cast Swirl the Mists -> red
        = cast Doom Blade targets Black Knight; White Knight
    """,
    "Street Spasm": """
        me hand: Street Spasm
        me lands: 6 Mountain
        me: Goblin Piker
        opp: Hill Giant; Serra Angel; Memnite
        cast Street Spasm -> alt 3; 2
        = opp graveyard Memnite
        = Hill Giant damage 2
        = Serra Angel damage 0
        = Goblin Piker damage 0
        = me untapped 0
    """,
    "Lantern Flare": """
        me hand: 2 Lantern Flare
        me: Memnite; Hill Giant
        opp: Craw Wurm; Serra Angel
        cast Lantern Flare -> Craw Wurm
        = Craw Wurm damage 2
        = me life 22
        cast Lantern Flare -> alt 2; 4; Serra Angel
        = opp graveyard Serra Angel
        = me life 26
    """,
    "Light Up the Night": """
        me hand: 2 Light Up the Night
        opp: Hill Giant
        cast Light Up the Night -> 2; Hill Giant
        = opp graveyard Hill Giant
        cast Light Up the Night -> 2; opp
        = opp life 18
    """,
    "Light Up the Night again": """
        me graveyard: Light Up the Night
        me: Jace Beleren (loyalty 3)
        cast Light Up the Night -> 3; opp
        = opp life 17
        = me graveyard Jace Beleren
        = me exile Light Up the Night
        = me untapped 16
    """,
    "Uphill Battle": """
        me: Uphill Battle
        opp hand: Hill Giant; Raise the Alarm; Dryad Arbor
        me hand: Memnite
        cast Memnite
        = Memnite untapped
        to opp main
        opp cast Hill Giant
        = Hill Giant tapped
        opp play Dryad Arbor
        = Dryad Arbor tapped
        opp cast Raise the Alarm
        = Soldier untapped
    """,
    "Land Equilibrium": """
        me: Land Equilibrium
        me lands: 2 Island
        opp hand: Mountain
        opp lands: 2 Forest
        start: opp main
        opp play Mountain -> Mountain
        = opp graveyard Mountain
        = opp untapped 2
    """,
    "Land Equilibrium with fewer": """
        me: Land Equilibrium
        me lands: 3 Island
        opp hand: Mountain
        opp lands: 2 Forest
        start: opp main
        opp play Mountain
        = opp untapped 3
    """,
    "Esix, Fractal Bloom": """
        me: Esix, Fractal Bloom
        me hand: 2 Raise the Alarm
        opp: Hill Giant
        cast Raise the Alarm -> yes; Hill Giant
        = me count Hill Giant 2
        cast Raise the Alarm
        = me count Soldier 2
    """,
    "Dominion Saboteur": """
        me hand: Dominion Saboteur
        opp: Isamaru, Hound of Konda (+1/+1 2) (charge 1)
        cast Dominion Saboteur -> yes; Isamaru, Hound of Konda
        = my Isamaru, Hound of Konda 4/4
        = my Isamaru, Hound of Konda charge 1
        = my Isamaru, Hound of Konda isnt legendary
    """,
    "Dominion Saboteur as something of size 0": """
        me hand: Dominion Saboteur
        opp: Walking Ballista (+1/+1 3)
        cast Dominion Saboteur -> yes; Walking Ballista
        = my Walking Ballista 3/3
    """,
    "Zygon Infiltrator": """
        me: Zygon Infiltrator
        opp: Craw Wurm
        opp hand: Twiddle
        activate Zygon Infiltrator -> Craw Wurm
        = opp's Craw Wurm tapped
        = opp's Craw Wurm stun 1
        = my Craw Wurm 6/4
        to opp main
        = my Craw Wurm 6/4
        opp cast Twiddle -> opp's Craw Wurm; untap
        = Zygon Infiltrator 3/2
    """,
    "Sands of Time": """
        me: Sands of Time; Hill Giant (tapped); Memnite
        opp: Craw Wurm (tapped)
        me lands: 3 Island
        start: my upkeep
        to my main
        = Hill Giant untapped
        = Memnite tapped
        = me untapped 0
        = Craw Wurm tapped
    """,
    "Infernal Denizen": """
        me: Infernal Denizen; Hill Giant
        me lands: 1 Swamp; 1 Island
        start: my upkeep
        to my main -> opp; Hill Giant
        = Infernal Denizen tapped
        = me board Infernal Denizen
        = opp board Hill Giant
        = me untapped 1
    """,
    "Infernal Denizen with Swamps": """
        me: Infernal Denizen
        opp: Hill Giant
        me lands: 3 Swamp
        start: my upkeep
        to my main
        = Infernal Denizen untapped
        = me untapped 1
        activate Infernal Denizen -> Hill Giant
        = me board Hill Giant; Infernal Denizen
    """,
    "Oath of Lim-Dûl": """
        me: Oath of Lim-Dûl; Hill Giant; Memnite
        me lands: 1 Mountain
        me hand: 2 Lightning Bolt
        cast Lightning Bolt -> me; yes; Hill Giant; Memnite
        = me hand none
        = me board Oath of Lim-Dûl
        = me untapped 0
        = me life 17
    """,
    "Fastbond": """
        me: Fastbond
        me hand: 3 Mountain
        play Mountain
        = me life 20
        play Mountain
        = me life 19
        play Mountain
        = me life 18
    """,
    "Faces of the Past": """
        me: Faces of the Past
        me hand: 2 Murder
        opp: Hill Giant; Hill Giant (tapped); Goblin Piker; Goblin Guide (tapped)
        cast Murder -> Goblin Piker; untap
        = Goblin Guide untapped
    """,
    "Faces of the Past, tapping": """
        me: Faces of the Past; Goblin Guide; Memnite
        me hand: Murder
        opp: Goblin Piker
        cast Murder -> Goblin Piker; tap
        = Goblin Guide tapped
        = Memnite untapped
    """,
    "False Cure": """
        me hand: False Cure; Healing Salve
        cast False Cure
        cast Healing Salve -> mode 1; opp
        = opp life 17
    """,
    "Halfdane": """
        me: Halfdane
        opp: Craw Wurm
        start: my upkeep
        to my main -> Craw Wurm
        = Halfdane 6/4
        to opp main
        = Halfdane 6/4
        to my upkeep
        = Halfdane 6/4
    """,
    "The Guardian of Forever": """
        me: The Guardian of Forever; Hill Giant
        activate The Guardian of Forever
        = me graveyard Hill Giant
        to opp upkeep
        = me board Hill Giant; The Guardian of Forever
    """,
    "Dancing Sword": """
        me: Hill Giant; Dancing Sword (on Hill Giant)
        me hand: Murder
        = Hill Giant 5/4
        cast Murder -> Hill Giant; yes
        = Dancing Sword 2/1
        = Dancing Sword has flying
        = Dancing Sword has ward
        = Dancing Sword isnt Equipment
    """,
    "Glamer Spinners": """
        opp: Hill Giant; Memnite
        me hand: Glamer Spinners; Holy Strength
        cast Holy Strength -> Hill Giant
        cast Glamer Spinners -> Hill Giant; Memnite
        = Hill Giant 3/3
        = Memnite 2/3
    """,
    "Gilt-Leaf Winnower": """
        me hand: Gilt-Leaf Winnower
        opp: Hill Giant; Craw Wurm; Goblin Piker; Llanowar Elves; Wall of Stone
        cast Gilt-Leaf Winnower -> Craw Wurm; yes
        = opp graveyard Craw Wurm
    """,
    "Eon Frolicker": """
        me hand: Eon Frolicker
        opp: Hill Giant
        opp hand: Shock
        cast Eon Frolicker
        to opp main
        opp attack Hill Giant
        = me life 20
    """,
    "Hankyu": """
        me: Hill Giant; Hankyu (on Hill Giant) (aim 2)
        activate Hill Giant #2 -> opp
        = opp life 18
        = Hankyu aim 0
    """,
    "Hankyu aims": """
        me: Hill Giant; Hankyu (on Hill Giant)
        activate Hill Giant
        = Hankyu aim 1
        = Hill Giant tapped
    """,
    "Whims of the Fates": """
        me hand: Whims of the Fates
        me: Hill Giant; Memnite; Sol Ring
        me lands: 6 Mountain
        opp lands: none
        opp: none
        cast Whims of the Fates -> Hill Giant; Memnite
        = me hand none
    """,
    "Scheming Fence": """
        me hand: Scheming Fence
        opp: Rod of Ruin
        cast Scheming Fence -> Rod of Ruin
        = opp cant activate Rod of Ruin
        to opp main
        to my main
        activate Scheming Fence -> opp
        = opp life 19
    """,
    "Storyweave": """
        me hand: Storyweave; 2 Courser of Kruphix
        me: The Eldest Reborn (lore 1)
        cast Storyweave
        = me graveyard Storyweave; The Eldest Reborn
        cast Courser of Kruphix
        = Courser of Kruphix 4/6
    """,
    "Aradesh, the Founder": """
        me: Aradesh, the Founder (+1/+1 3); Hill Giant; Memnite
        attack Aradesh, the Founder; Memnite -> yes
        = Aradesh, the Founder has double strike
        = Memnite lacks double strike
        = Hill Giant tapped
        = opp life 5
        = me hand Wastes
    """,
    "Urgent Necropsy": """
        me hand: Urgent Necropsy
        me graveyard: Craw Wurm; Hill Giant; Memnite
        opp: Hill Giant; Glorious Anthem
        cast Urgent Necropsy -> Hill Giant; Glorious Anthem; Craw Wurm; Hill Giant
        = opp board none
        = me exile Craw Wurm; Hill Giant
        = me graveyard Memnite; Urgent Necropsy
    """,
    "Mr. House, President and CEO": """
        me: Mr. House, President and CEO
        activate Mr. House, President and CEO
        = Mr. House, President and CEO tapped
    """,
}

KINDS = [
    "Alien",
    "Ally",
    "Angel",
    "Artificer",
    "Aura",
    "Beast",
    "Berserker",
    "Bird",
    "Borg",
    "Citizen",
    "Construct",
    "Demon",
    "Dinosaur",
    "Elemental",
    "Elf",
    "Equipment",
    "Faerie",
    "Forest",
    "Fractal",
    "Hellion",
    "Hero",
    "Horror",
    "Human",
    "Hydra",
    "Imp",
    "Island",
    "Merfolk",
    "Mountain",
    "Mutant",
    "Otter",
    "Plains",
    "Robot",
    "Rogue",
    "Saga",
    "Shaman",
    "Shapeshifter",
    "Soldier",
    "Spacecraft",
    "Survivor",
    "Swamp",
    "Treasure",
    "Vampire",
    "Wall",
    "Warlock",
    "Warrior",
    "Wizard",
    "Wolverine",
    "Zombie",
]

PARSER = Parser(KINDS)


@pytest.mark.parametrize("title", GAMES)
def test_games(title: str) -> None:
    play(title, GAMES[title], CARDS, PARSER)
