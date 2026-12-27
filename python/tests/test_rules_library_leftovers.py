"""What the last single cards between zones say, played.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest

import mtg_sim
from mtg_cards import Parser, Refused
from mtg_playtest import script
from mtg_sim import _native

#: Type, mana cost, power and toughness or loyalty, and text.
CARDS = {
    "Telemin Performance": (
        "Sorcery",
        "{3}{U}{U}",
        "",
        "Target opponent reveals cards from the top of their library until they reveal a creature card. "
        "That player puts all noncreature cards revealed this way into their graveyard, then you put the "
        "creature card onto the battlefield under your control.",
    ),
    "Shape Anew": (
        "Sorcery",
        "{3}{U}",
        "",
        "The controller of target artifact sacrifices it, then reveals cards from the top of their "
        "library until they reveal an artifact card. That player puts that card onto the battlefield, "
        "then shuffles all other cards revealed this way into their library.",
    ),
    "Write into Being": (
        "Sorcery",
        "{2}{U}",
        "",
        "Look at the top two cards of your library. Manifest one of those cards, then put the other on "
        "the top or bottom of your library.",
    ),
    "Three Wishes": (
        "Instant",
        "{1}{U}{U}",
        "",
        "Exile the top three cards of your library face down. You may look at those cards for as long as "
        "they remain exiled. Until your next turn, you may play those cards. At the beginning of your "
        "next upkeep, put any of those cards you didn't play into your graveyard.",
    ),
    "Impromptu Raid": (
        "Enchantment",
        "{3}{R/G}",
        "",
        "{2}{R/G}: Reveal the top card of your library. If it isn't a creature card, put it into your "
        "graveyard. Otherwise, put that card onto the battlefield. That creature gains haste. Sacrifice "
        "it at the beginning of the next end step.",
    ),
    "Harsh Deceiver": (
        "Creature — Spirit",
        "{3}{W}",
        "1/4",
        "{1}: Look at the top card of your library.\n"
        "{2}: Reveal the top card of your library. If it's a land card, untap this creature and it gets "
        "+1/+1 until end of turn. Activate only once each turn.",
    ),
    "Glacial Grasp": (
        "Instant",
        "{2}{U}",
        "",
        "Tap target creature. Its controller mills two cards. That creature doesn't untap during its "
        "controller's next untap step.\n"
        "Draw a card.",
    ),
    "Sheoldred's Restoration": (
        "Sorcery",
        "{3}{B}",
        "",
        "Kicker {2}{W}\n"
        "Return target creature card from your graveyard to the battlefield. If this spell was kicked, "
        "you gain life equal to that card's mana value. Otherwise, you lose that much life.\n"
        "Exile Sheoldred's Restoration.",
    ),
    "Heroic Return": (
        "Instant",
        "{5}{W}",
        "",
        "This spell costs {2} less to cast if a creature is attacking you.\n"
        "Return target creature card from your graveyard to the battlefield. If a Hero enters this way, "
        "it enters with two additional +1/+1 counters on it.",
    ),
    "Dose of Dawnglow": (
        "Instant",
        "{4}{B}",
        "",
        "Return target creature card from your graveyard to the battlefield. Then if it isn't your main "
        "phase, blight 2.",
    ),
    "Serene Remembrance": (
        "Sorcery",
        "{G}",
        "",
        "Shuffle Serene Remembrance and up to three target cards from a single graveyard into their "
        "owners' libraries.",
    ),
    "Rise from the Wreck": (
        "Sorcery",
        "{2}{G}",
        "",
        "Return up to one target creature card, up to one target Mount card, up to one target Vehicle "
        "card, and up to one target creature card with no abilities from your graveyard to your hand.",
    ),
    "Relive the Past": (
        "Sorcery",
        "{5}{G}{W}",
        "",
        "Return up to one target artifact card, up to one target land card, and up to one target non-Aura"
        " enchantment card from your graveyard to the battlefield. They are 5/5 Elemental creatures in "
        "addition to their other types.",
    ),
    "Custodi Soulcaller": (
        "Creature — Human Cleric",
        "{1}{W}{W}",
        "1/2",
        "Melee\n"
        "Whenever this creature attacks, return target creature card with mana value X or less from your "
        "graveyard to the battlefield, where X is the number of players you attacked this combat.",
    ),
    "Shadows' Verdict": (
        "Sorcery",
        "{3}{B}{B}",
        "",
        "Exile all creatures and planeswalkers with mana value 3 or less from the battlefield and all "
        "creature and planeswalker cards with mana value 3 or less from all graveyards.",
    ),
    "Waste Management": (
        "Instant",
        "{2}{B}",
        "",
        "Kicker {3}{B}\n"
        "Exile up to two target cards from a single graveyard. If this spell was kicked, instead exile "
        "target player's graveyard. Create a 2/2 black Rogue creature token for each creature card exiled"
        " this way.",
    ),
    "Dimensional Breach": (
        "Sorcery",
        "{5}{W}{W}",
        "",
        "Exile all permanents. For as long as any of those cards remain exiled, at the beginning of each "
        "player's upkeep, that player returns one of the exiled cards they own to the battlefield.",
    ),
    "Elephant Resurgence": (
        "Sorcery",
        "{1}{G}",
        "",
        "Each player creates a green Elephant creature token. Those creatures have \"This token's power "
        "and toughness are each equal to the number of creature cards in its controller's graveyard.\"",
    ),
    "Ethereal Forager": (
        "Creature — Elemental Whale",
        "{4}{U}{U}",
        "3/3",
        "Delve\n"
        "Flying\n"
        "Whenever this creature attacks, you may return an instant or sorcery card exiled with this "
        "creature to its owner's hand.",
    ),
    "Liberated Livestock": (
        "Creature — Cat Bird Ox",
        "{5}{W}",
        "4/6",
        "When this creature dies, create a 1/1 white Cat creature token with lifelink, a 1/1 white Bird "
        "creature token with flying, and a 2/4 white Ox creature token. For each of those tokens, you may"
        " put an Aura card from your hand and/or graveyard onto the battlefield attached to it.",
    ),
    "Reversal of Fortune": (
        "Sorcery",
        "{4}{R}{R}",
        "",
        "Target opponent reveals their hand. You may copy an instant or sorcery card in it. If you do, "
        "you may cast the copy without paying its mana cost.",
    ),
    "Azra Bladeseeker": (
        "Creature — Azra Warrior",
        "{2}{R}",
        "3/2",
        "When this creature enters, each player on your team may discard a card, then each player who "
        "discarded a card this way draws a card.",
    ),
    "Phosphorescent Feast": (
        "Sorcery",
        "{2}{G}{G}{G}",
        "",
        "Chroma — Reveal any number of cards in your hand. You gain 2 life for each green mana symbol in "
        "those cards' mana costs.",
    ),
    "Flunk": (
        "Instant",
        "{1}{B}",
        "",
        "Target creature gets -X/-X until end of turn, where X is 7 minus the number of cards in that "
        "creature's controller's hand.",
    ),
    "Plagiarize": (
        "Instant",
        "{3}{U}",
        "",
        "Until end of turn, if target player would draw a card, instead that player skips that draw and "
        "you draw a card.",
    ),
    "April O'Neil, Hacktivist": (
        "Legendary Creature — Human Scientist",
        "{3}{U}",
        "1/5",
        "At the beginning of your end step, draw a card for each card type among spells you've cast this "
        "turn.",
    ),
    "First Family": (
        "Instant",
        "{2}{G}{U}",
        "",
        "You draw X cards and gain X life, where X is the number of colors among permanents you control "
        "and spells you've cast this turn.",
    ),
    "Hallowed Respite": (
        "Sorcery",
        "{W}{U}",
        "",
        "Exile target nonlegendary creature, then return it to the battlefield under its owner's control."
        " If it entered under your control, put a +1/+1 counter on it. Otherwise, tap it.\n"
        "Flashback {1}{W}{U}",
    ),
    "Cut the Tethers": (
        "Sorcery",
        "{2}{U}{U}",
        "",
        "For each Spirit, return it to its owner's hand unless that player pays {3}.",
    ),
    "Omen of Fire": (
        "Instant",
        "{3}{R}{R}",
        "",
        "Return all Islands to their owners' hands. Each player sacrifices a Plains or a white permanent "
        "of their choice for each white permanent they control.",
    ),
    "Barrin's Unmaking": (
        "Instant",
        "{1}{U}",
        "",
        "Return target permanent to its owner's hand if that permanent shares a color with the most "
        "common color among all permanents or a color tied for most common.",
    ),
    "Zimone's Hypothesis": (
        "Instant",
        "{3}{U}{U}",
        "",
        "You may put a +1/+1 counter on a creature. Then choose odd or even. Return each creature with "
        "power of the chosen quality to its owner's hand.",
    ),
    "Guinan, Ancient Advisor": (
        "Legendary Creature — El-Aurian Advisor",
        "{2}{W}",
        "1/4",
        "{1}, {T}: Put a +1/+1 counter on each creature you control that entered this turn. If you put "
        "two or more +1/+1 counters on creatures this way, draw a card.",
    ),
    "Undercity Upheaval": (
        "Sorcery",
        "{1}{G}{G}",
        "",
        "Undergrowth — Distribute X +1/+1 counters among any number of target creatures you control, "
        "where X is the number of creature cards in your graveyard as you cast this spell. Creatures you "
        "control gain vigilance until end of turn.",
    ),
    "Dimir Strandcatcher": (
        "Creature — Faerie Rogue",
        "{2}{U/B}{U/B}",
        "3/3",
        "Flying\n"
        "Whenever you attack, surveil X, where X is the number of opponents being attacked.\n"
        "At the beginning of each end step, if three or more cards were put into your graveyard from "
        "anywhere other than the battlefield this turn, draw a card.",
    ),
    "Outlaw Stitcher": (
        "Creature — Human Warlock",
        "{3}{U}",
        "1/4",
        "When this creature enters, create a 2/2 blue and black Zombie Rogue creature token, then put two"
        " +1/+1 counters on that token for each spell you've cast this turn other than the first.\n"
        "Plot {4}{U}",
    ),
    "Force of Rage": (
        "Instant",
        "{1}{R}{R}",
        "",
        "If it's not your turn, you may exile a red card from your hand rather than pay this spell's mana"
        " cost.\n"
        "Create two 3/1 red Elemental creature tokens with trample and haste. Sacrifice those tokens at "
        "the beginning of your next upkeep.",
    ),
    "Scorching Lava": (
        "Instant",
        "{1}{R}",
        "",
        "Kicker {R}\n"
        "Scorching Lava deals 2 damage to any target. If this spell was kicked, that creature can't be "
        "regenerated this turn and if it would die this turn, exile it instead.",
    ),
    "Words of War": (
        "Enchantment",
        "{2}{R}",
        "",
        "{1}: The next time you would draw a card this turn, this enchantment deals 2 damage to any "
        "target instead.",
    ),
    "Zimone, Mystery Unraveler": (
        "Legendary Creature — Human Wizard",
        "{2}{G}{U}",
        "3/3",
        "Landfall — Whenever a land you control enters, manifest dread if this is the first time this "
        "ability has resolved this turn. Otherwise, you may turn a permanent you control face up.",
    ),
    "Hallowed Moonlight": (
        "Instant",
        "{1}{W}",
        "",
        "Until end of turn, if a creature would enter and it wasn't cast, exile it instead.\n"
        "Draw a card.",
    ),
    "The Five Doctors": (
        "Sorcery",
        "{5}{G}",
        "",
        "Kicker {5}\n"
        "Search your library and/or graveyard for up to five Doctor cards, reveal them, and put them into"
        " your hand. If you search your library this way, shuffle. If this spell was kicked, put those "
        "cards onto the battlefield instead of putting them into your hand.",
    ),
    "Nahiri's Lithoforming": (
        "Sorcery",
        "{X}{R}{R}",
        "",
        "Sacrifice X lands. For each land sacrificed this way, draw a card. You may play X additional "
        "lands this turn. Lands you control enter tapped this turn.",
    ),
    "Memory Vampire": (
        "Creature — Vampire Detective",
        "{4}{U}{B}",
        "4/4",
        "Flying\n"
        "Whenever this creature deals combat damage to a player, any number of target players each mill "
        "that many cards. Then you may collect evidence 9. When you do, you may cast target nonland card "
        "from defending player's graveyard without paying its mana cost.",
    ),
    "West Wind Avatar": (
        "Creature — Cat Spirit Avatar",
        "{5}{G}{G}",
        "7/7",
        "Trample\n"
        "Whenever this creature enters or attacks, you may sacrifice a token or a land. If you do, you "
        "gain 3 life.\n"
        "Disappear — At the beginning of your end step, if a permanent left the battlefield under your "
        "control this turn, draw a card.",
    ),
    "Reins of the Vinesteed": (
        "Enchantment — Aura",
        "{3}{G}",
        "",
        "Enchant creature\n"
        "Enchanted creature gets +2/+2.\n"
        "When enchanted creature dies, you may return this card from your graveyard to the battlefield "
        "attached to a creature that shares a creature type with that creature.",
    ),
    "Paroxysm": (
        "Enchantment — Aura",
        "{1}{R}",
        "",
        "Enchant creature\n"
        "At the beginning of the upkeep of enchanted creature's controller, that player reveals the top "
        "card of their library. If that card is a land card, destroy that creature. Otherwise, it gets "
        "+3/+3 until end of turn.",
    ),
    "Yannik, Scavenging Sentinel": (
        "Legendary Creature — Hyena Beast",
        "{2}{G}{W}",
        "3/3",
        "Partner with Nikara, Lair Scavenger\n"
        "Vigilance\n"
        "When Yannik enters, exile another creature you control until Yannik leaves the battlefield. When"
        " you do, distribute X +1/+1 counters among any number of target creatures, where X is the exiled"
        " creature's power.",
    ),
    "Lara Croft, Tomb Raider": (
        "Legendary Creature — Human Ranger",
        "{G}{U}{R}",
        "3/4",
        "First strike, reach\n"
        "Whenever Lara Croft attacks, exile up to one target legendary artifact card or legendary land "
        "card from a graveyard and put a discovery counter on it. You may play a card from exile with a "
        "discovery counter on it this turn.\n"
        "Raid — At end of combat on your turn, if you attacked this turn, create a Treasure token.",
    ),
    "Suppress": (
        "Sorcery",
        "{2}{B}",
        "",
        "Target player exiles all cards from their hand face down. At the beginning of the end step of "
        "that player's next turn, that player returns those cards to their hand.",
    ),
    "Kav Landseeker": (
        "Creature — Kavu Soldier",
        "{3}{R}",
        "4/3",
        "Menace\n"
        "When this creature enters, create a Lander token. At the beginning of the end step on your next "
        "turn, sacrifice that token.",
    ),
    "Thunderblade Charge": (
        "Sorcery",
        "{1}{R}{R}",
        "",
        "Thunderblade Charge deals 3 damage to any target.\n"
        "Whenever one or more creatures you control deal combat damage to a player, if this card is in "
        "your graveyard, you may pay {2}{R}{R}{R}. If you do, you may cast it without paying its mana "
        "cost.",
    ),
    "Summoning Trap": (
        "Instant — Trap",
        "{4}{G}{G}",
        "",
        "If a creature spell you cast this turn was countered by a spell or ability an opponent "
        "controlled, you may pay {0} rather than pay this spell's mana cost.\n"
        "Look at the top seven cards of your library. You may put a creature card from among them onto "
        "the battlefield. Put the rest on the bottom of your library in any order.",
    ),
    "Glimpse the Cosmos": (
        "Sorcery",
        "{1}{U}",
        "",
        "Look at the top three cards of your library. Put one of them into your hand and the rest on the "
        "bottom of your library in any order.\n"
        "As long as you control a Giant, you may cast this card from your graveyard by paying {U} rather "
        "than paying its mana cost. If you cast this card this way and it would be put into your "
        "graveyard, exile it instead.",
    ),
    "Ulamog's Despoiler": (
        "Creature — Eldrazi Processor",
        "{6}",
        "5/5",
        "As this creature enters, you may put two cards your opponents own from exile into their owners' "
        "graveyards. If you do, this creature enters with four +1/+1 counters on it.",
    ),
    "Arcane Artisan": (
        "Creature — Human Wizard",
        "{2}{U}",
        "0/3",
        "{2}{U}, {T}: Target player draws a card, then exiles a card from their hand. If a creature card "
        "is exiled this way, that player creates a token that's a copy of that card.\n"
        "When this creature leaves the battlefield, exile all tokens created with it at the beginning of "
        "the next end step.",
    ),
    "Dance of Many": (
        "Enchantment",
        "{U}{U}",
        "",
        "When this enchantment enters, create a token that's a copy of target nontoken creature.\n"
        "When this enchantment leaves the battlefield, exile the token.\n"
        "When the token leaves the battlefield, sacrifice this enchantment.\n"
        "At the beginning of your upkeep, sacrifice this enchantment unless you pay {U}{U}.",
    ),
    "Diabolic Servitude": (
        "Enchantment",
        "{3}{B}",
        "",
        "When this enchantment enters, return target creature card from your graveyard to the "
        "battlefield.\n"
        "When the creature put onto the battlefield with this enchantment dies, exile it and return this "
        "enchantment to its owner's hand.\n"
        "When this enchantment leaves the battlefield, exile the creature put onto the battlefield with "
        "this enchantment.",
    ),
    "Soulflayer": (
        "Creature — Demon",
        "{4}{B}{B}",
        "4/4",
        "Delve\n"
        "If a creature card with flying was exiled with this creature's delve ability, this creature has "
        "flying. The same is true for first strike, double strike, deathtouch, haste, hexproof, "
        "indestructible, lifelink, reach, trample, and vigilance.",
    ),
    "Korvold, Gleeful Glutton": (
        "Legendary Creature — Dragon Noble",
        "{5}{B}{R}{G}",
        "4/4",
        "This spell costs {1} less to cast for each card type among permanents you've sacrificed this "
        "turn.\n"
        "Flying, trample, haste\n"
        "Whenever Korvold deals combat damage to a player, put X +1/+1 counters on Korvold and draw X "
        "cards, where X is the number of permanent types among cards in your graveyard.",
    ),
    "Dark Intimations": (
        "Sorcery",
        "{2}{U}{B}{R}",
        "",
        "Each opponent sacrifices a creature or planeswalker of their choice, then discards a card. You "
        "return a creature or planeswalker card from your graveyard to your hand, then draw a card.\n"
        "When you cast a Bolas planeswalker spell, exile this card from your graveyard. That planeswalker"
        " enters with an additional loyalty counter on it.",
    ),
    "Norn's Decree": (
        "Enchantment",
        "{2}{W}",
        "",
        "Whenever one or more creatures an opponent controls deal combat damage to you, that opponent "
        "gets a poison counter.\n"
        "Whenever a player attacks, if one or more players being attacked are poisoned, the attacking "
        "player draws a card.",
    ),
    "Carrionette": (
        "Creature — Skeleton",
        "{1}{B}",
        "1/1",
        "{2}{B}{B}: Exile this card and target creature unless that creature's controller pays {2}. "
        "Activate only if this card is in your graveyard.",
    ),
    "Hazezon Tamar": (
        "Legendary Creature — Human Warrior",
        "{4}{R}{G}{W}",
        "2/4",
        "When Hazezon enters, create X 1/1 Sand Warrior creature tokens that are red, green, and white at"
        " the beginning of your next upkeep, where X is the number of lands you control at that time.\n"
        "When Hazezon leaves the battlefield, exile all Sand Warriors.",
    ),
    "Indominus Rex, Alpha": (
        "Legendary Creature — Dinosaur Mutant",
        "{1}{U/B}{U/B}{G}{G}",
        "6/6",
        "As Indominus Rex enters, discard any number of creature cards. It enters with a flying counter "
        "on it if a card discarded this way has flying. The same is true for first strike, double strike,"
        " deathtouch, hexproof, haste, indestructible, lifelink, menace, reach, trample, and vigilance.\n"
        "When Indominus Rex enters, draw a card for each counter on it.",
    ),
    "Hold for Ransom": (
        "Enchantment — Aura",
        "{1}{W}",
        "",
        "Enchant creature\n"
        "Enchanted creature can't attack or block and has \"{7}: Hold for Ransom's controller sacrifices "
        'it and draws a card. Activate only as a sorcery."',
    ),
    "Viral Spawning": (
        "Sorcery",
        "{2}{G}",
        "",
        "Create a 3/3 green Phyrexian Beast creature token with toxic 1.\n"
        "Corrupted — As long as an opponent has three or more poison counters and this card is in your "
        "graveyard, it has flashback {2}{G}.",
    ),
    "Genju of the Falls": (
        "Enchantment — Aura",
        "{U}",
        "",
        "Enchant Island\n"
        "{2}: Enchanted Island becomes a 3/2 blue Spirit creature with flying until end of turn. It's "
        "still a land.\n"
        "When enchanted Island is put into a graveyard, you may return this card from your graveyard to "
        "your hand.",
    ),
    "Genju of the Cedars": (
        "Enchantment — Aura",
        "{G}",
        "",
        "Enchant Forest\n"
        "{2}: Enchanted Forest becomes a 4/4 green Spirit creature until end of turn. It's still a land.\n"
        "When enchanted Forest is put into a graveyard, you may return this card from your graveyard to "
        "your hand.",
    ),
    "First Contact": (
        "Instant",
        "{1}{G}",
        "",
        "Mill four cards. You may put a permanent card from among them into your hand. If this spell is "
        "the first spell you've cast this game, you gain 2 life.",
    ),
    "Genju of the Fens": (
        "Enchantment — Aura",
        "{B}",
        "",
        "Enchant Swamp\n"
        '{2}: Until end of turn, enchanted Swamp becomes a 2/2 black Spirit creature with "{B}: This '
        "creature gets +1/+1 until end of turn.\" It's still a land.\n"
        "When enchanted Swamp is put into a graveyard, you may return this card from your graveyard to "
        "your hand.",
    ),
    "Genju of the Fields": (
        "Enchantment — Aura",
        "{W}",
        "",
        "Enchant Plains\n"
        '{2}: Until end of turn, enchanted Plains becomes a 2/5 white Spirit creature with "Whenever this'
        " creature deals damage, its controller gains that much life.\" It's still a land.\n"
        "When enchanted Plains is put into a graveyard, you may return this card from your graveyard to "
        "your hand.",
    ),
    "Lady Loki, Agent of Chaos": (
        "Legendary Creature — God Sorcerer Villain",
        "{5}{R}",
        "5/5",
        "Whenever you cast your first instant, sorcery, or Villain spell each turn, exile it, then exile "
        "cards from the top of your library until you exile a nonland card. Lady Loki deals damage to "
        "each opponent equal to the difference between that spell's mana value and that nonland card's "
        "mana value. You may cast that card without paying its mana cost.",
    ),
    "Cavernous Maw": (
        "Land — Cave",
        "",
        "",
        "{T}: Add {C}.\n"
        "{2}: This land becomes a 3/3 Elemental creature until end of turn. It's still a Cave land. "
        "Activate only if the number of other Caves you control plus the number of Cave cards in your "
        "graveyard is three or greater.",
    ),
    "Tasha Yar, Out of Time": (
        "Legendary Creature — Human Officer",
        "{1}{R}",
        "2/1",
        "Haste\n"
        "When Tasha Yar dies, exile the top card of your library. Until the end of your next turn, you "
        "may play that card.\n"
        "{2}{R}, Exile this card from your graveyard: Create a token that's a copy of this card. "
        "Sacrifice it at the beginning of the next end step. Activate only as a sorcery.",
    ),
    "Cycle of Life": (
        "Enchantment",
        "{1}{G}{G}",
        "",
        "Return this enchantment to its owner's hand: Target creature you cast this turn has base power "
        "and toughness 0/1 until your next upkeep. At the beginning of your next upkeep, put a +1/+1 "
        "counter on that creature.",
    ),
    "Tombstone Stairwell": (
        "World Enchantment",
        "{2}{B}{B}",
        "",
        "Cumulative upkeep {1}{B}\n"
        "At the beginning of each upkeep, if this enchantment is on the battlefield, each player creates "
        "a 2/2 black Zombie creature token with haste named Tombspawn for each creature card in their "
        "graveyard.\n"
        "At the beginning of each end step and when this enchantment leaves the battlefield, destroy all "
        "tokens created with this enchantment. They can't be regenerated.",
    ),
    "Next of Kin": (
        "Enchantment — Aura",
        "{2}{G}",
        "",
        "Enchant creature\n"
        "When enchanted creature dies, you may put a creature card you own with lesser mana value from "
        "your hand or from the command zone onto the battlefield. If you do, return this card to the "
        "battlefield attached to that creature at the beginning of the next end step.",
    ),
    "Fear of Abduction": (
        "Enchantment Creature — Nightmare",
        "{4}{W}{W}",
        "5/5",
        "As an additional cost to cast this spell, exile a creature you control.\n"
        "Flying\n"
        "When this creature enters, exile target creature an opponent controls.\n"
        "When this creature leaves the battlefield, put each card exiled with it into its owner's hand.",
    ),
    "Redemptor Dreadnought": (
        "Artifact Creature — Astartes Dreadnought",
        "{5}",
        "4/4",
        "Fallen Warrior — As an additional cost to cast this spell, you may exile a creature card from "
        "your graveyard.\n"
        "Trample\n"
        "Plasma Incinerator — Whenever this creature attacks, if a card is exiled with it, it gets +X/+X "
        "until end of turn, where X is the power of the exiled card.",
    ),
}

GAMES = {
    "telemin": """
        me hand: Telemin Performance
        opp library: Shock; Island; Hill Giant; Opt
        cast Telemin Performance -> opp
        = me board has Hill Giant
        = opp graveyard Shock; Island
        = opp library 31
    """,
    "telemin finds none": """
        me hand: Telemin Performance
        opp library: Shock
        cast Telemin Performance -> opp
        = me board none
        = opp library 0
    """,
    "shape anew": """
        me hand: Shape Anew
        opp: Ornithopter; Hill Giant
        opp library: Shock; Hill Giant; Memnite; Opt
        cast Shape Anew -> Ornithopter
        = opp board Hill Giant; Memnite
        = opp graveyard Ornithopter
        = opp library 33
    """,
    "shape anew takes only artifacts": """
        me hand: Shape Anew
        opp: Hill Giant
        = me cant cast Shape Anew
    """,
    "write into being": """
        me hand: Write into Being
        me library: Shock; Hill Giant; Opt
        cast Write into Being -> Hill Giant; Shock
        = me top Opt
        = me library 32
    """,
    "write leaves it": """
        me hand: Write into Being
        me library: Shock; Hill Giant; Opt
        cast Write into Being -> Hill Giant; none
        = me top Shock
    """,
    "wishes": """
        me hand: Three Wishes
        me library: Memnite; Shock; Ornithopter; Opt
        cast Three Wishes
        cast Memnite
        = me board Memnite
        to my upkeep
        = me graveyard Three Wishes; Shock; Ornithopter
        = me exile none
    """,
    "wishes over": """
        me hand: Three Wishes
        me library: Memnite; Shock; Ornithopter; Opt; Opt; Opt
        cast Three Wishes
        to opp main
        to my draw
        = me cant cast Memnite
    """,
    "raid": """
        me: Impromptu Raid
        me library: Hill Giant; Shock
        activate Impromptu Raid
        = me board has Hill Giant
        = Hill Giant has haste
        to opp upkeep
        = me graveyard Hill Giant
    """,
    "raid misses": """
        me: Impromptu Raid
        me library: Shock
        activate Impromptu Raid
        = me graveyard Shock
        = me board Impromptu Raid
    """,
    "deceiver": """
        me: Harsh Deceiver (tapped)
        me library: Island; Shock
        activate Harsh Deceiver #2
        = Harsh Deceiver 2/5
        = Harsh Deceiver untapped
        = me cant activate Harsh Deceiver #2
    """,
    "deceiver misses": """
        me: Harsh Deceiver (tapped)
        me library: Shock
        activate Harsh Deceiver #2
        = Harsh Deceiver 1/4
        = Harsh Deceiver tapped
    """,
    "grasp": """
        me hand: Glacial Grasp
        opp: Hill Giant
        cast Glacial Grasp -> Hill Giant
        = opp library 28
        = me library 29
        to opp main
        = Hill Giant tapped
        to my main
        to opp main
        = Hill Giant untapped
    """,
    "restoration": """
        me hand: Sheoldred's Restoration
        me graveyard: Hill Giant
        cast Sheoldred's Restoration -> Hill Giant
        = me life 16
        = me board Hill Giant
        = me exile Sheoldred's Restoration
    """,
    "restoration kicked": """
        me hand: Sheoldred's Restoration
        me graveyard: Hill Giant
        cast Sheoldred's Restoration -> kicked 2; Hill Giant
        = me life 24
    """,
    "heroic": """
        me hand: Heroic Return
        me graveyard: Hill Giant
        cast Heroic Return -> Hill Giant
        = Hill Giant 3/3
    """,
    "heroic hero": """
        me hand: Heroic Return
        me graveyard: Peter Parker
        cast Heroic Return -> Peter Parker
        = Peter Parker +1/+1 2
    """,
    "dose": """
        me hand: Dose of Dawnglow
        me graveyard: Hill Giant
        cast Dose of Dawnglow -> Hill Giant
        = Hill Giant 3/3
    """,
    "dose at another time": """
        me hand: Dose of Dawnglow
        me graveyard: Hill Giant
        start: opp main
        cast Dose of Dawnglow -> Hill Giant; Hill Giant
        = Hill Giant 1/1
    """,
    "remembrance": """
        me hand: Serene Remembrance
        opp graveyard: Shock; Opt; Hill Giant; Memnite
        cast Serene Remembrance -> Shock; Opt; Hill Giant
        = opp graveyard Memnite
        = opp library 33
        = me library 31
        = me graveyard none
    """,
    "wreck": """
        me hand: Rise from the Wreck
        me graveyard: Hill Giant; Smuggler's Copter; Memnite; Shock
        cast Rise from the Wreck -> Hill Giant; none; Smuggler's Copter; Memnite
        = me hand Hill Giant; Smuggler's Copter; Memnite
    """,
    "past": """
        me hand: Relive the Past
        me graveyard: Sol Ring; Island; Glorious Anthem; Shock
        cast Relive the Past -> Sol Ring; Island; Glorious Anthem
        = Sol Ring 6/6
        = Sol Ring is Elemental
        = Sol Ring is artifact
        = me board has Sol Ring; Glorious Anthem
    """,
    "soulcaller": """
        me: Custodi Soulcaller
        me graveyard: Llanowar Elves; Grizzly Bears
        attack Custodi Soulcaller -> Llanowar Elves
        = Custodi Soulcaller 2/3
        = me board has Llanowar Elves
        = me graveyard Grizzly Bears
    """,
    "verdict": """
        me hand: Shadows' Verdict
        me: Hill Giant; Memnite
        opp: Grizzly Bears; Sol Ring
        opp graveyard: Llanowar Elves; Shock; Air Elemental
        cast Shadows' Verdict
        = me board Hill Giant
        = opp board Sol Ring
        = opp graveyard Shock; Air Elemental
        = opp exile Grizzly Bears; Llanowar Elves
    """,
    "waste": """
        me hand: Waste Management
        opp graveyard: Hill Giant; Shock; Memnite
        cast Waste Management -> Hill Giant; Shock
        = opp graveyard Memnite
        = me count Rogue 1
    """,
    "waste kicked": """
        me hand: Waste Management
        opp graveyard: Hill Giant; Shock; Memnite
        cast Waste Management -> kicked 2; opp
        = opp graveyard none
        = me count Rogue 2
    """,
    "breach": """
        me hand: Dimensional Breach
        me lands: 7 Plains
        me: Hill Giant
        opp lands: 0 Island
        opp: Air Elemental
        cast Dimensional Breach
        = me board none
        = opp board none
        to opp upkeep
        = opp board Air Elemental
        = me board none
        to my upkeep -> Hill Giant
        = opp board Air Elemental
        = me board Hill Giant
    """,
    "elephants": """
        me hand: Elephant Resurgence
        me graveyard: Hill Giant; Memnite; Shock
        opp graveyard: Hill Giant
        cast Elephant Resurgence
        = me count Elephant 1
        = opp count Elephant 1
    """,
    "forager": """
        me hand: Ethereal Forager
        me graveyard: Shock; Hill Giant; Memnite; Island
        me lands: 2 Island
        cast Ethereal Forager
        = me board Ethereal Forager
        = me exile Hill Giant; Island; Memnite; Shock
        to opp main
        to my main
        attack Ethereal Forager -> Shock
        = me hand has Shock
    """,
    "livestock": """
        me: Liberated Livestock
        me hand: Murder; Holy Strength
        cast Murder -> Liberated Livestock; Holy Strength
        = me count Cat 1
        = me count Bird 1
        = me count Ox 1
        = me board has Holy Strength
        = me hand none
    """,
    "reversal": """
        me hand: Reversal of Fortune
        opp hand: Shock; Hill Giant
        cast Reversal of Fortune -> opp; Shock; Shock; opp
        = opp life 18
        = opp hand Shock; Hill Giant
    """,
    "reversal none": """
        me hand: Reversal of Fortune
        opp hand: Hill Giant
        cast Reversal of Fortune -> opp
        = opp life 20
    """,
    "azra": """
        me hand: Azra Bladeseeker; Shock
        me library: Opt
        cast Azra Bladeseeker -> yes
        = me graveyard Shock
        = me hand Opt
        = opp library 30
    """,
    "azra no": """
        me hand: Azra Bladeseeker; Shock
        cast Azra Bladeseeker -> no
        = me hand Shock
    """,
    "feast": """
        me hand: Phosphorescent Feast; Llanowar Elves; Shock; Overrun
        cast Phosphorescent Feast -> Llanowar Elves; Shock; Overrun
        = me life 28
    """,
    "flunk": """
        me hand: Flunk
        opp: Air Elemental; Hill Giant
        opp hand: 4 Shock
        cast Flunk -> Air Elemental
        = Air Elemental 1/1
    """,
    "flunk with many": """
        me hand: Flunk
        opp: Air Elemental
        opp hand: 8 Shock
        cast Flunk -> Air Elemental
        = Air Elemental 4/4
    """,
    "plagiarize": """
        me hand: Plagiarize; Opt
        opp hand: Divination
        start: opp main
        cast Plagiarize -> opp
        opp cast Divination
        = opp hand none
        = opp library 30
        = me library 28
    """,
    "april": """
        me: April O'Neil, Hacktivist
        me hand: Memnite; Shock; Hill Giant
        cast Memnite
        cast Shock -> opp
        cast Hill Giant
        to end
        = me library 27
    """,
    "april idle": """
        me: April O'Neil, Hacktivist
        to end
        = me library 30
    """,
    "family": """
        me hand: First Family; Shock
        me: Llanowar Elves; Air Elemental
        cast Shock -> opp
        cast First Family
        = me life 23
        = me library 27
    """,
    "respite": """
        me hand: Hallowed Respite
        me: Hill Giant
        cast Hallowed Respite -> Hill Giant
        = Hill Giant +1/+1 1
        = Hill Giant untapped
    """,
    "respite theirs": """
        me hand: Hallowed Respite
        opp: Hill Giant
        cast Hallowed Respite -> Hill Giant
        = Hill Giant tapped
        = Hill Giant 3/3
    """,
    "tethers": """
        me hand: Cut the Tethers
        me: Lantern Kami
        opp: Kami of Old Stone; Hill Giant
        cast Cut the Tethers -> no; yes
        = me hand Lantern Kami
        = opp board Kami of Old Stone; Hill Giant
    """,
    "omen": """
        me hand: Omen of Fire
        opp: Savannah Lions; Hill Giant
        opp lands: 2 Plains; 3 Island
        cast Omen of Fire -> Plains
        = opp hand 3 Island
        = opp graveyard Plains
        = opp board Savannah Lions; Hill Giant
    """,
    "unmaking": """
        me hand: Barrin's Unmaking
        opp: Hill Giant; Goblin Piker; Air Elemental
        cast Barrin's Unmaking -> Hill Giant
        = opp hand Hill Giant
    """,
    "unmaking misses": """
        me hand: Barrin's Unmaking
        opp: Hill Giant; Goblin Piker; Air Elemental
        cast Barrin's Unmaking -> Air Elemental
        = opp hand none
    """,
    "hypothesis": """
        me hand: Zimone's Hypothesis
        me: Memnite
        opp: Hill Giant; Air Elemental; Ornithopter
        cast Zimone's Hypothesis -> Memnite; mode 2
        = me board none
        = opp board Hill Giant
    """,
    "hypothesis odd": """
        me hand: Zimone's Hypothesis
        opp: Hill Giant; Air Elemental; Ornithopter
        cast Zimone's Hypothesis -> none; mode 1
        = opp board Air Elemental; Ornithopter
    """,
    "guinan": """
        me: Guinan, Ancient Advisor; Hill Giant
        me hand: Memnite; Ornithopter
        cast Memnite
        cast Ornithopter
        activate Guinan, Ancient Advisor
        = Memnite 2/2
        = Ornithopter 1/3
        = Hill Giant 3/3
        = me library 29
    """,
    "guinan one": """
        me: Guinan, Ancient Advisor
        me hand: Memnite
        cast Memnite
        activate Guinan, Ancient Advisor
        = Memnite 2/2
        = me library 30
    """,
    "upheaval": """
        me hand: Undercity Upheaval
        me: Hill Giant; Memnite
        me graveyard: Air Elemental; Grizzly Bears; Llanowar Elves; Shock
        cast Undercity Upheaval -> Hill Giant; Memnite; 2 to Hill Giant
        = Hill Giant +1/+1 2
        = Memnite +1/+1 1
        = Memnite has vigilance
    """,
    "strandcatcher": """
        me: Dimir Strandcatcher
        me library: Shock; Opt
        attack Dimir Strandcatcher -> Shock
        = me graveyard Shock
    """,
    "stitcher": """
        me hand: Memnite; Ornithopter; Outlaw Stitcher
        cast Memnite
        cast Ornithopter
        cast Outlaw Stitcher
        = me count Zombie 1
        = Zombie Rogue +1/+1 4
    """,
    "stitcher first": """
        me hand: Outlaw Stitcher
        cast Outlaw Stitcher
        = Zombie Rogue 2/2
    """,
    "rage": """
        me hand: Force of Rage
        cast Force of Rage
        = me count Elemental 2
        to opp main
        = me count Elemental 2
        to my upkeep
        = me count Elemental 0
    """,
    "lava": """
        me hand: Scorching Lava
        opp: Grizzly Bears
        cast Scorching Lava -> Grizzly Bears
        = opp graveyard Grizzly Bears
    """,
    "lava kicked": """
        me hand: Scorching Lava
        opp: Grizzly Bears
        cast Scorching Lava -> kicked 2; Grizzly Bears
        = opp exile Grizzly Bears
    """,
    "war": """
        me: Words of War
        me hand: Divination
        activate Words of War -> opp
        cast Divination
        = opp life 18
        = me library 29
    """,
    "zimone": """
        me: Zimone, Mystery Unraveler
        me hand: Island; Forest
        me library: Hill Giant; Shock; Opt
        play Island -> Hill Giant
        = me graveyard Shock
        = me library 31
    """,
    "moonlight": """
        me hand: Hallowed Moonlight; Reanimate; Raise the Alarm; Memnite
        me graveyard: Hill Giant
        cast Hallowed Moonlight
        cast Reanimate -> Hill Giant
        = me exile Hill Giant
        cast Raise the Alarm
        = me board none
        cast Memnite
        = me board Memnite
    """,
    "doctors": """
        me hand: The Five Doctors
        me library: The Twelfth Doctor; Shock; The Seventh Doctor
        me graveyard: The Ninth Doctor
        cast The Five Doctors -> The Twelfth Doctor; The Seventh Doctor; The Ninth Doctor
        = me hand The Twelfth Doctor; The Seventh Doctor; The Ninth Doctor
    """,
    "doctors kicked": """
        me hand: The Five Doctors
        me library: The Twelfth Doctor; Shock
        me graveyard: The Ninth Doctor
        cast The Five Doctors -> kicked 2; The Twelfth Doctor; none
        = me board The Twelfth Doctor
        = me graveyard The Ninth Doctor; The Five Doctors
    """,
    "lithoforming": """
        me hand: Nahiri's Lithoforming; 3 Wastes
        me lands: 8 Mountain
        cast Nahiri's Lithoforming -> 2; Mountain; Mountain
        = me library 28
        play Wastes
        play Wastes
        play Wastes
        = Wastes tapped
    """,
    "lithoforming for nothing": """
        me hand: Nahiri's Lithoforming; 2 Wastes
        me lands: 8 Mountain
        cast Nahiri's Lithoforming -> 0
        = me library 30
        play Wastes
        = me cant play Wastes
    """,
    "vampire": """
        me: Memory Vampire
        me graveyard: Air Elemental; Craw Wurm
        opp library: Hill Giant; Shock
        attack Memory Vampire -> opp; yes; Air Elemental; Craw Wurm; Hill Giant; Hill Giant
        = me board has Hill Giant
        = me exile Air Elemental; Craw Wurm
    """,
    "vampire alone": """
        me: Memory Vampire
        attack Memory Vampire -> opp
        = opp graveyard 4 Wastes
        = me board Memory Vampire
    """,
    "wind": """
        me: West Wind Avatar; Memnite
        attack West Wind Avatar -> yes; Island
        = me life 23
    """,
    "reins": """
        me: Hill Giant; Reins of the Vinesteed (on Hill Giant)
        opp: Frost Giant; Air Elemental
        me hand: Murder
        cast Murder -> Hill Giant; yes; Frost Giant
        = me board Reins of the Vinesteed
        = Frost Giant 6/6
    """,
    "reins without kin": """
        me: Hill Giant; Reins of the Vinesteed (on Hill Giant)
        opp: Air Elemental
        me hand: Murder
        cast Murder -> Hill Giant
        = me graveyard Hill Giant; Reins of the Vinesteed; Murder
    """,
    "paroxysm": """
        opp: Hill Giant; Paroxysm (on Hill Giant)
        opp library: Island
        to opp upkeep
        = opp graveyard Hill Giant; Paroxysm
    """,
    "paroxysm grows": """
        opp: Hill Giant; Paroxysm (on Hill Giant)
        opp library: Shock
        to opp upkeep
        = Hill Giant 6/6
    """,
    "yannik": """
        me hand: Yannik, Scavenging Sentinel; Murder
        me: Hill Giant; Memnite
        cast Yannik, Scavenging Sentinel -> opp; Hill Giant; Memnite; Yannik, Scavenging Sentinel; 2 to Memnite
        = me exile Hill Giant
        = Memnite 3/3
        = Yannik, Scavenging Sentinel 4/4
        cast Murder -> Yannik, Scavenging Sentinel
        = me board has Hill Giant
    """,
    "yannik alone": """
        me hand: Yannik, Scavenging Sentinel
        cast Yannik, Scavenging Sentinel
        = Yannik, Scavenging Sentinel 3/3
    """,
    "lara": """
        me: Lara Croft, Tomb Raider
        opp graveyard: Mox Amber; Sol Ring
        attack Lara Croft, Tomb Raider -> Mox Amber
        cast Mox Amber
        = me board has Mox Amber
    """,
    "suppress": """
        me hand: Suppress
        opp hand: Shock; Opt
        cast Suppress -> opp
        = opp hand none
        to opp main
        = opp hand Wastes
        to end
        = opp hand Shock; Opt; Wastes
    """,
    "landseeker": """
        me hand: Kav Landseeker
        cast Kav Landseeker
        = me count Lander 1
        to end
        to opp main
        = me count Lander 1
        to my main
        = me count Lander 1
        to end
        = me count Lander 0
    """,
    "charge": """
        me: Hill Giant
        me graveyard: Thunderblade Charge
        attack Hill Giant -> yes; Thunderblade Charge; opp
        = opp life 14
    """,
    "trap": """
        me hand: Summoning Trap; Hill Giant
        me lands: 4 Mountain
        me library: Craw Wurm; Shock
        opp hand: Counterspell
        opp lands: 2 Island
        = me cant cast Summoning Trap
        cast Hill Giant ...
        opp cast Counterspell -> Hill Giant
        cast Summoning Trap -> Craw Wurm
        = me board Craw Wurm
    """,
    "glimpse": """
        me: Hill Giant
        me graveyard: Glimpse the Cosmos
        me library: Shock; Opt; Memnite
        cast Glimpse the Cosmos -> Opt
        = me hand Opt
        = me exile Glimpse the Cosmos
        = me untapped 19
    """,
    "glimpse without a giant": """
        me graveyard: Glimpse the Cosmos
        = me cant cast Glimpse the Cosmos
    """,
    "despoiler": """
        me hand: Ulamog's Despoiler
        opp exile: Shock; Opt; Memnite
        cast Ulamog's Despoiler -> yes; Shock; Opt
        = Ulamog's Despoiler +1/+1 4
        = opp graveyard Shock; Opt
    """,
    "despoiler with one": """
        me hand: Ulamog's Despoiler
        opp exile: Shock
        cast Ulamog's Despoiler
        = Ulamog's Despoiler 5/5
        = opp exile Shock
    """,
    "artisan": """
        me: Arcane Artisan
        me hand: Craw Wurm; Murder
        activate Arcane Artisan -> me; Craw Wurm
        = Craw Wurm is token
        cast Murder -> Arcane Artisan
        = me board has Craw Wurm
        to end
        = me board lacks Craw Wurm
    """,
    "artisan without a creature": """
        me: Arcane Artisan
        me hand: Shock
        activate Arcane Artisan -> me; Shock
        = me board Arcane Artisan
        = me exile Shock
    """,
    "dance": """
        me hand: Dance of Many; Naturalize
        opp: Hill Giant
        cast Dance of Many -> Hill Giant
        = me board Dance of Many; Hill Giant
        cast Naturalize -> Dance of Many
        = me board none
        = opp board Hill Giant
    """,
    "dance token leaves": """
        me hand: Dance of Many; Raise the Alarm
        opp: Memnite
        opp hand: Wrath of God
        cast Dance of Many -> Memnite
        to opp main
        opp cast Wrath of God
        = me board none
    """,
    "servitude": """
        me hand: Diabolic Servitude; Naturalize
        me graveyard: Hill Giant
        cast Diabolic Servitude -> Hill Giant
        = me board Diabolic Servitude; Hill Giant
        cast Naturalize -> Diabolic Servitude
        = me exile Hill Giant
    """,
    "servitude creature dies": """
        me hand: Diabolic Servitude; Murder
        me graveyard: Hill Giant
        cast Diabolic Servitude -> Hill Giant
        cast Murder -> Hill Giant
        = me exile Hill Giant
        = me hand Diabolic Servitude
    """,
    "soulflayer": """
        me hand: Soulflayer
        me lands: 2 Swamp
        me graveyard: Air Elemental; Shock; Island; Forest
        cast Soulflayer
        = Soulflayer has flying
        = Soulflayer lacks trample
    """,
    "korvold": """
        me hand: Korvold, Gleeful Glutton; Village Rites
        me: Ornithopter
        cast Village Rites
        cast Korvold, Gleeful Glutton
        = me board Korvold, Gleeful Glutton
        = me untapped 13
    """,
    "intimations creature": """
        me graveyard: Dark Intimations
        me hand: Nicol Bolas, the Ravager
        cast Nicol Bolas, the Ravager
        = me graveyard Dark Intimations
    """,
    "intimations planeswalker": """
        me graveyard: Dark Intimations
        me hand: Nicol Bolas, Dragon-God
        cast Nicol Bolas, Dragon-God
        = me exile Dark Intimations
        = Nicol Bolas, Dragon-God loyalty 5
    """,
    "decree": """
        me: Norn's Decree
        opp: Hill Giant; Memnite
        to opp combat
        opp attack Hill Giant; Memnite
        = opp poison 1
    """,
    "decree draws": """
        me: Norn's Decree; Memnite
        opp: Hill Giant
        to opp combat
        opp attack Hill Giant
        to my main
        = me library 29
        attack Memnite
        = me library 28
    """,
    "decree without poison": """
        me: Norn's Decree; Memnite
        attack Memnite
        = me library 30
    """,
    "carrionette": """
        me graveyard: Carrionette
        opp: Hill Giant
        activate Carrionette -> Hill Giant; no
        = me exile Carrionette
        = opp exile Hill Giant
    """,
    "carrionette paid": """
        me graveyard: Carrionette
        opp: Hill Giant
        activate Carrionette -> Hill Giant; yes
        = me graveyard Carrionette
        = opp board Hill Giant
    """,
    "hazezon": """
        me hand: Hazezon Tamar; Murder
        me lands: 7 Swamp; Mountain; Forest; Plains
        cast Hazezon Tamar
        = me count Sand 0
        to my main
        = me count Sand 10
        cast Murder -> Hazezon Tamar
        = me count Sand 0
    """,
    "rex": """
        me hand: Indominus Rex, Alpha; Air Elemental; Craw Wurm; Raging Goblin
        cast Indominus Rex, Alpha -> Air Elemental; Raging Goblin
        = Indominus Rex, Alpha has flying
        = Indominus Rex, Alpha has haste
        = Indominus Rex, Alpha lacks trample
        = me graveyard Air Elemental; Raging Goblin
        = me hand Craw Wurm; 2 Wastes
    """,
    "ransom": """
        me hand: Hold for Ransom
        opp: Hill Giant
        cast Hold for Ransom -> Hill Giant
        to opp main
        = opp cant attack Hill Giant
        opp activate Hill Giant
        = me board none
        = me library 29
        = opp library 29
    """,
    "spawning": """
        opp: Hill Giant
        me graveyard: Viral Spawning
        = me cant cast Viral Spawning
    """,
    "genju": """
        me lands: 8 Swamp
        me: Island; Genju of the Falls (on Island)
        activate Genju of the Falls
        = Genju of the Falls is enchantment
        = Island 3/2
        = Island has flying
        = Island is land
        to opp main
        = Island isnt creature
    """,
    "cedars dies": """
        me: Forest; Genju of the Cedars (on Forest)
        me hand: Murder
        activate Genju of the Cedars
        cast Murder -> Forest; yes
        = me hand Genju of the Cedars
    """,
    "spawning corrupted": """
        me hand: 3 Prologue to Phyresis
        me lands: 9 Island; 9 Forest
        me graveyard: Viral Spawning
        cast Prologue to Phyresis
        cast Prologue to Phyresis
        = me cant cast Viral Spawning
        cast Prologue to Phyresis
        cast Viral Spawning
        = me count Beast 1
        = me exile Viral Spawning
    """,
    "contact": """
        me hand: First Contact; Opt; Shock
        cast First Contact ...
        cast Opt
        resolve
        = me life 22
    """,
    "contact second": """
        me hand: First Contact; Shock
        cast Shock -> opp
        cast First Contact
        = me life 20
    """,
    "fens": """
        me: Snow-Covered Swamp; Genju of the Fens (on Snow-Covered Swamp)
        me lands: 4 Swamp; 4 Mountain
        me hand: Shock
        activate Genju of the Fens
        = Snow-Covered Swamp 2/2
        activate Snow-Covered Swamp
        = Snow-Covered Swamp 3/3
        = Snow-Covered Swamp is land
    """,
    "fields": """
        me: Plains; Genju of the Fields (on Plains)
        me lands: 8 Forest
        activate Genju of the Fields
        attack Plains
        = opp life 18
        = me life 22
    """,
    "loki": """
        me: Lady Loki, Agent of Chaos
        me hand: Divination; Shock
        me library: Island; Hill Giant; Opt; Opt; Opt
        cast Divination -> Hill Giant
        = opp life 19
        = me board has Hill Giant
        = me exile Divination; Island
        cast Shock -> opp
        = opp life 17
        = me graveyard Shock
    """,
    "loki after a creature": """
        me: Lady Loki, Agent of Chaos
        me hand: Memnite; Shock
        me library: Craw Wurm
        cast Memnite
        = me library 31
        cast Shock -> opp; none
        = opp life 15
        = me exile Shock; Craw Wurm
    """,
    "maw": """
        me: Cavernous Maw
        me graveyard: 2 Hidden Volcano; Hidden Cataract
        activate Cavernous Maw
        = Cavernous Maw 3/3
        = Cavernous Maw is land
    """,
    "maw with caves on the battlefield": """
        me: 4 Cavernous Maw
        activate Cavernous Maw
        = me untapped 22
    """,
    "maw with too few": """
        me: Cavernous Maw
        me graveyard: 2 Hidden Volcano
        = me cant activate Cavernous Maw #2
    """,
    "tasha": """
        me graveyard: Tasha Yar, Out of Time
        activate Tasha Yar, Out of Time
        = me board Tasha Yar, Out of Time
        = Tasha Yar, Out of Time has haste
        = Tasha Yar, Out of Time is token
        = me exile Tasha Yar, Out of Time
        to end
        = me board none
    """,
    "cycle": """
        me: Cycle of Life; Hill Giant
        me hand: Craw Wurm
        = me cant activate Cycle of Life
        cast Craw Wurm
        activate Cycle of Life -> Craw Wurm
        = me hand Cycle of Life
        = Craw Wurm 0/1
        to opp main
        = Craw Wurm 0/1
        to my main
        = Craw Wurm 7/5
    """,
    "stairwell": """
        me: Tombstone Stairwell
        me graveyard: Hill Giant; Memnite; Shock
        opp graveyard: Hill Giant
        to opp main
        = me count Zombie 2
        = opp count Zombie 1
        to end
        = me count Zombie 0
        = opp count Zombie 0
    """,
    "stairwell leaves": """
        me: Tombstone Stairwell; Scathe Zombies
        me graveyard: Hill Giant
        me hand: Naturalize
        to opp main
        = me count Zombie 2
        cast Naturalize -> Tombstone Stairwell
        = me board Scathe Zombies
    """,
    "kin": """
        me: Hill Giant; Next of Kin (on Hill Giant)
        me hand: Murder; Grizzly Bears; Craw Wurm
        cast Murder -> Hill Giant; Grizzly Bears
        = me board Grizzly Bears
        = me hand Craw Wurm
        to end
        = me board Grizzly Bears; Next of Kin
    """,
    "kin declined": """
        me: Hill Giant; Next of Kin (on Hill Giant)
        me hand: Murder; Grizzly Bears
        cast Murder -> Hill Giant; none
        to end
        = me board none
        = me hand Grizzly Bears
    """,
    "abduction": """
        me: Memnite
        me hand: Fear of Abduction; Murder
        opp: Hill Giant
        cast Fear of Abduction -> Hill Giant
        = me exile Memnite
        = opp exile Hill Giant
        cast Murder -> Fear of Abduction
        = me hand Memnite
        = opp hand Hill Giant
    """,
    "abduction needs a creature": """
        me hand: Fear of Abduction
        opp: Hill Giant
        = me cant cast Fear of Abduction
    """,
    "redemptor": """
        me hand: Redemptor Dreadnought
        me graveyard: Hill Giant; Shock
        cast Redemptor Dreadnought -> kicked 1
        to opp main
        to my main
        attack Redemptor Dreadnought
        = opp life 13
    """,
    "redemptor bare": """
        me hand: Redemptor Dreadnought
        me graveyard: Hill Giant
        cast Redemptor Dreadnought
        to opp main
        to my main
        attack Redemptor Dreadnought
        = opp life 16
    """,
}

KINDS = [
    "Advisor",
    "Astartes",
    "Aura",
    "Avatar",
    "Azra",
    "Beast",
    "Bird",
    "Bolas",
    "Cat",
    "Cave",
    "Cleric",
    "Demon",
    "Detective",
    "Dinosaur",
    "Doctor",
    "Dragon",
    "Dreadnought",
    "El-Aurian",
    "Eldrazi",
    "Elemental",
    "Elephant",
    "Elf",
    "Faerie",
    "Forest",
    "Giant",
    "God",
    "Hero",
    "Human",
    "Hyena",
    "Island",
    "Kavu",
    "Lair",
    "Mercenary",
    "Mount",
    "Mutant",
    "Nightmare",
    "Noble",
    "Officer",
    "Ox",
    "Phyrexian",
    "Plains",
    "Processor",
    "Ranger",
    "Rogue",
    "Sand",
    "Scientist",
    "Skeleton",
    "Soldier",
    "Sorcerer",
    "Spirit",
    "Swamp",
    "Tasha",
    "Trap",
    "Treasure",
    "Vampire",
    "Vehicle",
    "Villain",
    "Warlock",
    "Warrior",
    "Whale",
    "Wizard",
    "Wolf",
    "Zombie",
]

PARSER = Parser(KINDS)


@pytest.mark.parametrize("title", GAMES)
def test_games(title: str) -> None:
    for name, (types, cost, size, text) in CARDS.items():
        if name in GAMES[title] and name not in mtg_sim.card_names():
            c = {
                "name": name,
                "layout": "normal",
                "type_line": types,
                "mana_cost": cost,
                "oracle_text": text,
            }
            power, _, toughness = size.partition("/")
            c |= (
                {"power": power, "toughness": toughness}
                if toughness
                else {"loyalty": size}
                if size
                else {}
            )
            _native.add_cards(f"[{PARSER.card(c)}]")
    (test,) = script.tests_in(f"- {title}\n{GAMES[title]}")
    assert script.run(test) is None


@pytest.mark.parametrize(
    "text",
    [
        # What is meant by "the token" has to be made by this card.
        "When this enchantment leaves the battlefield, exile the token.",
        "When the token leaves the battlefield, sacrifice this enchantment.",
        "When this creature leaves the battlefield, exile all tokens created with it at the beginning of the next end step.",
        "As long as you feel lucky and this card is in your graveyard, it has flashback {1}.",
        "{2}: Enchanted Desert becomes a 3/2 blue Spirit creature until end of turn. It's still a land.",
        "When this creature enters, manifest dread if this is the first time this ability has resolved this turn. "
        "Otherwise, you may turn a permanent you control face up.",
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
