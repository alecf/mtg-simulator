"""Cards between zones that nothing else is like, played.

What is expected here was written from the texts and the rules, not from the definitions.
"""

import pytest

import mtg_sim
from mtg_cards import Parser
from mtg_playtest import script
from mtg_sim import _native

#: Type, mana cost, power and toughness or loyalty, and text.
CARDS = {
    "Cryptic Gateway": (
        "Artifact",
        "{5}",
        "",
        "Tap two untapped creatures you control: You may put a creature card from your hand that shares a"
        " creature type with each creature tapped this way onto the battlefield.",
    ),
    "Champions of the Perfect": (
        "Creature — Elf Warrior",
        "{3}{G}",
        "6/6",
        "As an additional cost to cast this spell, behold an Elf and exile it.\n"
        "Whenever you cast a creature spell, draw a card.\n"
        "When this creature leaves the battlefield, return the exiled card to its owner's hand.",
    ),
    "Vohar, Vodalian Desecrator": (
        "Legendary Creature — Phyrexian Merfolk Wizard",
        "{U}{B}",
        "1/2",
        "{T}: Draw a card, then discard a card. If you discarded an instant or sorcery card this way, "
        "each opponent loses 1 life and you gain 1 life.\n"
        "{2}, Sacrifice Vohar: You may cast target instant or sorcery card from your graveyard this turn."
        " If that spell would be put into your graveyard, exile it instead. Activate only as a sorcery.",
    ),
    "Alania, Divergent Storm": (
        "Legendary Creature — Otter Wizard",
        "{3}{U}{R}",
        "3/5",
        "Whenever you cast a spell, if it's the first instant spell, the first sorcery spell, or the "
        "first Otter spell other than Alania you've cast this turn, you may have target opponent draw a "
        "card. If you do, copy that spell. You may choose new targets for the copy.",
    ),
    "Ob Nixilis, Captive Kingpin": (
        "Legendary Creature — Demon",
        "{2}{B}{R}",
        "4/3",
        "Flying, trample\n"
        "Whenever one or more opponents each lose exactly 1 life, put a +1/+1 counter on Ob Nixilis. "
        "Exile the top card of your library. Until your next end step, you may play that card.",
    ),
    "Mission Briefing": (
        "Instant",
        "{U}{U}",
        "",
        "Surveil 2, then choose an instant or sorcery card in your graveyard. You may cast it this turn. "
        "If that spell would be put into your graveyard, exile it instead.",
    ),
    "Gale, Waterdeep Prodigy": (
        "Legendary Creature — Human Wizard",
        "{2}{U}",
        "1/3",
        "Whenever you cast an instant or sorcery spell from your hand, you may cast up to one target card"
        " of the other type from your graveyard. If a spell cast from your graveyard this way would be "
        "put into your graveyard, exile it instead.\n"
        "Choose a Background",
    ),
    "Progenitor's Icon": (
        "Artifact",
        "{3}",
        "",
        "As this artifact enters, choose a creature type.\n"
        "{T}: Add one mana of any color.\n"
        "{T}: The next spell of the chosen type you cast this turn can be cast as though it had flash.",
    ),
    "Finale of Promise": (
        "Sorcery",
        "{X}{R}{R}",
        "",
        "You may cast up to one target instant card and/or up to one target sorcery card from your "
        "graveyard each with mana value X or less without paying their mana costs. If a spell cast this "
        "way would be put into your graveyard, exile it instead. If X is 10 or more, copy each of those "
        "spells twice. You may choose new targets for the copies.",
    ),
    "Knowledge Pool": (
        "Artifact",
        "{6}",
        "",
        "Imprint — When this artifact enters, each player exiles the top three cards of their library.\n"
        "Whenever a player casts a spell from their hand, that player exiles it. If the player does, they"
        " may cast a spell from among other cards exiled with this artifact without paying its mana cost.",
    ),
    "Case of the Uneaten Feast": (
        "Enchantment — Case",
        "{W}",
        "",
        "Whenever a creature you control enters, you gain 1 life.\n"
        "To solve — You've gained 5 or more life this turn.\n"
        'Solved — Sacrifice this Case: Creature cards in your graveyard gain "You may cast this card from'
        ' your graveyard" until end of turn.',
    ),
    "Bilbo, Thief in the Night": (
        "Legendary Creature — Halfling Rogue",
        "{1}{U}",
        "2/2",
        "Spells you cast from anywhere other than your hand cost {1} less to cast.\n"
        "Whenever Bilbo attacks, you may cast an artifact, instant, or sorcery spell from your graveyard."
        " If an instant or sorcery spell cast this way would be put into your graveyard, exile it "
        "instead.",
    ),
    "Empty the Laboratory": (
        "Sorcery",
        "{X}{U}{U}",
        "",
        "Sacrifice X Zombies, then reveal cards from the top of your library until you reveal a number of"
        " Zombie creature cards equal to the number of Zombies sacrificed this way. Put those cards onto "
        "the battlefield and the rest on the bottom of your library in a random order.",
    ),
    "Hostile Negotiations": (
        "Instant",
        "{3}{B}",
        "",
        "Exile the top three cards of your library in a face-down pile, then exile the top three cards of"
        " your library in another face-down pile. Look at the cards in each pile, then turn a pile of "
        "your choice face up. An opponent chooses one of those piles. Put that pile into your hand and "
        "the other into your graveyard. You lose 3 life.",
    ),
    "Transcendent Dragon": (
        "Creature — Dragon",
        "{4}{U}{U}",
        "4/3",
        "Flash\n"
        "Flying\n"
        "When this creature enters, if you cast it, counter target spell. If that spell is countered this"
        " way, exile it instead of putting it into its owner's graveyard, then you may cast it without "
        "paying its mana cost.",
    ),
    "Warp World": (
        "Sorcery",
        "{5}{R}{R}{R}",
        "",
        "Each player shuffles all permanents they own into their library, then reveals that many cards "
        "from the top of their library. Each player puts all artifact, creature, and land cards revealed "
        "this way onto the battlefield, then does the same for enchantment cards, then puts all cards "
        "revealed this way that weren't put onto the battlefield on the bottom of their library.",
    ),
    "Surge of Brilliance": (
        "Instant",
        "{1}{U}",
        "",
        "Paradox — Draw a card for each spell you've cast this turn from anywhere other than your hand.\n"
        "Foretell {1}{U}",
    ),
    "Geralf, the Fleshwright": (
        "Legendary Creature — Human Warlock",
        "{2}{U}",
        "2/3",
        "Whenever you cast a spell during your turn other than your first spell that turn, create a 2/2 "
        "blue and black Zombie Rogue creature token.\n"
        "Whenever a Zombie you control enters, put a +1/+1 counter on it for each other Zombie that "
        "entered the battlefield under your control this turn.",
    ),
    "Deathmist Raptor": (
        "Creature — Dinosaur Beast",
        "{1}{G}{G}",
        "3/3",
        "Deathtouch\n"
        "Whenever a permanent you control is turned face up, you may return this card from your graveyard"
        " to the battlefield face up or face down.\n"
        "Megamorph {4}{G}",
    ),
    "Lobelia Sackville-Baggins": (
        "Legendary Creature — Halfling Citizen",
        "{2}{B}",
        "2/3",
        "Flash\n"
        "Menace\n"
        "When Lobelia enters, exile target creature card from an opponent's graveyard that was put there "
        "from the battlefield this turn, then create X Treasure tokens, where X is the exiled card's "
        "power.",
    ),
    "Kotis, Sibsig Champion": (
        "Legendary Creature — Zombie Warrior",
        "{B}{G}{U}",
        "3/3",
        "Once during each of your turns, you may cast a creature spell from your graveyard by exiling "
        "three other cards from your graveyard in addition to paying its other costs.\n"
        "Whenever one or more creatures you control enter, if one or more of them entered from a "
        "graveyard or was cast from a graveyard, put two +1/+1 counters on Kotis.",
    ),
    "Spider-Man 2099": (
        "Legendary Creature — Spider Human Hero",
        "{U}{R}",
        "2/3",
        "From the Future — You can't cast Spider-Man 2099 during your first, second, or third turns of "
        "the game.\n"
        "Double strike, vigilance\n"
        "At the beginning of your end step, if you've played a land or cast a spell this turn from "
        "anywhere other than your hand, Spider-Man 2099 deals damage equal to his power to any target.",
    ),
    "Sword of the Meek": (
        "Artifact — Equipment",
        "{2}",
        "",
        "Equipped creature gets +1/+2.\n"
        "Equip {2}\n"
        "Whenever a 1/1 creature you control enters, you may return this card from your graveyard to the "
        "battlefield, then attach it to that creature.",
    ),
    "Demonlord Belzenlok": (
        "Legendary Creature — Elder Demon",
        "{4}{B}{B}",
        "6/6",
        "Flying, trample\n"
        "When Demonlord Belzenlok enters, exile cards from the top of your library until you exile a "
        "nonland card, then put that card into your hand. If the card's mana value is 4 or greater, "
        "repeat this process. Demonlord Belzenlok deals 1 damage to you for each card put into your hand "
        "this way.",
    ),
    "Mr. Foxglove": (
        "Legendary Creature — Fox Rogue",
        "{2}{G}{W}{U}",
        "3/5",
        "Lifelink\n"
        "Whenever Mr. Foxglove attacks, draw cards equal to the number of cards in defending player's "
        "hand minus the number of cards in your hand. If you didn't draw cards this way, you may put a "
        "creature card from your hand onto the battlefield.",
    ),
    "Mindleech Mass": (
        "Creature — Horror",
        "{5}{U}{B}{B}",
        "6/6",
        "Trample\n"
        "Whenever this creature deals combat damage to a player, you may look at that player's hand. If "
        "you do, you may cast a spell from among those cards without paying its mana cost.",
    ),
    "Sin Prodder": (
        "Creature — Devil",
        "{2}{R}",
        "3/2",
        "Menace\n"
        "At the beginning of your upkeep, reveal the top card of your library. Any opponent may have you "
        "put that card into your graveyard. If a player does, this creature deals damage to that player "
        "equal to that card's mana value. Otherwise, put that card into your hand.",
    ),
    "Dewdrop Cure": (
        "Sorcery",
        "{2}{W}",
        "",
        "Gift a card\n"
        "Return up to two target creature cards each with mana value 2 or less from your graveyard to the"
        " battlefield. If the gift was promised, instead return up to three target creature cards each "
        "with mana value 2 or less from your graveyard to the battlefield.",
    ),
    "Intellect Devourer": (
        "Creature — Horror",
        "{3}{B}",
        "2/4",
        "Devour Intellect — When this creature enters, each opponent exiles a card from their hand until "
        "this creature leaves the battlefield.\n"
        "Body Thief — You may play lands and cast spells from among cards exiled with this creature. If "
        "you cast a spell this way, you may spend mana as though it were mana of any color to cast it.",
    ),
    "Blood for Bones": (
        "Sorcery",
        "{3}{B}",
        "",
        "As an additional cost to cast this spell, sacrifice a creature.\n"
        "Return a creature card from your graveyard to the battlefield, then return another creature card"
        " from your graveyard to your hand.",
    ),
    "Ark of Hunger": (
        "Artifact",
        "{2}{R}{W}",
        "",
        "Whenever one or more cards leave your graveyard, this artifact deals 1 damage to each opponent "
        "and you gain 1 life.\n"
        "{T}: Mill a card. You may play that card this turn.",
    ),
    "Spelltwine": (
        "Sorcery",
        "{5}{U}",
        "",
        "Exile target instant or sorcery card from your graveyard and target instant or sorcery card from"
        " an opponent's graveyard. Copy those cards. Cast the copies if able without paying their mana "
        "costs. Exile Spelltwine.",
    ),
    "Cemetery Gatekeeper": (
        "Creature — Vampire",
        "{1}{R}",
        "2/1",
        "First strike\n"
        "When this creature enters, exile a card from a graveyard.\n"
        "Whenever a player plays a land or casts a spell, if it shares a card type with the exiled card, "
        "this creature deals 2 damage to that player.",
    ),
    "Amped Raptor": (
        "Creature — Dinosaur",
        "{1}{R}",
        "2/1",
        "First strike\n"
        "When this creature enters, you get {E}{E}. Then if you cast it from your hand, exile cards from "
        "the top of your library until you exile a nonland card. You may cast that card by paying an "
        "amount of {E} equal to its mana value rather than paying its mana cost.",
    ),
    "Deep-Cavern Bat": (
        "Creature — Bat",
        "{1}{B}",
        "1/1",
        "Flying, lifelink\n"
        "When this creature enters, look at target opponent's hand. You may exile a nonland card from it "
        "until this creature leaves the battlefield.",
    ),
    "Parker Luck": (
        "Enchantment",
        "{2}{B}",
        "",
        "At the beginning of your end step, two target players each reveal the top card of their library."
        " They each lose life equal to the mana value of the card revealed by the other player. Then they"
        " each put the card they revealed into their hand.",
    ),
    "Tasigur, the Golden Fang": (
        "Legendary Creature — Human Shaman",
        "{5}{B}",
        "4/5",
        "Delve\n"
        "{2}{G/U}{G/U}: Mill two cards, then return a nonland card of an opponent's choice from your "
        "graveyard to your hand.",
    ),
    "Neerdiv, Devious Diver": (
        "Legendary Creature — Merfolk Rogue",
        "{2}{U}",
        "2/2",
        "Whenever Neerdiv becomes tapped, target player mills cards equal to its power.\n"
        "Whenever you cast a spell from your graveyard or activate an ability of a card in your "
        "graveyard, draw a card and put a +1/+1 counter on Neerdiv.",
    ),
    "Back for Seconds": (
        "Sorcery",
        "{2}{B}",
        "",
        "Bargain\n"
        "Return up to two target creature cards from your graveyard to your hand. If this spell was "
        "bargained, you may put one of those cards with mana value 4 or less onto the battlefield instead"
        " of putting it into your hand.",
    ),
    "Tellah, Great Sage": (
        "Legendary Creature — Human Wizard",
        "{3}{U}{R}",
        "3/3",
        "Whenever you cast a noncreature spell, create a 1/1 colorless Hero creature token. If four or "
        "more mana was spent to cast that spell, draw two cards. If eight or more mana was spent to cast "
        "that spell, sacrifice Tellah and it deals that much damage to each opponent.",
    ),
    "Revivify": (
        "Instant",
        "{2}{W}",
        "",
        "Roll a d20 and add the number of creature cards in your graveyard that were put there from the "
        "battlefield this turn.\n"
        "1—14 | Return all creature cards in your graveyard that were put there from the battlefield this"
        " turn to your hand.\n"
        "15+ | Return those cards from your graveyard to the battlefield.",
    ),
    "Strago and Relm": (
        "Legendary Creature — Human Wizard",
        "{2}{R}",
        "1/3",
        "Sketch and Lore — {2}{R}, {T}: Target opponent exiles cards from the top of their library until "
        "they exile an instant, sorcery, or creature card. You may cast that card without paying its mana"
        ' cost. If you cast a creature spell this way, it gains haste and "At the beginning of the end '
        'step, sacrifice this creature." Activate only as a sorcery.',
    ),
    "Yidris, Maelstrom Wielder": (
        "Legendary Creature — Ogre Wizard",
        "{U}{B}{R}{G}",
        "5/4",
        "Trample\n"
        "Whenever Yidris deals combat damage to a player, as you cast spells from your hand this turn, "
        "they gain cascade.",
    ),
    "The Ur-Sphinx": (
        "Legendary Creature — Sphinx Avatar",
        "{6}{W}{U}{B}",
        "10/10",
        "Eminence — As long as The Ur-Sphinx is in the command zone or on the battlefield, other Sphinx "
        "spells you cast cost {1} less to cast.\n"
        "Flying\n"
        "Whenever one or more Sphinxes you control attack, each player mills that many cards. For each "
        "player, you may cast a card that player milled this way without paying its mana cost.",
    ),
    "Savage Summoning": (
        "Instant",
        "{G}",
        "",
        "This spell can't be countered.\n"
        "The next creature spell you cast this turn can be cast as though it had flash. That spell can't "
        "be countered. That creature enters with an additional +1/+1 counter on it.",
    ),
    "Nephalia Academy": (
        "Land",
        "",
        "",
        "If a spell or ability an opponent controls causes you to discard a card, you may reveal that "
        "card and put it on top of your library instead of putting it anywhere else.\n"
        "{T}: Add {C}.",
    ),
    "Heiko Yamazaki, the General": (
        "Legendary Creature — Human Samurai",
        "{3}{R}",
        "3/3",
        "Trample\n"
        "Whenever a Samurai or Warrior you control attacks alone, you may cast target artifact card from "
        "your graveyard this turn.",
    ),
    "Night Soil": (
        "Enchantment",
        "{G}{G}",
        "",
        "{1}, Exile two creature cards from a single graveyard: Create a 1/1 green Saproling creature "
        "token.",
    ),
    "Oskar, Rubbish Reclaimer": (
        "Legendary Creature — Human Wizard",
        "{3}{U}{B}",
        "3/3",
        "This spell costs {1} less to cast for each different mana value among cards in your graveyard.\n"
        "Whenever you discard a nonland card, you may cast it from your graveyard.",
    ),
    "Vault 21: House Gambit": (
        "Enchantment — Saga",
        "{1}{R}",
        "",
        "I, II — Discard a card, then draw a card.\n"
        "III — Reveal up to five nonland cards from your hand. For each of those cards that has the same "
        "mana value as another card revealed this way, create a Treasure token.",
    ),
    "Wild Pair": (
        "Enchantment",
        "{4}{G}{G}",
        "",
        "Whenever a creature enters, if you cast it from your hand, you may search your library for a "
        "creature card with the same total power and toughness, put it onto the battlefield, then "
        "shuffle.",
    ),
    "Grenzo, Dungeon Warden": (
        "Legendary Creature — Goblin Rogue",
        "{X}{B}{R}",
        "2/2",
        "Grenzo enters with X +1/+1 counters on it.\n"
        "{2}: Put the bottom card of your library into your graveyard. If it's a creature card with power"
        " less than or equal to Grenzo's power, put it onto the battlefield.",
    ),
    "Discreet Retreat": (
        "Enchantment — Aura",
        "{3}{B}",
        "",
        "Enchant land\n"
        'Enchanted land has "{T}: Add two mana of any one color. Spend this mana only to cast outlaw '
        'spells or activate abilities of outlaw sources."\n'
        "Whenever you cast your first outlaw spell each turn, you draw a card and you lose 1 life.",
    ),
    "Jasmine Boreal of the Seven": (
        "Legendary Creature — Human Druid",
        "{1}{G}{W}",
        "2/4",
        "{T}: Add {G}{W}. Spend this mana only to cast creature spells with no abilities.\n"
        "Creatures you control with no abilities can't be blocked by creatures with abilities.",
    ),
    "The Great Aurora": (
        "Sorcery",
        "{6}{G}{G}{G}",
        "",
        "Each player shuffles all cards from their hand and all permanents they own into their library, "
        "then draws that many cards. Each player may put any number of land cards from their hand onto "
        "the battlefield. Exile The Great Aurora.",
    ),
    "Soulfire Grand Master": (
        "Creature — Human Monk",
        "{1}{W}",
        "2/2",
        "Lifelink\n"
        "Instant and sorcery spells you control have lifelink.\n"
        "{2}{U/R}{U/R}: The next time you cast an instant or sorcery spell from your hand this turn, put "
        "that card into your hand instead of into your graveyard as it resolves.",
    ),
    "Too Evil to Stay Dead": (
        "Sorcery",
        "{2}{B}",
        "",
        "Teamwork 4\n"
        "Choose target creature card in your graveyard with mana value 4 or less. If this spell was cast "
        "using teamwork, instead choose target creature card in your graveyard. Return the chosen card to"
        " the battlefield.",
    ),
    "Boiling Rock Rioter": (
        "Creature — Human Rogue Ally",
        "{2}{B}",
        "3/3",
        "Firebending 1\n"
        "Tap an untapped Ally you control: Exile target card from a graveyard.\n"
        "Whenever this creature attacks, you may cast an Ally spell from among cards you own exiled with "
        "this creature.",
    ),
    "Lodestone Bauble": (
        "Artifact",
        "{0}",
        "",
        "{1}, {T}, Sacrifice this artifact: Put up to four target basic land cards from a player's "
        "graveyard on top of their library in any order. That player draws a card at the beginning of the"
        " next turn's upkeep.",
    ),
    "Unexpectedly Absent": (
        "Instant",
        "{X}{W}{W}",
        "",
        "Put target nonland permanent into its owner's library just beneath the top X cards of that "
        "library.",
    ),
    "Rosheen, Roaring Prophet": (
        "Legendary Creature — Giant Shaman",
        "{2}{R}{G}",
        "4/4",
        "When Rosheen enters, mill six cards. You may put a card with {X} in its mana cost from among "
        "them into your hand.\n"
        "{T}: Reveal any number of cards with {X} in their mana cost in your hand. Add {C}{C} for each "
        "card revealed this way. Spend this mana only on costs that contain {X}.",
    ),
    "Skyclave Shade": (
        "Creature — Shade",
        "{1}{B}",
        "3/1",
        "Kicker {2}{B}\n"
        "This creature can't block.\n"
        "If this creature was kicked, it enters with two +1/+1 counters on it.\n"
        "Landfall — Whenever a land you control enters, if this card is in your graveyard and it's your "
        "turn, you may cast it from your graveyard this turn.",
    ),
    "Sins of the Past": (
        "Sorcery",
        "{4}{B}{B}",
        "",
        "Until end of turn, you may cast target instant or sorcery card from your graveyard without "
        "paying its mana cost. If that spell would be put into your graveyard, exile it instead. Exile "
        "Sins of the Past.",
    ),
    "Unstable Amulet": (
        "Artifact",
        "{1}{R}",
        "",
        "When this artifact enters, you get {E}{E}.\n"
        "Whenever you cast a spell from anywhere other than your hand, this artifact deals 1 damage to "
        "each opponent.\n"
        "{T}, Pay {E}{E}: Exile the top card of your library. You may play it until you exile another "
        "card with this artifact.",
    ),
    "Furious Rise": (
        "Enchantment",
        "{2}{R}",
        "",
        "At the beginning of your end step, if you control a creature with power 4 or greater, exile the "
        "top card of your library. You may play that card until you exile another card with this "
        "enchantment.",
    ),
    "Superior Foes of Spider-Man": (
        "Creature — Human Rogue Villain",
        "{2}{R}",
        "3/3",
        "Trample\n"
        "Whenever you cast a spell with mana value 4 or greater, you may exile the top card of your "
        "library. If you do, you may play that card until you exile another card with this creature.",
    ),
    "Ixhel, Scion of Atraxa": (
        "Legendary Creature — Phyrexian Angel",
        "{1}{W}{B}{G}",
        "2/5",
        "Flying, vigilance, toxic 2\n"
        "Corrupted — At the beginning of your end step, each opponent who has three or more poison "
        "counters exiles the top card of their library face down. You may look at and play those cards "
        "for as long as they remain exiled, and you may spend mana as though it were mana of any color to"
        " cast those spells.",
    ),
    "Arvinox, the Mind Flail": (
        "Legendary Enchantment Creature — Horror",
        "{4}{B}{B}{B}",
        "9/9",
        "Arvinox isn't a creature unless you control three or more permanents you don't own.\n"
        "At the beginning of your end step, exile the bottom card of each opponent's library face down. "
        "For as long as those cards remain exiled, you may look at them, you may cast permanent spells "
        "from among them, and you may spend mana as though it were mana of any color to cast those "
        "spells.",
    ),
    "Chandra, Chill of Compliance": (
        "Legendary Planeswalker — Chandra",
        "{1}{U}{U}",
        "3",
        "+1: Surveil 1. If you put a noncreature, nonland card into your graveyard this way, put that "
        "card into your hand.\n"
        "+1: Add {U}. Spend this mana only to cast a noncreature spell.\n"
        "−X: Tap target artifact or creature. Put X stun counters on it.\n"
        '−6: You get an emblem with "Whenever you cast a spell, draw a card."',
    ),
    "Enlightened Confidant": (
        "Creature — Kor Cleric",
        "{1}{W}",
        "2/1",
        "Lifelink\n"
        "At the beginning of your end step, if you gained life this turn, surveil 1. If you put a card "
        "with mana value less than or equal to the amount of life you gained this turn into your "
        "graveyard this way, put that card into your hand.",
    ),
    "Alta\u00efr Ibn-La'Ahad": (
        "Legendary Creature — Human Assassin",
        "{R}{W}{B}",
        "3/3",
        "First strike\n"
        "Whenever Altaïr attacks, exile up to one target Assassin creature card from your graveyard with "
        "a memory counter on it. Then for each creature card you own in exile with a memory counter on "
        "it, create a tapped and attacking token that's a copy of it. Exile those tokens at end of "
        "combat.",
    ),
    "Yidaro, Wandering Monster": (
        "Legendary Creature — Dinosaur Turtle",
        "{5}{R}{R}",
        "8/8",
        "Trample, haste\n"
        "Cycling {1}{R}\n"
        "When you cycle this card, shuffle it into your library from your graveyard. If you've cycled a "
        "card named Yidaro, Wandering Monster four or more times this game, put it onto the battlefield "
        "from your graveyard instead.",
    ),
    "Hidetsugu and Kairi": (
        "Legendary Creature — Ogre Demon Dragon",
        "{2}{U}{U}{B}",
        "5/4",
        "Flying\n"
        "When Hidetsugu and Kairi enters, draw three cards, then put two cards from your hand on top of "
        "your library in any order.\n"
        "When Hidetsugu and Kairi dies, exile the top card of your library. Target opponent loses life "
        "equal to its mana value. If it's an instant or sorcery card, you may cast it without paying its "
        "mana cost.",
    ),
    "Mirko, Obsessive Theorist": (
        "Legendary Creature — Vampire Detective",
        "{1}{U}{B}",
        "1/3",
        "Flying, vigilance\n"
        "Whenever you surveil, put a +1/+1 counter on Mirko.\n"
        "At the beginning of your end step, you may return target creature card with power less than "
        "Mirko's from your graveyard to the battlefield with a finality counter on it.",
    ),
    "Burning Curiosity": (
        "Sorcery",
        "{2}{R}",
        "",
        "As an additional cost to cast this spell, you may blight 1.\n"
        "Exile the top two cards of your library. If this spell's additional cost was paid, exile the top"
        " three cards instead. Until the end of your next turn, you may play those cards.",
    ),
    "Dyadrine, Synthesis Amalgam": (
        "Legendary Artifact Creature — Construct",
        "{X}{G}{W}",
        "0/1",
        "Trample\n"
        "Dyadrine enters with a number of +1/+1 counters on it equal to the amount of mana spent to cast "
        "it.\n"
        "Whenever you attack, you may remove a +1/+1 counter from each of two creatures you control. If "
        "you do, draw a card and create a 2/2 colorless Robot artifact creature token.",
    ),
    "The Eagles Are Coming!": (
        "Instant",
        "{1}{W}",
        "",
        "Kicker {2}{W}{W}\n"
        "Choose target creature you own. If this spell was kicked, instead choose any number of target "
        "creatures you own. Return each chosen creature to your hand. At the beginning of the next "
        "upkeep, create a 4/4 white Bird Soldier creature token with flying for each creature returned to"
        " your hand this way.",
    ),
    "Blood for the Blood God!": (
        "Instant",
        "{8}{B}{B}{R}",
        "",
        "This spell costs {1} less to cast for each creature that died this turn.\n"
        "Discard your hand, then draw eight cards. Blood for the Blood God! deals 8 damage to each "
        "opponent. Exile Blood for the Blood God!",
    ),
    "Clone Shell": (
        "Artifact Creature — Shapeshifter",
        "{5}",
        "2/2",
        "Imprint — When this creature enters, look at the top four cards of your library, exile one face "
        "down, then put the rest on the bottom of your library in any order.\n"
        "When this creature dies, turn the exiled card face up. If it's a creature card, put it onto the "
        "battlefield under your control.",
    ),
    "Pyxis of Pandemonium": (
        "Artifact",
        "{1}",
        "",
        "{T}: Each player exiles the top card of their library face down.\n"
        "{7}, {T}, Sacrifice this artifact: Each player turns face up all cards they own exiled with this"
        " artifact, then puts all permanent cards among them onto the battlefield.",
    ),
    "Assimilation Assessor": (
        "Artifact Creature — Borg",
        "{4}{B}",
        "5/5",
        "When this creature enters, exile target opponent's graveyard.\n"
        "Whenever this creature attacks, assimilate a creature card exiled with it.",
    ),
    "Death Is Irrelevant": (
        "Enchantment",
        "{6}{B}{B}",
        "",
        "Artifact creatures you control have indestructible.\n"
        "At the beginning of your end step, assimilate target creature card from a graveyard.",
    ),
    "Sentinel of Lost Lore": (
        "Creature — Elf Knight",
        "{1}{G}{G}",
        "3/4",
        "When this creature enters, choose one or more —\n"
        "• Return target card you own in exile that has an Adventure to your hand.\n"
        "• Put target card you don't own in exile that has an Adventure on the bottom of its owner's "
        "library.\n"
        "• Exile target player's graveyard.",
    ),
    "Azor, the Lawbringer": (
        "Legendary Creature — Sphinx",
        "{2}{W}{W}{U}{U}",
        "6/6",
        "Flying\n"
        "When Azor enters, each opponent can't cast instant or sorcery spells during that player's next "
        "turn.\n"
        "Whenever Azor attacks, you may pay {X}{W}{U}{U}. If you do, you gain X life and draw X cards.",
    ),
    "Immortal Obligation": (
        "Instant",
        "{1}{W}",
        "",
        "Return target creature card from an opponent's graveyard to the battlefield under their control "
        "with a duty counter on it. For as long as that creature has a duty counter on it, it is goaded, "
        "can't attack you or a permanent you control, and can't block creatures you control.",
    ),
    "Credit Voucher": (
        "Artifact",
        "{2}",
        "",
        "{2}, {T}, Sacrifice this artifact: Shuffle any number of cards from your hand into your library,"
        " then draw that many cards.",
    ),
    "Lat-Nam's Legacy": (
        "Instant",
        "{1}{U}",
        "",
        "Shuffle a card from your hand into your library. If you do, draw two cards at the beginning of "
        "the next turn's upkeep.",
    ),
    "Stream of Thought": (
        "Sorcery",
        "{U}",
        "",
        "Target player mills four cards. You shuffle up to four cards from your graveyard into your "
        "library.\n"
        "Replicate {2}{U}{U}",
    ),
    "Cellar Door": (
        "Artifact",
        "{2}",
        "",
        "{3}, {T}: Target player puts the bottom card of their library into their graveyard. If it's a "
        "creature card, you create a 2/2 black Zombie creature token.",
    ),
    "Trade Route Envoy": (
        "Creature — Dog Soldier",
        "{3}{G}",
        "4/3",
        "When this creature enters, draw a card if you control a creature with a counter on it. If you "
        "don't draw a card this way, put a +1/+1 counter on this creature.",
    ),
    "Bison Whistle": (
        "Artifact",
        "{1}{G}",
        "",
        "{1}, {T}: Look at the top card of your library. If it's a Bison card, you may put it onto the "
        "battlefield. If it's a creature card, you may reveal it and put it into your hand. Otherwise, "
        "you may put it into your graveyard.",
    ),
    "Wand of Denial": (
        "Artifact",
        "{2}",
        "",
        "{T}: Look at the top card of target player's library. If it's a nonland card, you may pay 2 "
        "life. If you do, put it into that player's graveyard.",
    ),
    "Infernal Kirin": (
        "Legendary Creature — Kirin Spirit",
        "{2}{B}{B}",
        "3/3",
        "Flying\n"
        "Whenever you cast a Spirit or Arcane spell, target player reveals their hand and discards all "
        "cards with that spell's mana value.",
    ),
    "Psychotic Episode": (
        "Sorcery",
        "{1}{B}{B}",
        "",
        "Target player reveals their hand and the top card of their library. You choose a card revealed "
        "this way. That player puts the chosen card on the bottom of their library.\n"
        "Madness {1}{B}",
    ),
    "Taster of Wares": (
        "Creature — Goblin Warlock",
        "{2}{B}",
        "3/2",
        "When this creature enters, target opponent reveals X cards from their hand, where X is the "
        "number of Goblins you control. You choose one of those cards. That player exiles it. If an "
        "instant or sorcery card is exiled this way, you may cast it for as long as you control this "
        "creature, and mana of any type can be spent to cast that spell.",
    ),
    "Binding Negotiation": (
        "Sorcery",
        "{1}{B}",
        "",
        "Target opponent reveals their hand. You may choose a nonland card from it. If you do, they "
        "discard it. Otherwise, you may put a face-up exiled card they own into their graveyard.",
    ),
    "Xander's Pact": (
        "Sorcery",
        "{4}{B}{B}",
        "",
        "Casualty 2\n"
        "Each opponent exiles the top card of their library. You may cast spells from among those cards "
        "this turn. If you cast a spell this way, pay life equal to that spell's mana value rather than "
        "pay its mana cost.",
    ),
    "Nivix, Aerie of the Firemind": (
        "Land",
        "",
        "",
        "{T}: Add {C}.\n"
        "{2}{U}{R}, {T}: Exile the top card of your library. Until your next turn, you may cast it if "
        "it's an instant or sorcery spell.",
    ),
    "Kayla's Music Box": (
        "Legendary Artifact",
        "{2}",
        "",
        "{W}, {T}: Look at the top card of your library, then exile it face down.\n"
        "{T}: Until end of turn, you may play cards you own exiled with Kayla's Music Box.",
    ),
    "Raphael, Most Attitude": (
        "Legendary Creature — Mutant Ninja Turtle",
        "{3}{R}",
        "4/3",
        "Menace\n"
        "Alliance — Whenever another creature you control enters, you may exile the top card of your "
        "library.\n"
        "Whenever Raphael attacks, until end of turn, you may play a card exiled with Raphael.",
    ),
    "Unlucky Witness": (
        "Creature — Human Citizen",
        "{R}",
        "1/1",
        "When this creature dies, exile the top two cards of your library. Until your next end step, you "
        "may play one of those cards.",
    ),
    "Nita, Forum Conciliator": (
        "Legendary Creature — Human Advisor",
        "{1}{W}{B}",
        "2/3",
        "Whenever you cast a spell you don't own, put a +1/+1 counter on each creature you control.\n"
        "{2}, Sacrifice another creature: Exile target instant or sorcery card from an opponent's "
        "graveyard. You may cast it this turn, and mana of any type can be spent to cast that spell. If "
        "that spell would be put into a graveyard, exile it instead. Activate only as a sorcery.",
    ),
    "Meeting of the Five": (
        "Sorcery",
        "{3}{W}{U}{B}{R}{G}",
        "",
        "Exile the top ten cards of your library. You may cast spells with exactly three colors from "
        "among them this turn. Add {W}{W}{U}{U}{B}{B}{R}{R}{G}{G}. Spend this mana only to cast spells "
        "with exactly three colors.",
    ),
    "Memory Vessel": (
        "Artifact",
        "{3}{R}{R}",
        "",
        "{T}, Exile this artifact: Each player exiles the top seven cards of their library. Until your "
        "next turn, players may play cards they exiled this way, and they can't play cards from their "
        "hand. Activate only as a sorcery.",
    ),
    "Cryptic Pursuit": (
        "Enchantment",
        "{2}{U}{R}",
        "",
        "Whenever you cast an instant or sorcery spell from your hand, manifest the top card of your "
        "library.\n"
        "Whenever a face-down creature you control dies, exile it if it's an instant or sorcery card. You"
        " may cast that card until the end of your next turn.",
    ),
    "Grinning Totem": (
        "Artifact",
        "{4}",
        "",
        "{2}, {T}, Sacrifice this artifact: Search target opponent's library for a card and exile it. "
        "Then that player shuffles. Until the beginning of your next upkeep, you may play that card. At "
        "the beginning of your next upkeep, if you haven't played it, put it into its owner's graveyard.",
    ),
    "Reweave": (
        "Instant — Arcane",
        "{5}{U}",
        "",
        "Target permanent's controller sacrifices it. If the player does, they reveal cards from the top "
        "of their library until they reveal a permanent card that shares a card type with the sacrificed "
        "permanent, put that card onto the battlefield, then shuffle.\n"
        "Splice onto Arcane {2}{U}{U}",
    ),
    "Sanar, Innovative First-Year": (
        "Legendary Creature — Goblin Sorcerer",
        "{2}{U/R}{U/R}",
        "2/4",
        "Vivid — At the beginning of your first main phase, reveal cards from the top of your library "
        "until you reveal X nonland cards, where X is the number of colors among permanents you control. "
        "For each of those colors, you may exile a card of that color from among the revealed cards. Then"
        " shuffle. You may cast the exiled cards this turn.",
    ),
    "Collision of Realms": (
        "Sorcery",
        "{6}{R}",
        "",
        "Each player shuffles all creatures they own into their library. Each player who shuffled a "
        "nontoken creature into their library this way reveals cards from the top of their library until "
        "they reveal a creature card, then puts that card onto the battlefield and the rest on the bottom"
        " of their library in a random order.",
    ),
    "Will Riker, First in the Field": (
        "Legendary Creature — Human Officer",
        "{3}{R}",
        "4/3",
        "At the beginning of combat on your turn, reveal cards from the top of your library until you "
        "reveal two land cards. Put those land cards onto the battlefield and the rest on the bottom of "
        "your library in a random order. Sacrifice those lands at the beginning of your next end step.",
    ),
    "The Borg Queen": (
        "Legendary Artifact Creature — Borg Noble",
        "{4}{W}{U}{B}",
        "4/4",
        "Artifact creatures you control get +2/+2.\n"
        "Whenever The Borg Queen enters or attacks, target opponent exiles cards from the top of their "
        "library until they exile a creature card. Assimilate that card. They put the rest on the bottom "
        "in a random order.",
    ),
    "Gift of Perfection": (
        "Sorcery",
        "{4}{U}",
        "",
        "Each opponent reveals cards from the top of their library until they reveal a creature card. "
        "Assimilate one of the creature cards revealed this way. Then each opponent puts the other cards "
        "they revealed this way on the bottom of their library in a random order.",
    ),
    "Getaway Barrel": (
        "Artifact",
        "{3}{R}",
        "",
        "When this artifact is put into a graveyard from the battlefield, reveal the top thirteen cards "
        "of your library. Put a random creature card from among them onto the battlefield. Put the rest "
        "on the bottom of your library in a random order.",
    ),
    "Rootless Yew": (
        "Creature — Treefolk",
        "{3}{G}{G}",
        "5/4",
        "When this creature dies, search your library for a creature card with power or toughness 6 or "
        "greater, reveal it, put it into your hand, then shuffle.",
    ),
    "Zirilan of the Claw": (
        "Legendary Creature — Lizard Shaman",
        "{3}{R}{R}",
        "3/4",
        "{1}{R}{R}, {T}: Search your library for a Dragon permanent card, put that card onto the "
        "battlefield, then shuffle. That Dragon gains haste until end of turn. Exile it at the beginning "
        "of the next end step.",
    ),
    "Death's Oasis": (
        "Enchantment",
        "{W}{B}{G}",
        "",
        "Whenever a nontoken creature you control dies, mill two cards. Then return a creature card with "
        "lesser mana value than the creature that died from your graveyard to your hand.\n"
        "{1}, Sacrifice this enchantment: You gain life equal to the greatest mana value among creatures "
        "you control.",
    ),
    "Gyrus, Waker of Corpses": (
        "Legendary Creature — Hydra",
        "{X}{B}{R}{G}",
        "0/0",
        "Gyrus enters with a number of +1/+1 counters on it equal to the amount of mana spent to cast it.\n"
        "Whenever Gyrus attacks, you may exile target creature card with lesser power from your "
        "graveyard. If you do, create a token that's a copy of that card and that's tapped and attacking."
        " Exile the token at end of combat.",
    ),
    "Follow the Lumarets": (
        "Sorcery",
        "{1}{G}",
        "",
        "Infusion — Look at the top four cards of your library. You may reveal a creature or land card "
        "from among them and put it into your hand. If you gained life this turn, you may instead reveal "
        "two creature and/or land cards from among them and put them into your hand. Put the rest on the "
        "bottom of your library in a random order.",
    ),
    "Vanish into Memory": (
        "Instant",
        "{2}{W}{U}",
        "",
        "Exile target creature. You draw cards equal to that creature's power. At the beginning of your "
        "next upkeep, return that card to the battlefield under its owner's control. If you do, discard "
        "cards equal to that creature's toughness.",
    ),
    "Torrent Elemental": (
        "Creature — Elemental",
        "{4}{U}",
        "3/5",
        "Flying\n"
        "Whenever this creature attacks, tap all creatures defending player controls.\n"
        "{3}{B/G}{B/G}: Put this card from exile onto the battlefield tapped. Activate only as a sorcery.",
    ),
    "Blood Spatter Analysis": (
        "Enchantment",
        "{B}{R}",
        "",
        "When this enchantment enters, it deals 3 damage to target creature an opponent controls.\n"
        "Whenever one or more creatures die, mill a card and put a bloodstain counter on this "
        "enchantment. Then sacrifice it if it has five or more bloodstain counters on it. When you do, "
        "return target creature card from your graveyard to your hand.",
    ),
    "Dreams of Steel and Oil": (
        "Sorcery",
        "{B}",
        "",
        "Target opponent reveals their hand. You choose an artifact or creature card from it, then choose"
        " an artifact or creature card from their graveyard. Exile the chosen cards.",
    ),
    "Distended Mindbender": (
        "Creature — Eldrazi Insect",
        "{8}",
        "5/5",
        "Emerge {5}{B}{B}\n"
        "When you cast this spell, target opponent reveals their hand. You choose from it a nonland card "
        "with mana value 3 or less and a card with mana value 4 or greater. That player discards those "
        "cards.",
    ),
    "Lumbering Battlement": (
        "Creature — Beast",
        "{4}{W}",
        "4/5",
        "Vigilance\n"
        "When this creature enters, exile any number of other nontoken creatures you control until it "
        "leaves the battlefield.\n"
        "This creature gets +2/+2 for each card exiled with it.",
    ),
    "Quarantine Field": (
        "Enchantment",
        "{X}{X}{W}{W}",
        "",
        "This enchantment enters with X isolation counters on it.\n"
        "When this enchantment enters, for each isolation counter on it, exile up to one target nonland "
        "permanent an opponent controls until this enchantment leaves the battlefield.",
    ),
    "Commander Spock": (
        "Legendary Creature — Vulcan Human Scientist",
        "{2}{G}{W}{U}",
        "3/5",
        "Strange new worlds — Whenever Commander Spock enters or attacks, reveal the top card of your "
        "library. You may cast that card without paying its mana cost if that spell's mana value is equal"
        " to or less than the number of differently named lands you control. If it's a land card, you may"
        " put it onto the battlefield tapped. If that card is still on top of your library, draw a card.",
    ),
    "Seven of Nine, Unassimilated": (
        "Legendary Artifact Creature — Human Officer",
        "{1}{U}",
        "0/4",
        "At the beginning of your first main phase, draw a card. Then discard a card unless you control "
        "five or more differently named lands.\n"
        "{6}{U}: Seven of Nine's base power and toughness become 7/9. Activate only if you control seven "
        "or more differently named lands.",
    ),
    "Nurturing Pixie": (
        "Creature — Faerie Rogue",
        "{W}",
        "1/1",
        "Flying\n"
        "When this creature enters, return up to one target non-Faerie, nonland permanent you control to "
        "its owner's hand. If a permanent was returned this way, put a +1/+1 counter on this creature.",
    ),
    "Essence Reliquary": (
        "Artifact",
        "{2}{W}",
        "",
        "{T}: Return another target permanent you control and all Auras you control attached to it to "
        "their owner's hand. Activate only during your turn.",
    ),
    "Portal of Sanctuary": (
        "Artifact",
        "{2}{U}",
        "",
        "{1}, {T}: Return target creature you control and each Aura attached to it to their owners' "
        "hands. Activate only during your turn.",
    ),
    "Cloak and Dagger, Entwined": (
        "Legendary Creature — Human Hero",
        "{1}{W}{B}",
        "2/2",
        "Deathtouch, lifelink\n"
        "When Cloak and Dagger enter, choose target opponent and up to one target creature they control. "
        "They reveal their hand. You may exile a nonland card from their hand or the chosen creature "
        "until Cloak and Dagger leave the battlefield.",
    ),
    "The Fifteenth Doctor": (
        "Legendary Creature — Time Lord Doctor",
        "{2}{U}{R}",
        "3/3",
        "Whenever The Fifteenth Doctor enters or attacks, mill three cards. You may put an artifact card "
        "with mana value 2 or 3 from among them into your hand.\n"
        "The first nonartifact spell you cast each turn has improvise.",
    ),
    "Meek Attack": (
        "Enchantment",
        "{2}{R}",
        "",
        "{1}{R}: You may put a creature card with total power and toughness 5 or less from your hand onto"
        " the battlefield. That creature gains haste. At the beginning of the next end step, sacrifice "
        "that creature.",
    ),
    "Splinter, Aging Champion": (
        "Legendary Creature — Mutant Ninja Rat",
        "{2}{W}",
        "2/2",
        "When Splinter enters, destroy up to one target tapped creature.\n"
        "When Splinter leaves the battlefield, you and another target player each draw a card.",
    ),
    "Kamahl's Summons": (
        "Sorcery",
        "{3}{G}",
        "",
        "Each player may reveal any number of creature cards from their hand. Then each player creates a "
        "2/2 green Bear creature token for each card they revealed this way.",
    ),
    "Noetic Scales": (
        "Artifact",
        "{4}",
        "",
        "At the beginning of each player's upkeep, return to its owner's hand each creature that player "
        "controls with power greater than the number of cards in their hand.",
    ),
    "Sanctifier en-Vec": (
        "Creature — Human Cleric",
        "{W}{W}",
        "2/2",
        "Protection from black and from red\n"
        "When this creature enters, exile all cards that are black or red from all graveyards.\n"
        "If a black or red permanent, spell, or card not on the battlefield would be put into a "
        "graveyard, exile it instead.",
    ),
    "Corrupted Grafstone": (
        "Artifact",
        "{2}",
        "",
        "This artifact enters tapped.\n"
        "{T}: Choose a color of a card in your graveyard. Add one mana of that color.",
    ),
    "Peace in Our Time": (
        "Enchantment",
        "{3}{W}",
        "",
        "At the beginning of combat on each player's turn, that player may draw a card. If they do, they "
        "can't attack this turn and you put a peace counter on this enchantment.\n"
        "At the beginning of your upkeep, if this enchantment has twelve or more peace counters on it, "
        "you win the game.",
    ),
    "Mirror of Fate": (
        "Artifact",
        "{5}",
        "",
        "{T}, Sacrifice this artifact: Choose up to seven face-up exiled cards you own. Exile all the "
        "cards from your library, then put the chosen cards on top of your library.",
    ),
    "Tell Me What You See": (
        "Enchantment",
        "{1}{B}",
        "",
        "When this enchantment enters, target opponent may have you draw a card. If they don't, they lose"
        " 4 life and you surveil 1.\n"
        "Whenever you face a dilemma, you may return this enchantment to its owner's hand.",
    ),
    "Aethermage's Touch": (
        "Instant",
        "{2}{W}{U}",
        "",
        "Reveal the top four cards of your library. You may put a creature card from among them onto the "
        "battlefield. It gains \"At the beginning of your end step, return this creature to its owner's "
        'hand." Then put the rest of the cards revealed this way on the bottom of your library in any '
        "order.",
    ),
    "Evolving Door": (
        "Artifact",
        "{2}{G}",
        "",
        "{1}, {T}, Sacrifice a creature: Count the colors of the sacrificed creature, then search your "
        "library for a creature card that's exactly that many colors plus one. Exile that card, then "
        "shuffle. You may cast the exiled card. Activate only as a sorcery.",
    ),
    "Nick Fury, Spymaster": (
        "Legendary Creature — Human Spy Hero",
        "{4}{W}",
        "4/4",
        "First strike\n"
        "Whenever a creature you control attacks alone, draw a card. Then you may put a creature card "
        "with mana value 3 or less from your hand onto the battlefield. It enters tapped and attacking "
        "and gains indestructible until end of turn.",
    ),
    "Ensign Pavel Chekov": (
        "Legendary Creature — Human Pilot",
        "{3}{U}",
        "1/5",
        "Strange new worlds — When Ensign Chekov enters, each opponent exiles the top X cards of their "
        "library, where X is the number of differently named lands you control. For each opponent, choose"
        " a land card that player owns exiled this way. You may play the chosen cards for as long as they"
        " remain exiled.",
    ),
    "Alexander, Ship's Fool": (
        "Legendary Creature — Klingon Human",
        "{3}{R}{W}",
        "3/5",
        "Vigilance, haste\n"
        "{T}: Each player reveals the top card of their library, then draws a card. Alexander deals X "
        "damage to a random opponent, where X is the greatest mana value among cards revealed this way.",
    ),
    "Torch the Tower": (
        "Instant",
        "{R}",
        "",
        "Bargain\n"
        "Torch the Tower deals 2 damage to target creature or planeswalker. If this spell was bargained, "
        "instead it deals 3 damage to that permanent and you scry 1.\n"
        "If a permanent dealt damage by Torch the Tower would die this turn, exile it instead.",
    ),
    "Sphere of Annihilation": (
        "Artifact",
        "{X}{B}",
        "",
        "This artifact enters with X void counters on it.\n"
        "At the beginning of your upkeep, exile this artifact, all creatures and planeswalkers with mana "
        "value less than or equal to the number of void counters on it, and all creature and planeswalker"
        " cards in graveyards with mana value less than or equal to the number of void counters on it.",
    ),
    "Rites of Initiation": (
        "Instant",
        "{R}",
        "",
        "Discard any number of cards at random. Creatures you control get +1/+0 until end of turn for "
        "each card discarded this way.",
    ),
    "Wanderwine Farewell": (
        "Kindred Sorcery — Merfolk",
        "{5}{U}{U}",
        "",
        "Convoke\n"
        "Return one or two target nonland permanents to their owners' hands. Then if you control a "
        "Merfolk, create a 1/1 white and blue Merfolk creature token for each permanent returned to its "
        "owner's hand this way.",
    ),
    "Wormfang Crab": (
        "Creature — Nightmare Crab",
        "{3}{U}",
        "3/6",
        "This creature can't be blocked.\n"
        "When this creature enters, an opponent chooses a permanent you control other than this creature "
        "and exiles it.\n"
        "When this creature leaves the battlefield, return the exiled card to the battlefield under its "
        "owner's control.",
    ),
    "Summoner's Grimoire": (
        "Artifact — Book Equipment",
        "{3}{G}",
        "",
        "Job select\n"
        'Equipped creature is a Shaman in addition to its other types and has "Whenever this creature '
        "attacks, you may put a creature card from your hand onto the battlefield. If that card is an "
        'enchantment card, it enters tapped and attacking."\n'
        "Abraxas — Equip {3}",
    ),
    "Say Its Name": (
        "Sorcery",
        "{1}{G}",
        "",
        "Mill three cards. Then you may return a creature or land card from your graveyard to your hand.\n"
        "Exile this card and two other cards named Say Its Name from your graveyard: Search your "
        "graveyard, hand, and/or library for a card named Altanak, the Thrice-Called and put it onto the "
        "battlefield. If you search your library this way, shuffle. Activate only as a sorcery.",
    ),
    "Arachnus Spinner": (
        "Creature — Spider",
        "{5}{G}",
        "5/7",
        "Reach\n"
        "Tap an untapped Spider you control: Search your graveyard and/or library for a card named "
        "Arachnus Web and put it onto the battlefield attached to target creature. If you search your "
        "library this way, shuffle.",
    ),
    "Risen Executioner": (
        "Creature — Zombie Warrior",
        "{2}{B}{B}",
        "4/3",
        "This creature can't block.\n"
        "Other Zombie creatures you control get +1/+1.\n"
        "You may cast this creature from your graveyard if you pay {1} more to cast it for each other "
        "creature card in your graveyard.",
    ),
    "Possibility Technician": (
        "Creature — Kavu Artificer",
        "{2}{R}",
        "3/3",
        "Whenever this creature or another Kavu you control enters, exile the top card of your library. "
        "For as long as that card remains exiled, you may play it if you control a Kavu.\n"
        "Warp {1}{R}",
    ),
    "Thought Prison": (
        "Artifact",
        "{5}",
        "",
        "Imprint — When this artifact enters, you may have target player reveal their hand. If you do, "
        "choose a nonland card from it and exile that card.\n"
        "Whenever a player casts a spell that shares a color or mana value with the exiled card, this "
        "artifact deals 2 damage to that player.",
    ),
    "Scrying Glass": (
        "Artifact",
        "{2}",
        "",
        "{3}, {T}: Choose a number greater than 0 and a color. Target opponent reveals their hand. If "
        "that opponent reveals exactly the chosen number of cards of the chosen color, you draw a card.",
    ),
    "Struggle for Sanity": (
        "Sorcery",
        "{2}{B}{B}",
        "",
        "Target opponent reveals their hand. That player exiles a card from it, then you exile a card "
        "from it. Repeat this process until all cards in that hand have been exiled. That player returns "
        "the cards they exiled this way to their hand and puts the rest into their graveyard.",
    ),
    "Wicked Guardian": (
        "Creature — Human Noble",
        "{3}{B}",
        "4/2",
        "When this creature enters, you may have it deal 2 damage to another creature you control. If you"
        " do, draw a card.",
    ),
    "Malignant Growth": (
        "Enchantment",
        "{3}{G}{U}",
        "",
        "Cumulative upkeep {1}\n"
        "At the beginning of your upkeep, put a growth counter on this enchantment.\n"
        "At the beginning of each opponent's draw step, that player draws an additional card for each "
        "growth counter on this enchantment, then this enchantment deals damage to the player equal to "
        "the number of cards they drew this way.",
    ),
    "Wasp, Shrinking Savior": (
        "Legendary Creature — Human Hero",
        "{2}{U}",
        "1/3",
        "Flying\n"
        "Whenever Wasp attacks, up to one other target creature gets -3/-0 until your next turn. Then "
        "draw a card for each creature with power less than 0 on the battlefield.",
    ),
    "Swift Silence": (
        "Instant",
        "{2}{W}{U}{U}",
        "",
        "Counter all other spells. Draw a card for each spell countered this way.",
    ),
    "Orcish Librarian": (
        "Creature — Orc",
        "{1}{R}",
        "1/1",
        "{R}, {T}: Look at the top eight cards of your library. Exile four of them at random, then put "
        "the rest on top of your library in any order.",
    ),
    "Durnan of the Yawning Portal": (
        "Legendary Creature — Human Warrior",
        "{3}{G}",
        "3/3",
        "Whenever Durnan attacks, look at the top four cards of your library. You may exile a creature "
        "card from among them. Put the rest on the bottom of your library in any order. For as long as "
        "that card remains exiled, you may cast it. That spell has undaunted.\n"
        "Choose a Background",
    ),
    "Magus of the Mind": (
        "Creature — Human Wizard",
        "{4}{U}{U}",
        "4/5",
        "{U}, {T}, Sacrifice this creature: Shuffle your library, then exile the top X cards, where X is "
        "one plus the number of spells cast this turn. Until end of turn, you may play lands and cast "
        "spells from among cards exiled this way without paying their mana costs.",
    ),
    "Quarry Colossus": (
        "Creature — Giant",
        "{5}{W}{W}",
        "5/6",
        "When this creature enters, put target creature into its owner's library just beneath the top X "
        "cards of that library, where X is the number of Plains you control.",
    ),
    "Scalpelexis": (
        "Creature — Beast",
        "{4}{U}",
        "1/5",
        "Flying\n"
        "Whenever this creature deals combat damage to a player, that player exiles the top four cards of"
        " their library. If two or more of those cards have the same name, repeat this process.",
    ),
    "Thought Dissector": (
        "Artifact",
        "{4}",
        "",
        "{X}, {T}: Target opponent reveals cards from the top of their library until an artifact card or "
        "X cards are revealed, whichever comes first. If an artifact card is revealed this way, put it "
        "onto the battlefield under your control and sacrifice this artifact. Put the rest of the "
        "revealed cards into that player's graveyard.",
    ),
    "B\u00f6sium Strip": (
        "Artifact",
        "{3}",
        "",
        "{3}, {T}: Until end of turn, you may cast instant and sorcery spells from the top of your "
        "graveyard. If a spell cast this way would be put into a graveyard, exile it instead.",
    ),
    "Heretic's Punishment": (
        "Enchantment",
        "{4}{R}",
        "",
        "{3}{R}: Choose any target, then mill three cards. This enchantment deals damage to that "
        "permanent or player equal to the greatest mana value among the milled cards.",
    ),
    "Parallax Nexus": (
        "Enchantment",
        "{2}{B}",
        "",
        "Fading 5\n"
        "Remove a fade counter from this enchantment: Target opponent exiles a card from their hand. "
        "Activate only as a sorcery.\n"
        "When this enchantment leaves the battlefield, each player returns to their hand all cards they "
        "own exiled with it.",
    ),
    "Expel the Unworthy": (
        "Sorcery",
        "{1}{W}",
        "",
        "Kicker {2}{W}\n"
        "Choose target creature with mana value 3 or less. If this spell was kicked, instead choose "
        "target creature. Exile the chosen creature, then its controller gains life equal to its mana "
        "value.",
    ),
    "Remove Enchantments": (
        "Instant",
        "{W}",
        "",
        "Return to your hand all enchantments you both own and control, all Auras you own attached to "
        "permanents you control, and all Auras you own attached to attacking creatures your opponents "
        "control. Then destroy all other enchantments you control, all other Auras attached to permanents"
        " you control, and all other Auras attached to attacking creatures your opponents control.",
    ),
    "Contempt": (
        "Enchantment — Aura",
        "{1}{U}",
        "",
        "Enchant creature\n"
        "When enchanted creature attacks, return it and this Aura to their owners' hands at end of "
        "combat.",
    ),
    "Linessa, Zephyr Mage": (
        "Legendary Creature — Human Wizard",
        "{3}{U}",
        "3/3",
        "{X}{U}{U}, {T}: Return target creature with mana value X to its owner's hand.\n"
        "Grandeur — Discard another card named Linessa, Zephyr Mage: Target player returns a creature "
        "they control to its owner's hand, then repeats this process for an artifact, an enchantment, and"
        " a land.",
    ),
    "Recursive Recruitment": (
        "Sorcery",
        "{2}{U}{B}",
        "",
        "Create two 2/2 colorless Wizard Soldier creature tokens named Cadet. If this spell was cast from"
        " a graveyard, put a +1/+1 counter on each of them for every three cards in your graveyard.\n"
        "Flashback {6}{U}{B}",
    ),
    "Bladecoil Serpent": (
        "Artifact Creature — Serpent",
        "{X}{6}",
        "5/4",
        "When this creature enters, for each {U}{U} spent to cast it, draw a card.\n"
        "When this creature enters, for each {B}{B} spent to cast it, each opponent discards a card.\n"
        "When this creature enters, for each {R}{R} spent to cast it, it gets +1/+0 and gains trample and"
        " haste until end of turn.",
    ),
    "Masked Bandits": (
        "Creature — Raccoon Rogue",
        "{3}{B}{R}{G}",
        "5/5",
        "Vigilance\n"
        "Menace\n"
        '{2}, Exile this card from your hand: Target land gains "{T}: Add {B}, {R}, or {G}" until this '
        "card is cast from exile. You may cast this card for as long as it remains exiled.",
    ),
    "Emrakul, the Exigent Doom": (
        "Legendary Creature — Eldrazi",
        "{10}",
        "12/12",
        "When you cast this spell, untap all lands you control.\n"
        "Flying, trample\n"
        "Ward—Sacrifice three permanents.\n"
        '{3}, Exile this card from your hand: Target land gains "{T}: Add {C}{C}" until this card is cast'
        " from exile. You may cast this card for as long as it remains exiled.",
    ),
    "Weight of Conscience": (
        "Enchantment — Aura",
        "{1}{W}",
        "",
        "Enchant creature\n"
        "Enchanted creature can't attack.\n"
        "Tap two untapped creatures you control that share a creature type: Exile enchanted creature.",
    ),
    "Illuminated Folio": (
        "Artifact — Book",
        "{5}",
        "",
        "{1}, {T}, Reveal two cards from your hand that share a color: Draw a card.",
    ),
    "Nivmagus Elemental": (
        "Creature — Elemental",
        "{U/R}",
        "1/2",
        "Exile an instant or sorcery spell you control: Put two +1/+1 counters on this creature.",
    ),
    "Tallowisp": (
        "Creature — Spirit",
        "{1}{W}",
        "1/3",
        "Whenever you cast a Spirit or Arcane spell, you may search your library for an Aura card with "
        "enchant creature, reveal it, put it into your hand, then shuffle.",
    ),
    "Thraben Exorcism": (
        "Instant",
        "{1}{W}",
        "",
        "Exile target Spirit, creature with disturb, or enchantment.",
    ),
    "Obelisk of Undoing": (
        "Artifact",
        "{1}",
        "",
        "{6}, {T}: Return target permanent you both own and control to your hand.",
    ),
    "Aether Burst": (
        "Instant",
        "{1}{U}",
        "",
        "Return up to X target creatures to their owners' hands, where X is one plus the number of cards "
        "named Aether Burst in all graveyards as you cast this spell.",
    ),
    "Exclusion Ritual": (
        "Enchantment",
        "{4}{W}{W}",
        "",
        "Imprint — When this enchantment enters, exile target nonland permanent.\n"
        "Players can't cast spells with the same name as the exiled card.",
    ),
    "Crown of Convergence": (
        "Artifact",
        "{2}",
        "",
        "Play with the top card of your library revealed.\n"
        "As long as the top card of your library is a creature card, creatures you control that share a "
        "color with that card get +1/+1.\n"
        "{G}{W}: Put the top card of your library on the bottom of your library.",
    ),
    "Mirror Golem": (
        "Artifact Creature — Golem",
        "{6}",
        "3/4",
        "Imprint — When this creature enters, you may exile target card from a graveyard.\n"
        "This creature has protection from each of the exiled card's card types.",
    ),
    "Intrepid Paleontologist": (
        "Creature — Human Druid",
        "{1}{G}",
        "2/2",
        "{T}: Add one mana of any color.\n"
        "{2}: Exile target card from a graveyard.\n"
        "You may cast Dinosaur creature spells from among cards you own exiled with this creature. If you"
        " cast a spell this way, that creature enters with a finality counter on it.",
    ),
    "Mister Immortal": (
        "Legendary Creature — Mutant Hero",
        "{1}{G}",
        "2/1",
        "{2}{G}: Return this card from your graveyard or from exile to the battlefield tapped.",
    ),
    "Razor Boomerang": (
        "Artifact — Equipment",
        "{3}",
        "",
        'Equipped creature has "{T}, Unattach Razor Boomerang: It deals 1 damage to any target. Return '
        "Razor Boomerang to its owner's hand.\"\n"
        "Equip {2}",
    ),
    "Evercoat Ursine": (
        "Creature — Elemental Bear",
        "{4}{G}",
        "6/5",
        "Trample\n"
        "Hideaway 3, hideaway 3\n"
        "Whenever this creature deals combat damage to a player, if there are cards exiled with it, you "
        "may play one of them without paying its mana cost.",
    ),
    "Serpent's Soul-Jar": (
        "Artifact",
        "{2}{B}",
        "",
        "Whenever an Elf you control dies, exile it.\n"
        "{T}, Pay 2 life: Until end of turn, you may cast a creature spell from among cards exiled with "
        "this artifact.",
    ),
    "Idol of Endurance": (
        "Artifact",
        "{2}{W}",
        "",
        "When this artifact enters, exile all creature cards with mana value 3 or less from your "
        "graveyard until this artifact leaves the battlefield.\n"
        "{1}{W}, {T}: Until end of turn, you may cast a creature spell from among cards exiled with this "
        "artifact without paying its mana cost.",
    ),
    "Lucius the Eternal": (
        "Legendary Creature — Astartes Warrior",
        "{3}{B}{R}",
        "5/3",
        "Haste\n"
        "Armour of Shrieking Souls — When Lucius the Eternal dies, exile it and choose target creature an"
        " opponent controls. When that creature leaves the battlefield, return this card from exile to "
        "the battlefield under its owner's control.",
    ),
    "Long Rest": (
        "Sorcery",
        "{X}{G}{G}{G}",
        "",
        "Return X target cards with different mana values from your graveyard to your hand. If eight or "
        "more cards were returned to your hand this way, your life total becomes equal to your starting "
        "life total. Exile Long Rest.",
    ),
    "Toluz, Clever Conductor": (
        "Legendary Creature — Human Rogue",
        "{W/U}{U}{U/B}",
        "3/1",
        "When Toluz enters, it connives.\n"
        "Whenever you discard one or more cards, exile them from your graveyard.\n"
        "When Toluz dies, put the cards exiled with it into their owner's hand.",
    ),
    "Pinnacle Starcage": (
        "Artifact",
        "{1}{W}{W}",
        "",
        "When this artifact enters, exile all artifacts and creatures with mana value 2 or less until "
        "this artifact leaves the battlefield.\n"
        "{6}{W}{W}: Put each card exiled with this artifact into its owner's graveyard, then create a 2/2"
        " colorless Robot artifact creature token for each card put into a graveyard this way. Sacrifice "
        "this artifact.",
    ),
    "Aphetto Dredging": (
        "Sorcery",
        "{3}{B}",
        "",
        "Return up to three target creature cards of the creature type of your choice from your graveyard"
        " to your hand.",
    ),
    "Sphinx of the Chimes": (
        "Creature — Sphinx",
        "{4}{U}{U}",
        "5/6",
        "Flying\nDiscard two nonland cards with the same name: Draw four cards.",
    ),
    "Alhammarret, High Arbiter": (
        "Legendary Creature — Sphinx",
        "{5}{U}{U}",
        "5/5",
        "Flying\n"
        "As Alhammarret enters, each opponent reveals their hand. You choose the name of a nonland card "
        "revealed this way.\n"
        "Your opponents can't cast spells with the chosen name.",
    ),
    "Mondo Gecko": (
        "Legendary Creature — Lizard Mutant",
        "{1}{U}{U}",
        "2/3",
        "{1}, Discard a card: Until end of turn, Mondo Gecko becomes the color of your choice and gains "
        "hexproof from that color.\n"
        "Whenever Mondo Gecko deals combat damage to a player, draw a card for each color among "
        "permanents you control.",
    ),
    "Winter Soldier, Icy Assassin": (
        "Legendary Creature — Human Assassin Villain",
        "{W}{B}",
        "2/2",
        "Vigilance, menace\n"
        "Winter Soldier gets +2/+0 for each Equipment attached to him.\n"
        "{3}{W}{B}: Return this card from your graveyard to the battlefield with a finality counter on "
        "him. Then you may attach an Equipment you control to him.",
    ),
    "Psychic Rebuttal": (
        "Instant",
        "{1}{U}",
        "",
        "Counter target instant or sorcery spell that targets you.\n"
        "Spell mastery — If there are two or more instant and/or sorcery cards in your graveyard, you may"
        " copy the spell countered this way. You may choose new targets for the copy.",
    ),
    "Sift Through Sands": (
        "Instant — Arcane",
        "{1}{U}{U}",
        "",
        "Draw two cards, then discard a card.\n"
        "If you've cast a spell named Peer Through Depths and a spell named Reach Through Mists this "
        "turn, you may search your library for a card named The Unspeakable, put it onto the battlefield,"
        " then shuffle.",
    ),
    "Elkin Lair": (
        "World Enchantment",
        "{3}{R}",
        "",
        "At the beginning of each player's upkeep, that player exiles a card at random from their hand. "
        "The player may play that card this turn. At the beginning of the next end step, if the player "
        "hasn't played the card, they put it into their graveyard.",
    ),
    "Grimoire Thief": (
        "Creature — Merfolk Rogue",
        "{U}{U}",
        "2/2",
        "Whenever this creature becomes tapped, exile the top three cards of target opponent's library "
        "face down.\n"
        "You may look at cards exiled with this creature.\n"
        "{U}, Sacrifice this creature: Turn all cards exiled with this creature face up. Counter all "
        "spells with those names.",
    ),
    "Nefarious Lich": (
        "Enchantment",
        "{B}{B}{B}{B}",
        "",
        "If damage would be dealt to you, exile that many cards from your graveyard instead. If you "
        "can't, you lose the game.\n"
        "If you would gain life, draw that many cards instead.\n"
        "When this enchantment leaves the battlefield, you lose the game.",
    ),
    "Lochmere Serpent": (
        "Creature — Serpent",
        "{4}{U}{B}",
        "7/7",
        "Flash\n"
        "{U}, Sacrifice an Island: This creature can't be blocked this turn.\n"
        "{B}, Sacrifice a Swamp: You gain 1 life and draw a card.\n"
        "{U}{B}: Exile five target cards from an opponent's graveyard. Return this card from your "
        "graveyard to your hand. Activate only as a sorcery.",
    ),
    "Once and Future": (
        "Instant",
        "{3}{G}",
        "",
        "Return target card from your graveyard to your hand. Put up to one other target card from your "
        "graveyard on top of your library. Exile Once and Future.\n"
        "Adamant — If at least three green mana was spent to cast this spell, instead return those cards "
        "to your hand and exile Once and Future.",
    ),
    "Shai-Hulud": (
        "Creature — Wurm",
        "{6}{G}{G}{G}",
        "12/12",
        "Trample, indestructible\n"
        "When this creature enters, destroy all artifacts and enchantments. For each player who "
        "controlled a permanent destroyed this way, search your library for a basic land card or a Desert"
        " card. Put those cards onto the battlefield tapped, then shuffle.",
    ),
    "Mistcaller": (
        "Creature — Merfolk Wizard",
        "{U}",
        "1/1",
        "Sacrifice this creature: Until end of turn, if a nontoken creature would enter and it wasn't "
        "cast, exile it instead.",
    ),
    "Breathstealer's Crypt": (
        "Enchantment",
        "{2}{U}{B}",
        "",
        "If a player would draw a card, instead they draw a card and reveal it. If it's a creature card, "
        "that player discards it unless they pay 3 life.",
    ),
    "Sproutback Trudge": (
        "Creature — Fungus Beast",
        "{7}{G}{G}",
        "9/7",
        "This spell costs {X} less to cast, where X is the amount of life you gained this turn.\n"
        "Trample\n"
        "At the beginning of your end step, if you gained life this turn, you may cast this creature from"
        " your graveyard.",
    ),
    "Dearly Departed": (
        "Creature — Spirit",
        "{4}{W}{W}",
        "5/5",
        "Flying\n"
        "As long as this creature is in your graveyard, each Human creature you control enters with an "
        "additional +1/+1 counter on it.",
    ),
    "Darigaaz Reincarnated": (
        "Legendary Creature — Dragon",
        "{4}{B}{R}{G}",
        "7/7",
        "Flying, trample, haste\n"
        "If Darigaaz would die, instead exile it with three egg counters on it.\n"
        "At the beginning of your upkeep, if this card is exiled with an egg counter on it, remove an egg"
        " counter from it. Then if this card has no egg counters on it, return it to the battlefield.",
    ),
    "All Hallow's Eve": (
        "Sorcery",
        "{2}{B}{B}",
        "",
        "Exile All Hallow's Eve with two scream counters on it.\n"
        "At the beginning of your upkeep, if this card is exiled with a scream counter on it, remove a "
        "scream counter from it. If there are no more scream counters on it, put it into your graveyard "
        "and each player returns all creature cards from their graveyard to the battlefield.",
    ),
    "First Responder": (
        "Creature — Ogre Citizen",
        "{3}{G}",
        "3/3",
        "Vigilance\n"
        "At the beginning of your end step, you may return another creature you control to its owner's "
        "hand, then put a number of +1/+1 counters equal to that creature's power on this creature.",
    ),
    "Diluvian Primordial": (
        "Creature — Avatar",
        "{5}{U}{U}",
        "5/5",
        "Flying\n"
        "When this creature enters, for each opponent, you may cast up to one target instant or sorcery "
        "card from that player's graveyard without paying its mana cost. If a spell cast this way would "
        "be put into a graveyard, exile it instead.",
    ),
}

GAMES = {
    "gateway shares with both": """
        me: Cryptic Gateway; 2 Llanowar Elves
        me hand: Elvish Mystic; Grizzly Bears
        activate Cryptic Gateway -> Llanowar Elves; Elvish Mystic
        = me board has Elvish Mystic
    """,
    "gateway needs both": """
        me: Cryptic Gateway; Llanowar Elves; Grizzly Bears
        me hand: Elvish Mystic; Runeclaw Bear
        activate Cryptic Gateway -> Llanowar Elves
        = me hand Elvish Mystic; Runeclaw Bear
    """,
    "behold from hand, returned": """
        me hand: Champions of the Perfect; Llanowar Elves; Grizzly Bears
        cast Champions of the Perfect
        = me exile Llanowar Elves
        cast Grizzly Bears
        = me library 29
    """,
    "behold from the battlefield": """
        me: Llanowar Elves
        me hand: Champions of the Perfect; Murder
        cast Champions of the Perfect
        = me exile Llanowar Elves
        cast Murder -> Champions of the Perfect
        = me hand Llanowar Elves
        = me exile none
    """,
    "nothing to behold": """
        me: Grizzly Bears
        me hand: Champions of the Perfect; Grizzly Bears
        = me cant cast Champions of the Perfect
    """,
    "vohar": """
        me: Vohar, Vodalian Desecrator
        me hand: Shock
        activate Vohar, Vodalian Desecrator -> Shock
        = opp life 19
        = me life 21
        activate Vohar, Vodalian Desecrator -> Shock
        cast Shock -> opp
        = opp life 17
        = me exile Shock
    """,
    "vohar creature": """
        me: Vohar, Vodalian Desecrator
        me hand: Grizzly Bears
        activate Vohar, Vodalian Desecrator -> Grizzly Bears
        = opp life 20
    """,
    "alania": """
        me: Alania, Divergent Storm
        me hand: 2 Shock
        opp: Wall of Stone
        cast Shock -> opp; opp; yes; opp
        = opp life 16
        cast Shock -> opp
        = opp life 14
    """,
    "ob nixilis one": """
        me: Ob Nixilis, Captive Kingpin; Prodigal Sorcerer
        activate Prodigal Sorcerer -> opp
        = Ob Nixilis, Captive Kingpin +1/+1 1
        = me library 29
    """,
    "ob nixilis two": """
        me: Ob Nixilis, Captive Kingpin
        me hand: Shock
        cast Shock -> opp
        = Ob Nixilis, Captive Kingpin +1/+1 0
    """,
    "briefing": """
        me hand: Mission Briefing
        me graveyard: Shock; Grizzly Bears
        cast Mission Briefing -> Shock
        cast Shock -> opp
        = opp life 18
        = me exile Shock
    """,
    "gale": """
        me: Gale, Waterdeep Prodigy
        me hand: Shock
        me graveyard: Divination; Lightning Bolt
        cast Shock -> opp; Divination; Divination
        = me library 28
        = me exile Divination
        = me graveyard Lightning Bolt; Shock
    """,
    "icon": """
        me: Progenitor's Icon
        me hand: Grizzly Bears
        start: opp upkeep
        = me cant cast Grizzly Bears
    """,
    "promise": """
        me hand: Finale of Promise
        me graveyard: Shock; Divination
        me lands: 5 Mountain
        cast Finale of Promise -> 3; Shock; Divination; Shock; opp; Divination
        = opp life 18
        = me exile Shock; Divination
        = me library 28
    """,
    "pool": """
        me hand: Knowledge Pool; Shock
        me library: Grizzly Bears; Divination; Hill Giant
        me lands: 5 Island; 5 Mountain
        cast Knowledge Pool
        = me exile Grizzly Bears; Divination; Hill Giant
        cast Shock -> opp; Hill Giant
        = opp life 20
        = me board has Hill Giant
        = me exile Grizzly Bears; Divination; Shock
    """,
    "feast": """
        me: Case of the Uneaten Feast; Grizzly Bears
        me graveyard: Hill Giant
        = me cant activate Case of the Uneaten Feast
        = me cant cast Hill Giant
    """,
    "pool again": """
        me hand: Knowledge Pool; Shock
        me library: Grizzly Bears; Divination; Hill Giant
        me lands: 5 Island; 5 Mountain
        cast Knowledge Pool
        cast Shock -> opp; Hill Giant
        = opp life 20
        = me exile Grizzly Bears; Divination; Shock
        = me board has Hill Giant
    """,
    "feast again": """
        me: Case of the Uneaten Feast
        me hand: 5 Memnite
        me graveyard: Hill Giant
        cast Memnite
        cast Memnite
        cast Memnite
        cast Memnite
        cast Memnite
        = me life 25
        to end
        to my main
        activate Case of the Uneaten Feast
        cast Hill Giant
        = me board has Hill Giant
    """,
    "bilbo": """
        me: Bilbo, Thief in the Night
        me graveyard: Shock; Memnite; Divination
        attack Bilbo, Thief in the Night -> Shock; opp
        = me exile Shock
        = me graveyard Memnite; Divination
    """,
    "laboratory": """
        me: 2 Walking Corpse
        me hand: Empty the Laboratory
        me library: Shock; Walking Corpse; Divination; Walking Corpse; Island; Walking Corpse
        cast Empty the Laboratory -> 2
        = me count Walking Corpse 2
        = me top Island
        = me graveyard has Walking Corpse
    """,
    "negotiations": """
        me hand: Hostile Negotiations
        me library: Shock; Island; Divination; Hill Giant; Swamp; Memnite
        cast Hostile Negotiations -> mode 1; mode 2
        = me hand Hill Giant; Swamp; Memnite
        = me life 17
        = me graveyard Shock; Island; Divination; Hostile Negotiations
    """,
    "dragon": """
        me lands: 10 Island
        me hand: Transcendent Dragon
        opp hand: Shock
        start: opp main
        opp cast Shock -> me ...
        me cast Transcendent Dragon -> Shock; Shock; opp
        = opp life 18
        = opp graveyard Shock
    """,
    "warp": """
        me: Hill Giant; Llanowar Elves
        opp: Memnite
        me lands: 5 Mountain; 3 Forest
        me hand: Warp World
        cast Warp World
        = opp library 30
        = me library 30
        = me board lacks Warp World
    """,
    "surge": """
        me hand: Surge of Brilliance; Shock
        cast Shock -> opp
        cast Surge of Brilliance
        = me library 30
    """,
    "geralf": """
        me: Geralf, the Fleshwright
        me hand: 3 Shock
        cast Shock -> opp
        = me count Zombie 0
        cast Shock -> opp
        = me count Zombie 1
        cast Shock -> opp
        = me count Zombie 2
    """,
    "raptor face up": """
        me: Den Protector
        me graveyard: Deathmist Raptor
        me library: Den Protector
        me hand: Soul Summons
        cast Soul Summons
        activate Den Protector -> Soul Summons; yes; mode 1
        = me hand Soul Summons
        = me graveyard none
        = me board has Deathmist Raptor
    """,
    "raptor face down": """
        me: Den Protector
        me graveyard: Deathmist Raptor
        me library: Den Protector
        me hand: Soul Summons
        cast Soul Summons
        activate Den Protector -> Soul Summons; yes; mode 2
        = me hand Soul Summons
        = me graveyard none
        = Deathmist Raptor 2/2
    """,
    "lobelia": """
        me hand: Lobelia Sackville-Baggins; Murder
        opp: Hill Giant
        opp graveyard: Memnite
        cast Murder -> Hill Giant
        cast Lobelia Sackville-Baggins
        = opp exile Hill Giant
        = me count Treasure 3
    """,
    "kotis": """
        me: Kotis, Sibsig Champion
        me graveyard: Grizzly Bears; Hill Giant; Shock; Memnite; Divination
        cast Grizzly Bears -> Shock; Memnite; Divination
        = me board has Grizzly Bears
        = me graveyard Hill Giant
        = Kotis, Sibsig Champion +1/+1 2
        = me cant cast Hill Giant
    """,
    "spider": """
        me hand: Spider-Man 2099
        = me cant cast Spider-Man 2099
    """,
    "meek": """
        me graveyard: Sword of the Meek
        me hand: Llanowar Elves; Grizzly Bears
        cast Grizzly Bears
        = me graveyard Sword of the Meek
        cast Llanowar Elves
        = Llanowar Elves 2/3
    """,
    "belz": """
        me hand: Demonlord Belzenlok
        me library: Island; Hill Giant; Colossal Dreadmaw; Shock; Memnite
        cast Demonlord Belzenlok
        = me life 17
        = me hand Hill Giant; Colossal Dreadmaw; Shock
        = me exile Island
    """,
    "fox": """
        me: Mr. Foxglove
        me hand: Hill Giant
        opp hand: 3 Island
        attack Mr. Foxglove
        = me library 28
    """,
    "fox2": """
        me: Mr. Foxglove
        me hand: Hill Giant
        attack Mr. Foxglove -> Hill Giant
        = me board has Hill Giant
    """,
    "mass": """
        me: Mindleech Mass
        opp hand: Hill Giant; Island
        attack Mindleech Mass -> yes; Hill Giant
        = me board has Hill Giant
    """,
    "prodder": """
        me: Sin Prodder
        me library: Wastes; Hill Giant
        start: opp end
        to my upkeep -> yes
        = me graveyard Wastes
    """,
    "cure": """
        me hand: Dewdrop Cure
        me graveyard: 3 Memnite; Hill Giant
        cast Dewdrop Cure -> Done; Memnite; Memnite
        = me count Memnite 2
    """,
    "devourer": """
        me lands: 6 Island; 3 Swamp
        me hand: Intellect Devourer
        opp hand: Hill Giant; Llanowar Elves
        cast Intellect Devourer -> Llanowar Elves
        = opp exile Llanowar Elves
        cast Llanowar Elves
        = me board has Llanowar Elves
    """,
    "devourer leaves": """
        me hand: Intellect Devourer; Murder
        opp hand: Hill Giant
        cast Intellect Devourer
        = opp hand none
        cast Murder -> Intellect Devourer
        = opp hand Hill Giant
    """,
    "bones": """
        me: Hill Giant
        me hand: Blood for Bones
        me graveyard: Memnite
        cast Blood for Bones -> Memnite
        = me board has Memnite
        = me hand Hill Giant
    """,
    "ark": """
        me: Ark of Hunger
        me library: Memnite
        activate Ark of Hunger
        = opp life 20
        cast Memnite
        = opp life 19
        = me life 21
    """,
    "twine": """
        me hand: Spelltwine
        me graveyard: Shock
        opp graveyard: Divination
        cast Spelltwine -> Shock; Shock; opp
        = opp life 18
        = me library 28
        = me exile Shock; Spelltwine
        = opp exile Divination
    """,
    "gate": """
        me: Grizzly Bears
        me hand: Cemetery Gatekeeper; Memnite
        me graveyard: Shock; Ornithopter
        opp hand: Shock; Memnite
        cast Cemetery Gatekeeper -> Ornithopter
        cast Memnite
        = me life 18
        opp cast Shock -> me
        = me life 16
        = opp life 20
    """,
    "raptor hand": """
        me hand: Amped Raptor
        me library: Island; Shock; Hill Giant
        cast Amped Raptor -> Shock; opp
        = opp life 18
        = me exile Island; 
    """,
    "bat": """
        me hand: Deep-Cavern Bat; Murder
        opp hand: Shock; Island
        cast Deep-Cavern Bat -> Shock
        = opp exile Shock
        cast Murder -> Deep-Cavern Bat
        = opp hand Shock; Island
    """,
    "parker": """
        me: Parker Luck
        me library: Hill Giant
        opp library: Llanowar Elves
        to end -> me; opp
        = me life 19
        = opp life 16
        = me hand Hill Giant
        = opp hand Llanowar Elves
    """,
    "tasigur": """
        me: Tasigur, the Golden Fang
        me library: Shock; Island
        me graveyard: Memnite
        activate Tasigur, the Golden Fang -> Memnite
        = me hand Memnite
        = me graveyard Shock; Island
    """,
    "diver": """
        me: Neerdiv, Devious Diver
        me graveyard: Think Twice
        cast Think Twice
        = Neerdiv, Devious Diver +1/+1 1
        = me library 28
    """,
    "back": """
        me: Ornithopter
        me hand: Back for Seconds
        me graveyard: Memnite; Hill Giant
        cast Back for Seconds -> kicked 2; Memnite; Hill Giant; Memnite
        = me board has Memnite
    """,
    "tellah": """
        me: Tellah, Great Sage
        me hand: Divination; Shock; Colossal Skyturtle
        cast Divination
        = me count Hero 1
        = me library 28
    """,
    "revivify": """
        me: Hill Giant
        me hand: Revivify; Murder
        me graveyard: Memnite
        cast Murder -> Hill Giant
        cast Revivify
        = me graveyard Memnite; Murder; Revivify
    """,
    "strago": """
        me: Strago and Relm
        opp library: Island; Hill Giant
        activate Strago and Relm -> Hill Giant
        = me board has Hill Giant
        = Hill Giant has haste
        = opp exile Island
    """,
    "yidris": """
        me: Yidris, Maelstrom Wielder
        me hand: Hill Giant
        me library: Island; Shock
        attack Yidris, Maelstrom Wielder
        cast Hill Giant -> Shock; opp
        = opp life 13
    """,
    "ursphinx": """
        me: The Ur-Sphinx
        me library: Shock
        opp library: Memnite
        attack The Ur-Sphinx -> Shock; opp; Memnite
        = me board has Memnite
    """,
    "savage": """
        me hand: Savage Summoning; Hill Giant
        start: opp main
        me cast Savage Summoning
        me cast Hill Giant
        = Hill Giant 4/4
    """,
    "savage not": """
        me hand: Savage Summoning; Hill Giant; Llanowar Elves
        start: opp main
        me cast Savage Summoning
        me cast Hill Giant
        = me cant cast Llanowar Elves
    """,
    "academy": """
        me: Nephalia Academy
        me hand: Shock
        opp hand: Raven's Crime
        start: opp main
        opp cast Raven's Crime -> me; yes
        = me top Shock
        = me graveyard none
    """,
    "heiko": """
        me: Heiko Yamazaki, the General
        me graveyard: Ornithopter
        = me cant cast Ornithopter
        attack Heiko Yamazaki, the General -> Ornithopter
        cast Ornithopter
        = me board has Ornithopter
    """,
    "soil one each": """
        me: Night Soil
        me graveyard: Memnite
        opp graveyard: Memnite
        = me cant activate Night Soil
    """,
    "soil": """
        me: Night Soil
        me graveyard: Memnite
        opp graveyard: 2 Hill Giant
        activate Night Soil
        = opp graveyard none
        = me count Saproling 1
    """,
    "oskar": """
        me: Oskar, Rubbish Reclaimer; Merfolk Looter
        me hand: Shock
        activate Merfolk Looter -> Shock; Shock; opp
        = opp life 18
    """,
    "vault": """
        me hand: Vault 21: House Gambit; 2 Shock; Hill Giant; Divination
        cast Vault 21: House Gambit -> Divination
        = me graveyard Divination
        to opp main
        to my main2 -> Hill Giant
        to opp main
        to my main2 -> Shock; Shock
        = me count Treasure 2
    """,
    "pair": """
        me: Wild Pair
        me hand: Hill Giant
        me library: Wastes; Hill Giant; Trained Armodon; Serra Angel; Pillarfield Ox; Coral Merfolk; Grizzly Bears
        cast Hill Giant -> yes; Trained Armodon
        = me board has Trained Armodon
    """,
    "grenzo": """
        me hand: Grenzo, Dungeon Warden
        me lands: 9 Mountain; 5 Swamp
        cast Grenzo, Dungeon Warden -> 3
        = Grenzo, Dungeon Warden 5/5
        activate Grenzo, Dungeon Warden
        = me graveyard Wastes
    """,
    "retreat": """
        me hand: Discreet Retreat
        cast Discreet Retreat -> Island
        = me graveyard none
    """,
    "jasmine": """
        me: Jasmine Boreal of the Seven; Grizzly Bears
        opp: Llanowar Elves
        = me can attack Grizzly Bears
    """,
    "aurora": """
        me lands: 9 Forest
        me hand: The Great Aurora; Shock
        opp hand: 2 Shock
        cast The Great Aurora
        = me exile The Great Aurora
    """,
    "grand": """
        me: Soulfire Grand Master
        me hand: Shock
        activate Soulfire Grand Master
        cast Shock -> opp
        = opp life 18
        = me life 22
        = me hand Shock
        = me graveyard none
    """,
    "evil": """
        me hand: Too Evil to Stay Dead
        me graveyard: Memnite; Colossal Dreadmaw
        cast Too Evil to Stay Dead
        = me board has Memnite
    """,
    "evil team": """
        me: Hill Giant; Memnite
        me hand: Too Evil to Stay Dead
        me graveyard: Colossal Dreadmaw
        cast Too Evil to Stay Dead -> Colossal Dreadmaw; Hill Giant
        = me board has Colossal Dreadmaw
    """,
    "rock": """
        me: Boiling Rock Rioter; Hakoda, Selfless Commander
        me graveyard: Turtle-Duck
        activate Boiling Rock Rioter -> Turtle-Duck
        = me exile Turtle-Duck
    """,
    "bauble": """
        me: Lodestone Bauble
        opp graveyard: 2 Island; Shock
        activate Lodestone Bauble -> Island; Island
        = opp graveyard Shock
        = opp top Island
        to opp draw
        = opp hand Island; Island
    """,
    "absent": """
        me lands: 2 Plains; 3 Island
        opp: Hill Giant
        me hand: Unexpectedly Absent
        cast Unexpectedly Absent -> 2; Hill Giant
        = opp board none
        = opp library 31
    """,
    "rosheen": """
        me: Rosheen, Roaring Prophet
        me hand: 2 Blaze
        activate Rosheen, Roaring Prophet -> Blaze; Blaze
        = opp saw Blaze
    """,
    "shade": """
        me graveyard: Skyclave Shade
        me hand: Island
        = me cant cast Skyclave Shade
        play Island
        cast Skyclave Shade -> kicked 2
        = Skyclave Shade 5/3
    """,
    "sins": """
        me hand: Sins of the Past
        me graveyard: Shock; Divination
        cast Sins of the Past -> Divination
        = me exile Sins of the Past
        cast Divination
        = me library 28
        = me exile Sins of the Past; Divination
        = me untapped 14
    """,
    "amulet": """
        me: 2 Unstable Amulet
        me hand: Unstable Amulet
        me library: Shock; Memnite; Divination
        cast Unstable Amulet
        to opp draw
        = me hand none
    """,
    "amulet next": """
        me hand: Unstable Amulet
        me library: Memnite; Ornithopter
        cast Unstable Amulet
        activate Unstable Amulet
        = me exile Memnite
        to my main
        = me can cast Memnite
        cast Memnite
        = opp life 19
    """,
    "rise": """
        me: Furious Rise; Colossal Dreadmaw
        me library: Memnite; Island; Ornithopter
        to opp draw
        = me exile Memnite
        to my main
        = me can cast Memnite
        to opp draw
        = me exile Memnite; Ornithopter
        to my main
        = me cant cast Memnite
        = me can cast Ornithopter
    """,
    "rise weak": """
        me: Furious Rise; Hill Giant
        to opp draw
        = me exile none
    """,
    "foes": """
        me: Superior Foes of Spider-Man
        me hand: Hill Giant; Hill Giant
        me library: Memnite; Ornithopter
        cast Hill Giant
        = me exile Memnite
        = me can cast Memnite
        cast Hill Giant
        = me exile Memnite; Ornithopter
        = me cant cast Memnite
        cast Ornithopter
        = me board has Ornithopter
    """,
    "foes no": """
        me: Superior Foes of Spider-Man
        me hand: Hill Giant; Shock
        me library: Memnite
        cast Shock -> opp
        = me exile none
        cast Hill Giant -> no
        = me exile none
    """,
    "ixhel": """
        me: Ixhel, Scion of Atraxa; Blightbelly Rat
        me lands: 4 Island
        opp library: Shock; Memnite
        attack Ixhel, Scion of Atraxa; Blightbelly Rat
        = opp poison 3
        to opp draw
        = opp library 30
        = opp cant cast Shock
        to my main
        cast Shock -> opp
        = opp life 14
    """,
    "ixhel not": """
        me: Ixhel, Scion of Atraxa
        opp library: Shock
        attack Ixhel, Scion of Atraxa
        = opp poison 2
        to opp draw
        = opp exile none
    """,
    "arvinox": """
        me: Arvinox, the Mind Flail
        = Arvinox, the Mind Flail isnt creature
        to opp draw
        = opp library 28
        = me cant cast Wastes
    """,
    "chandra": """
        me: Chandra, Chill of Compliance
        me library: Shock; Memnite
        activate Chandra, Chill of Compliance -> Shock
        = me hand Shock
        = me graveyard none
    """,
    "chandra creature": """
        me: Chandra, Chill of Compliance
        me library: Memnite
        activate Chandra, Chill of Compliance -> Memnite
        = me hand none
        = me graveyard Memnite
    """,
    "chandra kept": """
        me: Chandra, Chill of Compliance
        me library: Shock
        activate Chandra, Chill of Compliance
        = me hand none
        = me top Shock
    """,
    "confidant": """
        me: Enlightened Confidant
        me hand: Healing Salve
        me library: Hill Giant; Colossal Dreadmaw
        cast Healing Salve -> mode 1; me
        to opp upkeep -> Hill Giant
        = me hand none
        = me graveyard Healing Salve; Hill Giant
    """,
    "confidant hit": """
        me: Enlightened Confidant
        me hand: Healing Salve
        me library: Divination
        cast Healing Salve -> mode 1; me
        to opp upkeep -> Divination
        = me hand Divination
    """,
    "altair": """
        me: Altaïr Ibn-La'Ahad
        me graveyard: Bloodline Keeper; Royal Assassin
        attack Altaïr Ibn-La'Ahad -> Royal Assassin
        = me exile Royal Assassin
        = me board Altaïr Ibn-La'Ahad
        = opp life 16
    """,
    "altair none": """
        me: Altaïr Ibn-La'Ahad
        me graveyard: Hill Giant
        attack Altaïr Ibn-La'Ahad
        = me graveyard Hill Giant
        = opp life 17
    """,
    "yidaro": """
        me hand: Yidaro, Wandering Monster
        activate Yidaro, Wandering Monster
        = me graveyard none
        = me library 30
    """,
    "kairi": """
        me hand: Hidetsugu and Kairi; Shock; Memnite; Murder
        me library: Island; Island; Island
        me lands: 6 Island; 6 Swamp
        cast Hidetsugu and Kairi -> Memnite; Shock
        = me library 32
        cast Murder -> Hidetsugu and Kairi; opp; Shock; opp
        = opp life 17
        = me graveyard Hidetsugu and Kairi; Murder; Shock
    """,
    "kairi creature": """
        me hand: Murder
        me: Hidetsugu and Kairi
        me library: Memnite
        cast Murder -> Hidetsugu and Kairi
        = me exile Memnite
        = opp life 20
    """,
    "mirko": """
        me: Mirko, Obsessive Theorist (+1/+1 1)
        me graveyard: Memnite; Colossal Dreadmaw
        to opp upkeep
        = me board Mirko, Obsessive Theorist; Memnite
        = Memnite finality 1
    """,
    "mirko none": """
        me: Mirko, Obsessive Theorist
        me graveyard: Colossal Dreadmaw
        to end
        = me graveyard Colossal Dreadmaw
    """,
    "curiosity": """
        me hand: Burning Curiosity
        me library: Shock; Memnite; Ornithopter; Hill Giant
        cast Burning Curiosity
        = me exile Shock; Memnite
        = me can cast Shock
        to my main
        = me can cast Memnite
        to my main
        = me cant cast Memnite
    """,
    "curiosity paid": """
        me: Hill Giant
        me hand: Burning Curiosity
        me library: Shock; Memnite; Ornithopter; Hill Giant
        cast Burning Curiosity -> kicked
        = me exile Shock; Memnite; Ornithopter
    """,
    "dyadrine": """
        me: Dyadrine, Synthesis Amalgam; Hill Giant (+1/+1 1); Grizzly Bears (+1/+1 1)
        attack Hill Giant -> Hill Giant; Grizzly Bears
        = me board has Robot
        = Hill Giant 3/3
        = me library 29
    """,
    "dyadrine one": """
        me: Dyadrine, Synthesis Amalgam (+1/+1 2); Hill Giant
        attack Hill Giant
        = me board lacks Robot
        = me library 30
    """,
    "eagles": """
        me: Hill Giant; Memnite
        me hand: The Eagles Are Coming!
        cast The Eagles Are Coming! -> Hill Giant
        = me hand Hill Giant
        to opp upkeep
        = me count Bird 1
        to my upkeep
        = me count Bird 1
    """,
    "eagles kicked": """
        me: Hill Giant; Memnite
        me lands: 9 Plains
        me hand: The Eagles Are Coming!
        cast The Eagles Are Coming! -> kicked 2; Hill Giant; Memnite
        = me hand Hill Giant; Memnite
        to opp upkeep
        = me count Bird 2
    """,
    "blood god": """
        me: Memnite; Memnite
        me hand: Blood for the Blood God!; Island; Pyroclasm
        me lands: 12 Mountain; 12 Swamp; 12 Plains
        cast Pyroclasm
        cast Blood for the Blood God!
        = opp life 12
        = me library 22
        = me graveyard Memnite; Memnite; Pyroclasm; Island
        = me exile Blood for the Blood God!
    """,
    "shell": """
        me hand: Clone Shell; Shatter
        me library: Hill Giant; Shock; Memnite; Island
        cast Clone Shell -> Hill Giant
        = me exile Hill Giant
        = me library 33
        cast Shatter -> Clone Shell
        = me board Hill Giant
    """,
    "shell no": """
        me hand: Clone Shell; Shatter
        me library: Shock; Memnite; Island; Island
        cast Clone Shell -> Shock
        cast Shatter -> Clone Shell
        = me board none
        = me exile Shock
    """,
    "pyxis": """
        me: Pyxis of Pandemonium
        me library: Memnite
        opp library: Shock
        activate Pyxis of Pandemonium
        = me library 30
        = opp library 30
        to my main
        activate Pyxis of Pandemonium #2
        = me board Memnite
        = opp board none
        = opp exile Shock
    """,
    "assessor": """
        me hand: Assimilation Assessor
        opp graveyard: Hill Giant; Shock
        cast Assimilation Assessor -> opp
        = opp graveyard none
        to my main
        attack Assimilation Assessor -> Hill Giant
        = me board has Hill Giant
        = Hill Giant 4/4
        = Hill Giant is Borg
        = Hill Giant isnt Giant
    """,
    "irrelevant": """
        me: Death Is Irrelevant; Ornithopter
        opp graveyard: Hill Giant
        = Ornithopter has indestructible
        to end -> Hill Giant
        = Hill Giant 4/4
        = Hill Giant has indestructible
    """,
    "lore": """
        me hand: Sentinel of Lost Lore
        opp graveyard: Shock
        cast Sentinel of Lost Lore -> opp
        = opp graveyard none
    """,
    "azor": """
        me hand: Azor, the Lawbringer
        me lands: 6 Plains; 6 Island
        opp hand: Shock; Memnite
        cast Azor, the Lawbringer
        = opp can cast Shock
        to opp main
        = opp cant cast Shock
        = opp can cast Memnite
        to my main
        = opp can cast Shock
    """,
    "azor attack": """
        me: Azor, the Lawbringer
        me lands: 6 Plains; 6 Island
        attack Azor, the Lawbringer -> 3
        = me life 23
        = me library 27
    """,
    "obligation": """
        me: Memnite
        me hand: Immortal Obligation
        opp graveyard: Hill Giant
        cast Immortal Obligation -> Hill Giant
        = opp board Hill Giant
        = Hill Giant duty 1
        = Hill Giant is goaded
        to opp main
        = opp cant attack Hill Giant
    """,
    "voucher": """
        me: Credit Voucher
        me hand: Shock; Memnite; Murder
        me library: Hill Giant
        activate Credit Voucher -> Shock; Memnite
        = me library 31
        = me board none
    """,
    "voucher none": """
        me: Credit Voucher
        me hand: Shock
        activate Credit Voucher
        = me hand Shock
        = me library 30
    """,
    "legacy": """
        me hand: Lat-Nam's Legacy; Shock
        cast Lat-Nam's Legacy -> Shock
        = me hand none
        = me library 31
        to opp upkeep
        = me library 29
    """,
    "legacy none": """
        me hand: Lat-Nam's Legacy
        cast Lat-Nam's Legacy
        to opp upkeep
        = me library 30
    """,
    "stream": """
        me hand: Stream of Thought
        me graveyard: Shock; Memnite; Murder
        cast Stream of Thought -> opp; Shock; Memnite
        = opp library 26
        = me library 32
        = me graveyard Murder; Stream of Thought
    """,
    "door": """
        me: Cellar Door
        activate Cellar Door -> opp
        = opp graveyard Wastes
        = me board Cellar Door
    """,
    "envoy": """
        me: Hill Giant (+1/+1 1)
        me hand: Trade Route Envoy
        cast Trade Route Envoy
        = me library 29
        = Trade Route Envoy 4/3
    """,
    "envoy alone": """
        me: Hill Giant
        me hand: Trade Route Envoy
        cast Trade Route Envoy
        = me library 30
        = Trade Route Envoy 5/4
    """,
    "whistle": """
        me: Bison Whistle
        me library: Memnite; Shock
        activate Bison Whistle
        = me hand Memnite
        = opp saw Memnite
    """,
    "whistle other": """
        me: Bison Whistle
        me library: Shock
        activate Bison Whistle
        = me graveyard Shock
    """,
    "whistle other no": """
        me: Bison Whistle
        me library: Shock
        activate Bison Whistle -> no
        = me top Shock
    """,
    "denial": """
        me: Wand of Denial
        opp library: Shock
        activate Wand of Denial -> opp; yes
        = opp graveyard Shock
        = me life 18
    """,
    "denial land": """
        me: Wand of Denial
        opp library: Island
        activate Wand of Denial -> opp
        = opp graveyard none
        = me life 20
    """,
    "kirin": """
        me: Infernal Kirin
        me hand: Lantern Kami
        opp hand: Shock; Memnite; Raging Goblin; Hill Giant
        cast Lantern Kami -> opp
        = opp hand Memnite; Hill Giant
    """,
    "episode": """
        me hand: Psychotic Episode
        opp hand: Shock; Memnite
        opp library: Murder; Hill Giant
        cast Psychotic Episode -> opp; Murder
        = opp hand Shock; Memnite
        = opp top Hill Giant
        = opp library 32
    """,
    "episode hand": """
        me hand: Psychotic Episode
        opp hand: Shock; Memnite
        opp library: Murder
        cast Psychotic Episode -> opp; Shock
        = opp hand Memnite
        = opp top Murder
        = opp library 32
    """,
    "wares": """
        me hand: Taster of Wares
        me lands: 9 Swamp
        opp hand: Shock; Memnite
        cast Taster of Wares -> opp; Shock
        = opp exile Shock
        = me can cast Shock
        cast Shock -> opp
        = opp life 18
    """,
    "wares creature": """
        me hand: Taster of Wares
        opp hand: Memnite
        cast Taster of Wares -> opp
        = opp exile Memnite
        = me cant cast Memnite
    """,
    "negotiation": """
        me hand: Binding Negotiation
        opp hand: Shock; Island
        opp exile: Memnite
        cast Binding Negotiation -> opp; Shock
        = opp graveyard Shock
        = opp exile Memnite
    """,
    "negotiation other": """
        me hand: Binding Negotiation
        opp hand: Shock; Island
        opp exile: Memnite
        cast Binding Negotiation -> opp
        = opp hand Shock; Island
        = opp graveyard none
    """,
    "negotiation exiled": """
        me hand: Binding Negotiation
        opp hand: Island
        opp exile: Memnite
        cast Binding Negotiation -> opp; Memnite
        = opp graveyard Memnite
    """,
    "pact": """
        me hand: Xander's Pact
        me lands: 6 Swamp
        opp: Memnite
        opp library: Murder
        cast Xander's Pact
        cast Murder -> Memnite
        = me life 17
    """,
    "nivix": """
        me: Nivix, Aerie of the Firemind
        me library: Shock; Shock; Island; Island
        activate Nivix, Aerie of the Firemind
        = me exile Shock
        to opp main
        = me can cast Shock
        to my upkeep
        = me cant cast Shock
    """,
    "nivix creature": """
        me: Nivix, Aerie of the Firemind
        me library: Memnite
        activate Nivix, Aerie of the Firemind
        = me cant cast Memnite
    """,
    "box": """
        me: Kayla's Music Box
        me library: Memnite; Shock
        activate Kayla's Music Box
        = me library 31
        to my main
        activate Kayla's Music Box #2
        cast Memnite
        = me board Kayla's Music Box; Memnite
    """,
    "raphael": """
        me: Raphael, Most Attitude
        me hand: 2 Memnite
        me library: Ornithopter; Shock
        cast Memnite
        cast Memnite
        = me exile Ornithopter; Shock
        = me cant cast Ornithopter
        attack Raphael, Most Attitude
        cast Ornithopter
        = me cant cast Shock
    """,
    "witness": """
        me: Unlucky Witness
        me hand: Shock
        me library: Memnite; Ornithopter
        cast Shock -> Unlucky Witness
        cast Memnite
        = me cant cast Ornithopter
    """,
    "nita": """
        me: Nita, Forum Conciliator; Memnite
        me lands: 6 Plains
        opp graveyard: Shock
        activate Nita, Forum Conciliator -> Shock
        = opp exile Shock
        cast Shock -> opp
        = opp life 18
        = opp exile Shock
        = Nita, Forum Conciliator 3/4
    """,
    "five": """
        me hand: Meeting of the Five
        me lands: 2 Plains; 2 Island; 2 Swamp; 1 Mountain; 1 Forest
        me library: Doran, the Siege Tower; Memnite; Shock; Island; Island; Island; Island; Island; Island; Island
        cast Meeting of the Five
        = me cant cast Memnite
        cast Doran, the Siege Tower
        = me board Doran, the Siege Tower
    """,
    "vessel": """
        me: Memory Vessel
        me hand: Memnite; Island
        me library: Ornithopter
        opp library: Shock
        opp hand: Shock
        activate Memory Vessel
        = me cant cast Memnite
        = me cant play Island
        cast Ornithopter
        = opp can cast Shock
        to opp main
        opp cast Shock -> me
        = opp hand has Shock
        = opp cant cast Shock
    """,
    "pursuit": """
        me: Cryptic Pursuit
        me hand: Shock; Pyroclasm
        me lands: 9 Mountain
        me library: Divination; Memnite
        cast Shock -> opp
        cast Pyroclasm
        = me exile Divination
        = me board Cryptic Pursuit
    """,
    "totem": """
        me: Grinning Totem
        opp library: Shock; Memnite
        activate Grinning Totem -> opp; Memnite
        = opp exile Memnite
        = me can cast Memnite
        to opp main
        to my main
        = opp graveyard Memnite
        = me cant cast Memnite
    """,
    "totem played": """
        me: Grinning Totem
        opp library: Shock; Memnite
        activate Grinning Totem -> opp; Memnite
        cast Memnite
        to opp main
        to my main
        = opp graveyard none
        = me board Memnite
    """,
    "reweave": """
        me hand: Reweave
        opp: Hill Giant
        opp library: Shock; Island; Memnite; Murder
        cast Reweave -> Hill Giant
        = opp board Memnite
        = opp graveyard Hill Giant
        = opp library 33
    """,
    "sanar": """
        me: Sanar, Innovative First-Year; Hill Giant
        me library: Island; Shock; Divination; Memnite
        me lands: 4 Mountain; 4 Island
        start: my upkeep
        to my main -> Divination; Shock
        = me exile Shock; Divination
        = me can cast Shock
    """,
    "realms": """
        me: Memnite; Ornithopter
        me hand: Collision of Realms
        me lands: 7 Mountain
        opp: Hill Giant
        cast Collision of Realms
        = opp board Hill Giant
        = opp library 30
        = me library 31
    """,
    "riker": """
        me: Will Riker, First in the Field
        me library: Shock; Ghost Quarter; Memnite; Strip Mine; Murder
        to my main2
        = me board Will Riker, First in the Field; Ghost Quarter; Strip Mine
        to opp main
        = me board Will Riker, First in the Field
        = me graveyard Ghost Quarter; Strip Mine
    """,
    "queen": """
        me: The Borg Queen
        opp library: Shock; Hill Giant; Murder
        attack The Borg Queen -> opp
        = me board The Borg Queen; Hill Giant
        = Hill Giant 6/6
        = opp exile none
        = opp library 32
    """,
    "gift": """
        me hand: Gift of Perfection
        opp library: Shock; Hill Giant; Murder
        cast Gift of Perfection
        = me board Hill Giant
        = Hill Giant 4/4
        = opp library 32
        = opp top Murder
    """,
    "barrel": """
        me: Getaway Barrel
        me hand: Shatter
        me library: Shock; Memnite; Island
        cast Shatter -> Getaway Barrel
        = me board Memnite
        = me library 32
    """,
    "yew": """
        me: Rootless Yew
        me hand: Murder
        me library: Hill Giant; Colossal Dreadmaw
        cast Murder -> Rootless Yew; Colossal Dreadmaw
        = me hand Colossal Dreadmaw
    """,
    "claw": """
        me: Zirilan of the Claw
        me library: Hill Giant; Shivan Dragon
        activate Zirilan of the Claw -> Shivan Dragon
        = Shivan Dragon has haste
        to opp upkeep
        = me exile Shivan Dragon
    """,
    "oasis": """
        me: Death's Oasis; Hill Giant
        me hand: Murder
        me library: Memnite; Colossal Dreadmaw
        cast Murder -> Hill Giant
        = me hand Memnite
        = me graveyard Hill Giant; Colossal Dreadmaw; Murder
    """,
    "gyrus": """
        me: Gyrus, Waker of Corpses (+1/+1 3)
        me graveyard: Memnite; Colossal Dreadmaw
        attack Gyrus, Waker of Corpses -> Memnite
        = me exile Memnite
        = opp life 16
        = me board Gyrus, Waker of Corpses
    """,
    "lumarets": """
        me hand: Follow the Lumarets
        me library: Memnite; Shock; Hill Giant; Murder
        cast Follow the Lumarets -> Memnite
        = me hand Memnite
        = me library 33
    """,
    "lumarets gained": """
        me hand: Follow the Lumarets; Healing Salve
        me library: Memnite; Shock; Hill Giant; Murder
        cast Healing Salve -> mode 1; me
        cast Follow the Lumarets -> Memnite; Hill Giant
        = me hand Memnite; Hill Giant
        = me library 32
    """,
    "vanish": """
        me: Hill Giant (+1/+1 2)
        me hand: Vanish into Memory
        cast Vanish into Memory -> Hill Giant
        = me library 25
        = me exile Hill Giant
        to my main
        = me board Hill Giant
        = me count Wastes 0
    """,
    "torrent": """
        me exile: Torrent Elemental
        activate Torrent Elemental
        = Torrent Elemental tapped
    """,
    "spatter": """
        me: Blood Spatter Analysis; Memnite; Ornithopter
        me graveyard: Hill Giant
        me hand: Shock; Murder
        cast Shock -> Memnite
        = Blood Spatter Analysis bloodstain 1
        = me library 29
    """,
    "steel": """
        me hand: Dreams of Steel and Oil
        opp hand: Memnite; Shock
        opp graveyard: Hill Giant; Murder
        cast Dreams of Steel and Oil -> opp
        = opp exile Memnite; Hill Giant
        = opp hand Shock
    """,
    "mindbender": """
        me hand: Distended Mindbender
        opp hand: Shock; Colossal Dreadmaw; Island; Memnite
        cast Distended Mindbender -> opp; Shock
        = opp hand Island; Memnite
        = opp graveyard Shock; Colossal Dreadmaw
    """,
    "battlement": """
        me: Memnite; Hill Giant
        me hand: Lumbering Battlement; Murder
        cast Lumbering Battlement -> Memnite; Hill Giant
        = Lumbering Battlement 8/9
        = me exile Memnite; Hill Giant
        cast Murder -> Lumbering Battlement
        = me board Memnite; Hill Giant
    """,
    "field": """
        me hand: Quarantine Field; Disenchant
        me lands: 9 Plains
        opp: Memnite; Hill Giant; Ornithopter
        cast Quarantine Field -> 2; Memnite; Hill Giant
        = opp board Ornithopter
        = opp exile Memnite; Hill Giant
        cast Disenchant -> Quarantine Field
        = opp board Memnite; Hill Giant; Ornithopter
    """,
    "spock casts": """
        me: Commander Spock
        me library: Shock; Memnite
        attack Commander Spock -> Shock; opp
        = opp graveyard none
        = me graveyard Shock
        = me library 31
    """,
    "spock dear spell": """
        me: Commander Spock
        me library: Air Elemental; Craw Wurm
        attack Commander Spock -> Air Elemental
        = me board has Air Elemental
        = me hand none
    """,
    "spock too dear": """
        me: Commander Spock
        me library: Craw Wurm
        attack Commander Spock
        = me board Commander Spock
        = me hand Craw Wurm
    """,
    "spock land": """
        me: Commander Spock
        me library: Wastes
        attack Commander Spock -> yes
        = Wastes tapped
        = me hand none
    """,
    "spock land kept": """
        me: Commander Spock
        me library: Wastes
        attack Commander Spock -> no
        = me hand Wastes
    """,
    "seven": """
        me: Seven of Nine, Unassimilated
        start: my upkeep
        to my main
        = me hand 2 Wastes
    """,
    "seven discards": """
        me: Seven of Nine, Unassimilated
        me lands: 6 Island
        me hand: Shock
        me library: Memnite
        start: my upkeep
        to my main
        = me graveyard Shock
        = me hand Memnite; Wastes
    """,
    "pixie": """
        me: Memnite
        me hand: Nurturing Pixie
        cast Nurturing Pixie -> Memnite
        = me hand Memnite
        = Nurturing Pixie 2/2
    """,
    "pixie none": """
        me: Memnite
        me hand: Nurturing Pixie
        cast Nurturing Pixie -> none
        = me board Memnite; Nurturing Pixie
        = Nurturing Pixie 1/1
    """,
    "reliquary": """
        me: Essence Reliquary; Hill Giant; Holy Strength (on Hill Giant)
        opp: Pacifism (on Hill Giant)
        activate Essence Reliquary -> Hill Giant
        = me hand Hill Giant; Holy Strength
        = opp graveyard Pacifism
    """,
    "reliquary their turn": """
        me: Essence Reliquary; Hill Giant
        start: opp main
        = me cant activate Essence Reliquary
    """,
    "portal": """
        me: Portal of Sanctuary; Hill Giant; Holy Strength (on Hill Giant)
        opp: Pacifism (on Hill Giant)
        activate Portal of Sanctuary -> Hill Giant
        = me hand Hill Giant; Holy Strength
        = opp hand Pacifism
    """,
    "cloak hand": """
        me hand: Cloak and Dagger, Entwined; Shock
        opp: Hill Giant
        opp hand: Murder; Island
        cast Cloak and Dagger, Entwined -> opp; Hill Giant; Murder
        = opp exile Murder
        = opp board Hill Giant
        cast Shock -> Cloak and Dagger, Entwined
        = opp hand Murder; Island
    """,
    "cloak creature": """
        me hand: Cloak and Dagger, Entwined; Shock
        opp: Hill Giant
        opp hand: Murder; Island
        cast Cloak and Dagger, Entwined -> opp; Hill Giant; Hill Giant
        = opp exile Hill Giant
        = opp hand Murder; Island
        cast Shock -> Cloak and Dagger, Entwined
        = opp board Hill Giant
    """,
    "cloak nothing": """
        me hand: Cloak and Dagger, Entwined
        opp: Hill Giant
        opp hand: Murder
        cast Cloak and Dagger, Entwined -> opp; Hill Giant; none
        = opp exile none
    """,
    "doctor": """
        me: The Fifteenth Doctor
        me library: Sol Ring; Millstone; Shock
        attack The Fifteenth Doctor -> Millstone
        = me hand Millstone
        = me graveyard Sol Ring; Shock
    """,
    "meek again": """
        me: Meek Attack
        me hand: Goblin Piker; Hill Giant
        activate Meek Attack -> Goblin Piker
        = Goblin Piker has haste
        to opp upkeep
        = me graveyard Goblin Piker
        = me hand Hill Giant
    """,
    "meek too big": """
        me: Meek Attack
        me hand: Hill Giant
        activate Meek Attack
        = me hand Hill Giant
    """,
    "splinter": """
        me hand: Splinter, Aging Champion; Shock
        opp: Hill Giant (tapped)
        cast Splinter, Aging Champion -> Hill Giant
        = opp graveyard Hill Giant
        cast Shock -> Splinter, Aging Champion; opp
        = me library 29
        = opp library 29
    """,
    "summons": """
        me hand: Kamahl's Summons; Hill Giant; Memnite; Shock
        opp hand: Goblin Piker; Shock
        cast Kamahl's Summons -> Hill Giant; Memnite
        = me count Bear 2
        = opp count Bear 0
    """,
    "scales": """
        me: Noetic Scales; Hill Giant; Memnite; Grizzly Bears
        me hand: Shock; Shock
        start: opp end
        to my upkeep
        = me board Noetic Scales; Memnite; Grizzly Bears
    """,
    "scales theirs": """
        me: Noetic Scales
        opp: Hill Giant
        opp hand: none
        me hand: Shock; Shock; Shock; Shock
        start: my end
        to opp draw
        = opp board none
    """,
    "sanctifier": """
        me hand: Sanctifier en-Vec; Shock; Opt
        opp graveyard: Shock; Opt
        me graveyard: Murder; Island
        cast Sanctifier en-Vec
        = opp graveyard Opt
        = me graveyard Island
        cast Shock -> opp
        = me exile Murder; Shock
        cast Opt
        = me graveyard Island; Opt
    """,
    "sanctifier dies": """
        me hand: Murder; Murder
        me: Sanctifier en-Vec
        opp: Hill Giant; Air Elemental
        cast Murder -> Hill Giant
        = opp exile Hill Giant
        cast Murder -> Air Elemental
        = opp graveyard Air Elemental
    """,
    "grafstone": """
        me: Corrupted Grafstone
        me lands: none
        me graveyard: Shock
        me hand: Raging Goblin; Lantern Kami
        cast Raging Goblin
        = me board has Raging Goblin
    """,
    "grafstone other color": """
        me: Corrupted Grafstone
        me lands: none
        me graveyard: Shock
        me hand: Lantern Kami
        = me cant cast Lantern Kami
    """,
    "peace": """
        me: Peace in Our Time; Hill Giant
        start: my main
        to my combat -> yes
        = me cant attack Hill Giant
        = Peace in Our Time peace 1
        = me library 29
    """,
    "peace no": """
        me: Peace in Our Time; Hill Giant
        start: my main
        to my combat -> no
        = me can attack Hill Giant
        = Peace in Our Time peace 0
    """,
    "peace wins": """
        me: Peace in Our Time (peace 12)
        start: my main
        = Peace in Our Time peace 12
    """,
    "mirror": """
        me: Mirror of Fate
        me exile: Shock; Memnite; Murder
        activate Mirror of Fate -> Memnite; Shock
        = me library 2
    """,
    "dilemma": """
        me hand: Tell Me What You See
        cast Tell Me What You See -> opp; no
        = opp life 16
    """,
    "dilemma yes": """
        me hand: Tell Me What You See
        cast Tell Me What You See -> opp; yes
        = opp life 20
        = me library 29
    """,
    "touch": """
        me hand: Aethermage's Touch
        me library: Shock; Hill Giant; Memnite; Murder; Opt
        cast Aethermage's Touch -> Hill Giant
        = me board Hill Giant
        = me top Opt
        = me library 34
        to opp upkeep
        = me hand Hill Giant
    """,
    "touch none": """
        me hand: Aethermage's Touch
        me library: Shock; Hill Giant; Memnite; Murder; Opt
        cast Aethermage's Touch -> none
        = me board none
        = me top Opt
    """,
    "door again": """
        me: Evolving Door; Memnite; Hill Giant
        me library: Wastes; Goblin Piker
        activate Evolving Door -> Memnite; Goblin Piker; Goblin Piker
        = me board has Goblin Piker
        = me graveyard Memnite
        = me library 31
    """,
    "door colored": """
        me: Evolving Door; Hill Giant
        me library: Goblin Piker; Baleful Strix
        activate Evolving Door -> Baleful Strix; none
        = me exile Baleful Strix
    """,
    "fury": """
        me: Nick Fury, Spymaster; Goblin Piker
        me hand: Memnite; Air Elemental
        opp: Hill Giant
        attack Goblin Piker -> Memnite
        = Memnite tapped
        = Memnite has indestructible
        = opp life 17
        = me library 29
    """,
    "fury two": """
        me: Nick Fury, Spymaster; Goblin Piker
        me hand: Memnite
        attack Goblin Piker; Nick Fury, Spymaster
        = me hand Memnite
    """,
    "chekov": """
        me hand: Ensign Pavel Chekov
        opp library: Shock; Wastes; Shock; Memnite; Shock; Murder
        cast Ensign Pavel Chekov -> Wastes
        = opp library 31
        play Wastes
        = me board has Wastes
    """,
    "alexander": """
        me: Alexander, Ship's Fool
        me library: Hill Giant
        opp library: Shock
        activate Alexander, Ship's Fool
        = opp life 16
        = me hand Hill Giant
        = opp hand Shock
    """,
    "torch": """
        me hand: Torch the Tower
        opp: Goblin Piker
        cast Torch the Tower -> Goblin Piker
        = opp exile Goblin Piker
    """,
    "torch bargained": """
        me: Sol Ring
        me hand: Torch the Tower
        opp: Hill Giant
        cast Torch the Tower -> Optional cost 2; Hill Giant
        = opp exile Hill Giant
        = me board none
    """,
    "sphere": """
        me: Sphere of Annihilation (void 2); Memnite; Hill Giant
        opp: Goblin Piker; Sol Ring
        opp graveyard: Memnite; Shock; Hill Giant
        start: opp end
        to my draw
        = me board Hill Giant
        = opp board Sol Ring
        = opp graveyard Shock; Hill Giant
    """,
    "rites": """
        me: Memnite; Hill Giant
        me hand: Rites of Initiation; Shock; Murder; Opt
        cast Rites of Initiation -> 2
        = Memnite 3/1
        = Hill Giant 5/3
        = me library 30
    """,
    "rites none": """
        me: Memnite
        me hand: Rites of Initiation; Shock
        cast Rites of Initiation -> 0
        = Memnite 1/1
        = me hand Shock
    """,
    "farewell": """
        me: Merfolk of the Pearl Trident
        me hand: Wanderwine Farewell
        opp: Hill Giant; Memnite
        cast Wanderwine Farewell -> Hill Giant; Memnite
        = opp hand Hill Giant; Memnite
        = me count Merfolk 3
    """,
    "farewell alone": """
        me hand: Wanderwine Farewell
        opp: Hill Giant
        cast Wanderwine Farewell -> Hill Giant
        = opp hand Hill Giant
        = me count Merfolk 0
    """,
    "crab": """
        me: Hill Giant
        me lands: 9 Island
        me hand: Wormfang Crab; Murder
        cast Wormfang Crab -> Hill Giant
        = me exile Hill Giant
    """,
    "crab leaves": """
        me: Hill Giant; Memnite
        me hand: Wormfang Crab; Murder
        cast Wormfang Crab -> Memnite
        = me exile Memnite
        cast Murder -> Wormfang Crab
        = me board has Memnite
    """,
    "grimoire": """
        me hand: Summoner's Grimoire; Air Elemental; Shock
        cast Summoner's Grimoire
        = me count Shaman 1
    """,
    "grimoire attack": """
        me: Summoner's Grimoire; Memnite
        me hand: Air Elemental
        activate Summoner's Grimoire -> Memnite
        attack Memnite -> Air Elemental
        = me board has Air Elemental
        = opp life 19
        = me untapped 17
    """,
    "grimoire enchantment": """
        me: Summoner's Grimoire; Memnite
        me hand: Boon Satyr
        activate Summoner's Grimoire -> Memnite
        attack Memnite -> Boon Satyr
        = Boon Satyr tapped
        = opp life 15
    """,
    "say": """
        me hand: Say Its Name
        me library: Shock; Memnite; Wastes
        cast Say Its Name -> yes; Memnite
        = me hand Memnite
        = me graveyard Shock; Wastes; Say Its Name
    """,
    "say thrice": """
        me graveyard: Say Its Name; Say Its Name; Say Its Name
        me library: Altanak, the Thrice-Called; Shock
        activate Say Its Name -> mode 1; Altanak, the Thrice-Called
        = me board has Altanak, the Thrice-Called
        = me exile 3 Say Its Name
    """,
    "say twice": """
        me graveyard: Say Its Name; Say Its Name
        = me cant activate Say Its Name
    """,
    "spinner": """
        me: Arachnus Spinner
        me library: Shock; Arachnus Web
        opp: Hill Giant
        activate Arachnus Spinner -> Hill Giant; mode 1; Arachnus Web
        = me board Arachnus Spinner; Arachnus Web
        = opp cant attack Hill Giant
    """,
    "spinner graveyard": """
        me: Arachnus Spinner
        me graveyard: Arachnus Web
        me library: Shock
        opp: Hill Giant
        activate Arachnus Spinner -> Hill Giant; mode 2
        = me board Arachnus Spinner; Arachnus Web
        = me top Shock
    """,
    "executioner": """
        me graveyard: Risen Executioner; Hill Giant; Memnite; Shock
        cast Risen Executioner
        = me board Risen Executioner
        = me untapped 14
    """,
    "technician": """
        me hand: Possibility Technician
        me library: Shock
        cast Possibility Technician
        = me exile Shock
        to opp upkeep
        to my main
        = me can cast Shock
    """,
    "technician gone": """
        me hand: Possibility Technician; Murder
        me library: Shock
        cast Possibility Technician
        cast Murder -> Possibility Technician
        = me cant cast Shock
    """,
    "prison": """
        me hand: Thought Prison
        opp hand: Shock; Opt; Goblin Piker; Murder
        cast Thought Prison -> opp; yes; Goblin Piker
        = opp exile Goblin Piker
        to opp main
        opp cast Opt
        = opp life 20
        opp cast Shock -> me
        = opp life 18
    """,
    "prison refused": """
        me hand: Thought Prison; Memnite
        opp hand: Goblin Piker
        cast Thought Prison -> opp; no
        = opp hand Goblin Piker
        cast Memnite
        = me life 20
    """,
    "glass": """
        me: Scrying Glass
        opp hand: Shock; Goblin Piker; Island
        activate Scrying Glass -> opp; 2; red
        = me library 29
    """,
    "glass wrong": """
        me: Scrying Glass
        opp hand: Shock; Goblin Piker; Island
        activate Scrying Glass -> opp; 1; red
        = me library 30
    """,
    "struggle": """
        me hand: Struggle for Sanity
        opp hand: Shock; Opt; Murder; Memnite; Island
        cast Struggle for Sanity -> opp; Shock; Murder; Opt; Memnite
        = opp hand Shock; Opt; Island
        = opp graveyard Murder; Memnite
    """,
    "struggle empty": """
        me hand: Struggle for Sanity
        cast Struggle for Sanity -> opp
        = opp hand none
    """,
    "guardian": """
        me: Hill Giant
        me hand: Wicked Guardian
        cast Wicked Guardian -> Hill Giant
        = Hill Giant damage 2
        = me library 29
    """,
    "guardian no": """
        me: Hill Giant
        me hand: Wicked Guardian
        cast Wicked Guardian -> none
        = me library 30
    """,
    "growth": """
        me: Malignant Growth (growth 2)
        start: my end
        to opp main
        = opp hand 3 Wastes
        = opp life 18
    """,
    "wasp": """
        me: Wasp, Shrinking Savior
        opp: Goblin Piker; Hill Giant
        attack Wasp, Shrinking Savior -> Goblin Piker
        = Goblin Piker -1/1
        = me library 29
    """,
    "wasp none": """
        me: Wasp, Shrinking Savior
        opp: Hill Giant
        attack Wasp, Shrinking Savior -> Hill Giant
        = Hill Giant 0/3
        = me library 30
    """,
    "silence": """
        me hand: Swift Silence
        opp hand: Shock
        start: opp main
        opp cast Shock -> me ...
        cast Swift Silence
        = opp graveyard Shock
        = me life 20
        = me library 29
    """,
    "librarian": """
        me: Orcish Librarian
        activate Orcish Librarian
        = me exile 4 Wastes
        = me library 26
    """,
    "durnan": """
        me: Durnan of the Yawning Portal
        me library: Air Elemental; Shock; Shock; Opt
        attack Durnan of the Yawning Portal -> Air Elemental
        = me exile Air Elemental
        = me library 33
        cast Air Elemental
        = me board has Air Elemental
        = me untapped 16
    """,
    "magus": """
        me: Magus of the Mind
        me hand: Opt
        activate Magus of the Mind
        = me exile Wastes
    """,
    "magus two": """
        me: Magus of the Mind
        me hand: Shock
        me lands: 2 Island; Mountain
        cast Shock -> opp
        activate Magus of the Mind
        = me exile 2 Wastes
        play Wastes
        = me board has Wastes
    """,
    "colossus": """
        me hand: Quarry Colossus
        opp: Hill Giant
        opp library: Shock; Opt; Murder; Memnite; Island
        cast Quarry Colossus -> Hill Giant
        = opp library 36
        = opp top Shock
        = opp board none
    """,
    "colossus no plains": """
        me hand: Quarry Colossus
        me lands: 0 Plains
        opp: Hill Giant
        = me cant cast Quarry Colossus
    """,
    "scalpelexis": """
        me: Scalpelexis
        opp library: Shock; Shock; Opt; Murder; Shock; Opt; Murder; Memnite
        attack Scalpelexis
        = opp exile 3 Shock; 2 Opt; 2 Murder; Memnite
    """,
    "dissector": """
        me: Thought Dissector
        opp library: Shock; Memnite; Opt
        activate Thought Dissector -> 3; opp
        = me board Memnite
        = opp graveyard Shock
        = opp top Opt
    """,
    "dissector short": """
        me: Thought Dissector
        opp library: Shock; Opt; Memnite
        activate Thought Dissector -> 2; opp
        = me board Thought Dissector
        = opp graveyard Shock; Opt
        = opp top Memnite
    """,
    "strip": """
        me: Bösium Strip
        me graveyard: Opt; Memnite; Shock
        activate Bösium Strip
        = me cant cast Opt
        cast Shock -> opp
        = opp life 18
        = me exile Shock
    """,
    "heretic": """
        me: Heretic's Punishment
        me library: Hill Giant; Shock; Island; Murder
        activate Heretic's Punishment -> opp
        = opp life 16
        = me graveyard Hill Giant; Shock; Island
    """,
    "nexus": """
        me: Parallax Nexus (fade 5)
        opp hand: Shock; Opt
        me hand: Naturalize
        activate Parallax Nexus -> opp; Shock
        = opp exile Shock
        cast Naturalize -> Parallax Nexus
        = opp hand Shock; Opt
    """,
    "expel": """
        me hand: Expel the Unworthy
        opp: Hill Giant; Goblin Piker
        = cast Expel the Unworthy targets Goblin Piker
        cast Expel the Unworthy -> Goblin Piker
        = opp exile Goblin Piker
        = opp life 22
    """,
    "expel kicked": """
        me hand: Expel the Unworthy
        opp: Hill Giant; Goblin Piker
        cast Expel the Unworthy -> kicked 2; Hill Giant
        = opp exile Hill Giant
        = opp life 24
    """,
    "remove": """
        me: Hill Giant; Holy Strength (on Hill Giant); Serra's Blessing
        opp: Goblin Piker; Pacifism (on Hill Giant); Gravitational Shift
        me hand: Remove Enchantments
        cast Remove Enchantments
        = me hand Holy Strength; Serra's Blessing
        = opp graveyard Pacifism
        = opp board Goblin Piker; Gravitational Shift
    """,
    "contempt": """
        opp: Hill Giant
        me hand: Contempt
        cast Contempt -> Hill Giant
        to opp main
        opp attack Hill Giant
        = me life 17
        = opp hand Hill Giant; Wastes
        = me hand Contempt
    """,
    "linessa": """
        me: Linessa, Zephyr Mage
        me hand: Linessa, Zephyr Mage; Shock
        opp: Hill Giant; Sol Ring; Gravitational Shift
        opp lands: Island
        activate Linessa, Zephyr Mage #2 -> opp
        = opp board none
        = opp hand Hill Giant; Sol Ring; Gravitational Shift; Island
    """,
    "recruitment": """
        me hand: Recursive Recruitment
        cast Recursive Recruitment
        = me count Wizard 2
        = Cadet 2/2
    """,
    "recruitment back": """
        me graveyard: Recursive Recruitment; Shock; Opt; Murder; Memnite; Island; Island
        cast Recursive Recruitment
        = Cadet 4/4
    """,
    "serpent": """
        me hand: Bladecoil Serpent
        me lands: 10 Island
        cast Bladecoil Serpent -> 4
        = me library 25
        = Bladecoil Serpent lacks haste
    """,
    "serpent red": """
        me hand: Bladecoil Serpent
        me lands: 7 Mountain
        opp hand: Shock
        cast Bladecoil Serpent -> 1
        = me library 30
        = Bladecoil Serpent 8/4
        = Bladecoil Serpent has haste
    """,
    "bandits": """
        me hand: Masked Bandits
        me lands: 6 Island; 2 Swamp
        activate Masked Bandits -> Island
        = me exile Masked Bandits
        = me cant cast Masked Bandits
    """,
    "bandits lent": """
        me hand: Masked Bandits
        me lands: 8 Island; 2 Swamp; 2 Mountain; Plains
        activate Masked Bandits -> Plains
        = me can cast Masked Bandits
    """,
    "emrakul": """
        me hand: Emrakul, the Exigent Doom
        me lands: 16 Island
        activate Emrakul, the Exigent Doom -> Island
        cast Emrakul, the Exigent Doom
        = me board Emrakul, the Exigent Doom
        = me untapped 16
    """,
    "conscience": """
        opp: Craw Wurm
        me: Goblin Piker; Raging Goblin; Hill Giant
        me hand: Weight of Conscience
        cast Weight of Conscience -> Craw Wurm
        activate Weight of Conscience
        = opp exile Craw Wurm
    """,
    "conscience alone": """
        opp: Craw Wurm
        me: Raging Goblin; Hill Giant
        me hand: Weight of Conscience
        cast Weight of Conscience -> Craw Wurm
        = me cant activate Weight of Conscience
    """,
    "folio": """
        me: Illuminated Folio
        me hand: Shock; Goblin Piker; Opt
        activate Illuminated Folio
        = me library 29
    """,
    "folio none": """
        me: Illuminated Folio
        me hand: Shock; Opt; Island
        = me cant activate Illuminated Folio
    """,
    "nivmagus": """
        me: Nivmagus Elemental
        me hand: Shock; Memnite
        = me cant activate Nivmagus Elemental
        cast Shock -> opp ...
        activate Nivmagus Elemental
        = Nivmagus Elemental 3/4
        = me exile Shock
        = opp life 20
    """,
    "tallowisp": """
        me: Tallowisp
        me hand: Lantern Kami
        me library: Holy Strength; Wild Growth; Shock
        cast Lantern Kami -> yes; Holy Strength
        = me hand Holy Strength
    """,
    "exorcism": """
        me hand: Thraben Exorcism
        me: Hill Giant; Lantern Kami
        opp: Gravitational Shift; Sol Ring; Baithook Angler
        = cast Thraben Exorcism targets Lantern Kami; Gravitational Shift; Baithook Angler
        cast Thraben Exorcism -> Gravitational Shift
        = opp exile Gravitational Shift
    """,
    "obelisk": """
        me: Obelisk of Undoing; Hill Giant
        activate Obelisk of Undoing -> Hill Giant
        = me hand Hill Giant
    """,
    "burst": """
        me hand: Aether Burst
        opp: Hill Giant; Memnite; Goblin Piker
        opp graveyard: Aether Burst
        = cast Aether Burst targets Hill Giant; Memnite; Goblin Piker (0 to 2)
        cast Aether Burst -> Hill Giant; Memnite
        = opp hand Hill Giant; Memnite
    """,
    "ritual": """
        me hand: Exclusion Ritual; Memnite
        opp: Memnite
        cast Exclusion Ritual -> Memnite
        = opp exile Memnite
        = me cant cast Memnite
    """,
    "crown": """
        me: Crown of Convergence; Hill Giant; Memnite; Wind Drake
        me library: Goblin Piker; Shock
        = Hill Giant 4/4
        = Memnite 1/1
        = Wind Drake 2/2
        activate Crown of Convergence
        = me top Shock
        = Hill Giant 3/3
    """,
    "golem": """
        me hand: Mirror Golem; Shock; Murder
        opp graveyard: Memnite
        opp: Hill Giant
        cast Mirror Golem -> Memnite; yes
        = opp exile Memnite
        = me cant activate Mirror Golem
    """,
    "paleontologist": """
        me: Intrepid Paleontologist
        me graveyard: Colossal Dreadmaw; Hill Giant
        activate Intrepid Paleontologist #1 -> Colossal Dreadmaw
        activate Intrepid Paleontologist #1 -> Hill Giant
        = me cant cast Hill Giant
        cast Colossal Dreadmaw
        = Colossal Dreadmaw finality 1
    """,
    "immortal": """
        me graveyard: Mister Immortal
        activate Mister Immortal
        = Mister Immortal tapped
    """,
    "immortal exiled": """
        me exile: Mister Immortal
        activate Mister Immortal
        = Mister Immortal tapped
    """,
    "boomerang": """
        me: Hill Giant; Razor Boomerang (on Hill Giant)
        activate Hill Giant -> opp
        = opp life 19
        = me hand Razor Boomerang
        = Hill Giant tapped
    """,
    "ursine": """
        me: Memnite
        me hand: Evercoat Ursine
        me library: Hill Giant; Shock; Opt; Murder; Memnite; Shock
        cast Evercoat Ursine -> Hill Giant; Murder
        = me library 34
        to opp upkeep
        to my main
        attack Evercoat Ursine -> Hill Giant
        = me board has Hill Giant
    """,
    "ursine nothing": """
        me: Evercoat Ursine
        attack Evercoat Ursine
        = opp life 14
    """,
    "soul jar": """
        me lands: 9 Swamp; 4 Forest
        me: Serpent's Soul-Jar; Llanowar Elves; Elvish Visionary; Memnite
        me hand: Murder; Murder; Murder
        cast Murder -> Llanowar Elves
        cast Murder -> Elvish Visionary
        cast Murder -> Memnite
        = me exile Llanowar Elves; Elvish Visionary
        = me cant cast Llanowar Elves
        activate Serpent's Soul-Jar
        = me life 18
        cast Llanowar Elves
        = me cant cast Elvish Visionary
    """,
    "idol": """
        me hand: Idol of Endurance; Naturalize
        me graveyard: Goblin Piker; Hill Giant; Memnite; Shock
        cast Idol of Endurance
        = me graveyard Hill Giant; Shock
        = me exile Goblin Piker; Memnite
        activate Idol of Endurance
        cast Goblin Piker
        = me untapped 15
        = me cant cast Memnite
        cast Naturalize -> Idol of Endurance
        = me graveyard Hill Giant; Shock; Memnite; Idol of Endurance; Naturalize
    """,
    "lucius": """
        me: Lucius the Eternal
        me hand: Murder; Murder
        opp: Hill Giant
        cast Murder -> Lucius the Eternal; Hill Giant
        = me exile Lucius the Eternal
        cast Murder -> Hill Giant
        = me board Lucius the Eternal
    """,
    "rest": """
        me hand: Long Rest
        me life: 5
        me graveyard: Memnite; Shock; Opt; Hill Giant
        cast Long Rest -> 2; Memnite; Shock
        = me hand Memnite; Shock
        = me life 5
        = me exile Long Rest
    """,
    "rest eight": """
        me hand: Long Rest
        me life: 5
        me lands: 11 Forest
        me graveyard: Island; Shock; Goblin Piker; Murder; Hill Giant; Air Elemental; Craw Wurm; Colossal Dreadmaw; Memnite; Shivan Dragon; Emrakul, the Aeons Torn
        cast Long Rest -> 8; Memnite; Shock; Goblin Piker; Murder; Hill Giant; Air Elemental; Shivan Dragon; Emrakul, the Aeons Torn
        = me life 20
    """,
    "toluz": """
        me: Toluz, Clever Conductor
        me hand: Cathartic Reunion; Shock; Opt; Murder
        cast Cathartic Reunion -> Shock; Opt
        = me exile Shock; Opt
        cast Murder -> Toluz, Clever Conductor
        = me hand Shock; Opt; 3 Wastes
    """,
    "starcage": """
        me hand: Pinnacle Starcage; Naturalize
        me: Memnite
        opp: Goblin Piker; Sol Ring; Hill Giant
        me lands: 9 Plains; 3 Forest
        cast Pinnacle Starcage
        = opp exile Goblin Piker; Sol Ring
        = me exile Memnite
        cast Naturalize -> Pinnacle Starcage
        = opp board Goblin Piker; Sol Ring; Hill Giant
        = me board Memnite
    """,
    "starcage broken": """
        me hand: Pinnacle Starcage
        opp: Goblin Piker; Sol Ring; Hill Giant
        me lands: 12 Plains
        cast Pinnacle Starcage
        activate Pinnacle Starcage
        = opp graveyard Goblin Piker; Sol Ring
        = me count Robot 2
        = me graveyard Pinnacle Starcage
    """,
    "dredging": """
        me hand: Aphetto Dredging
        me graveyard: Goblin Piker; Raging Goblin; Hill Giant
        cast Aphetto Dredging -> Goblin Piker; Raging Goblin
        = me hand Goblin Piker; Raging Goblin
    """,
    "chimes": """
        me: Sphinx of the Chimes
        me hand: Shock; Shock; Opt
        activate Sphinx of the Chimes
        = me hand Opt; 4 Wastes
    """,
    "chimes none": """
        me: Sphinx of the Chimes
        me hand: Shock; Opt; Island; Island
        = me cant activate Sphinx of the Chimes
    """,
    "arbiter": """
        me hand: Alhammarret, High Arbiter
        opp hand: Shock; Opt; Island
        cast Alhammarret, High Arbiter -> Shock
        to opp main
        = opp cant cast Shock
        = opp can cast Opt
    """,
    "arbiter discarded": """
        me hand: Alhammarret, High Arbiter; Mind Rot
        me lands: 14 Swamp; 4 Island
        opp hand: Shock; Shock; Shock; Island
        cast Alhammarret, High Arbiter
        cast Mind Rot -> opp; Shock; Shock
        to opp main
        = opp cant cast Shock
    """,
    "gecko": """
        me: Mondo Gecko
        me hand: Memnite
        opp hand: Shock
        activate Mondo Gecko -> red
        = Mondo Gecko is red
        = Mondo Gecko isnt blue
    """,
    "winter": """
        me graveyard: Winter Soldier, Icy Assassin
        me: Short Sword
        activate Winter Soldier, Icy Assassin -> Short Sword
        = Winter Soldier, Icy Assassin finality 1
        = Winter Soldier, Icy Assassin 5/3
    """,
    "rebuttal": """
        me hand: Psychic Rebuttal
        me graveyard: Shock; Opt
        opp hand: Shock
        start: opp main
        opp cast Shock -> me ...
        cast Psychic Rebuttal -> Shock; yes; opp
        = opp life 18
        = me life 20
    """,
    "rebuttal alone": """
        me hand: Psychic Rebuttal
        me graveyard: Shock
        opp hand: Shock
        start: opp main
        opp cast Shock -> me ...
        cast Psychic Rebuttal -> Shock
        = opp life 20
        = me life 20
    """,
    "sands": """
        me hand: Sift Through Sands; Peer Through Depths; Reach Through Mists; Island
        me library: 12 Island; The Unspeakable
        cast Peer Through Depths
        cast Reach Through Mists
        cast Sift Through Sands -> Island; yes; The Unspeakable
        = me board The Unspeakable
    """,
    "sands alone": """
        me hand: Sift Through Sands; Reach Through Mists; Island
        me library: 12 Island; The Unspeakable
        cast Reach Through Mists
        cast Sift Through Sands -> Island
        = me board none
    """,
    "lair": """
        me: Elkin Lair
        me hand: Shock
        start: opp end
        to my main
        = me exile Shock
        = me can cast Shock
        to opp upkeep
        = me graveyard Shock
    """,
    "thief": """
        me: Grimoire Thief
        opp library: Shock; Opt; Memnite
        opp hand: Shock; Shock; Murder
        attack Grimoire Thief -> opp
        = opp library 30
        opp cast Shock -> me ...
        activate Grimoire Thief
        = opp life 18
        = me life 20
        = opp exile Shock; Opt; Memnite
    """,
    "lich": """
        me: Nefarious Lich
        me graveyard: Shock; Opt; Memnite
        opp hand: Shock
        start: opp main
        opp cast Shock -> me; Memnite; Opt
        = me life 20
        = me graveyard Shock
    """,
    "serpent again": """
        me graveyard: Lochmere Serpent
        opp graveyard: Shock; Opt; Memnite; Murder; Island
        activate Lochmere Serpent
        = me hand Lochmere Serpent
        = opp graveyard none
    """,
    "serpent four": """
        me graveyard: Lochmere Serpent
        opp graveyard: Shock; Opt; Memnite; Murder
        = me cant activate Lochmere Serpent
    """,
    "future": """
        me hand: Once and Future
        me lands: Forest; 3 Island
        me graveyard: Shock; Opt
        cast Once and Future -> Shock; Opt
        = me hand Shock
        = me top Opt
        = me exile Once and Future
    """,
    "future adamant": """
        me hand: Once and Future
        me lands: 4 Forest
        me graveyard: Shock; Opt
        cast Once and Future -> Shock; Opt
        = me hand Shock; Opt
    """,
    "maker": """
        me hand: Shai-Hulud
        me: Sol Ring; Hill Giant
        opp: Mox Pearl; Millstone; Darksteel Myr
        me library: Forest; Forest; Island
        cast Shai-Hulud -> Forest; Forest
        = me library 31
        = opp board Darksteel Myr
        = me board Hill Giant; Shai-Hulud
    """,
    "maker one": """
        me hand: Shai-Hulud
        me: Hill Giant
        opp: Mox Pearl; Millstone
        me library: Forest; Forest; Island
        cast Shai-Hulud -> Forest
        = me library 32
    """,
    "mistcaller": """
        me: Mistcaller
        me hand: Reanimate; Memnite
        me graveyard: Hill Giant
        activate Mistcaller
        cast Reanimate -> Hill Giant
        = me exile Hill Giant
        cast Memnite
        = me board Memnite
    """,
    "crypt": """
        me: Breathstealer's Crypt
        me library: Hill Giant; Shock
        me hand: Reach Through Mists; Reach Through Mists
        cast Reach Through Mists -> no
        = me graveyard Hill Giant; Reach Through Mists
        cast Reach Through Mists
        = me hand Shock
        = me life 20
    """,
    "crypt paid": """
        me: Breathstealer's Crypt
        me library: Hill Giant
        me hand: Reach Through Mists
        cast Reach Through Mists -> yes
        = me hand Hill Giant
        = me life 17
    """,
    "trudge": """
        me graveyard: Sproutback Trudge
        me hand: Angel's Mercy
        me lands: 14 Forest; 4 Plains
        cast Angel's Mercy
        to my end -> Sproutback Trudge
        resolve
        = me board Sproutback Trudge
    """,
    "trudge none": """
        me graveyard: Sproutback Trudge
        me lands: 14 Forest; 4 Plains
        to my end
        resolve
        = me graveyard Sproutback Trudge
    """,
    "departed": """
        me graveyard: Dearly Departed
        me hand: Elite Vanguard; Memnite
        cast Elite Vanguard
        = Elite Vanguard 3/2
        cast Memnite
        = Memnite 1/1
    """,
    "darigaaz": """
        me: Darigaaz Reincarnated
        me hand: Murder
        cast Murder -> Darigaaz Reincarnated
        = me exile Darigaaz Reincarnated
        to opp main
        to my main
        = me exile Darigaaz Reincarnated
        to opp main
        to my main
        to opp main
        to my main
        = me board Darigaaz Reincarnated
    """,
    "hallow": """
        me hand: All Hallow's Eve
        me graveyard: Hill Giant; Shock
        opp graveyard: Memnite
        cast All Hallow's Eve
        = me exile All Hallow's Eve
        to opp main
        to my main
        = me exile All Hallow's Eve
        to opp main
        to my main
        = me board Hill Giant
        = opp board Memnite
        = me graveyard Shock; All Hallow's Eve
    """,
    "responder": """
        me: First Responder; Hill Giant
        start: my main2
        to opp upkeep -> Hill Giant
        = me hand Hill Giant
        = First Responder 6/6
    """,
    "responder no": """
        me: First Responder; Hill Giant
        start: my main2
        to opp upkeep
        = First Responder 3/3
    """,
    "primordial": """
        me hand: Diluvian Primordial
        opp graveyard: Shock; Memnite
        cast Diluvian Primordial -> Shock; Shock; opp
        = opp life 18
        = opp exile Shock
    """,
}

KINDS = [
    "Adventure",
    "Advisor",
    "Ally",
    "Angel",
    "Arcane",
    "Artificer",
    "Assassin",
    "Astartes",
    "Aura",
    "Avatar",
    "Background",
    "Bat",
    "Bear",
    "Beast",
    "Bird",
    "Bison",
    "Book",
    "Borg",
    "Case",
    "Chandra",
    "Citizen",
    "Cleric",
    "Construct",
    "Crab",
    "Demon",
    "Desert",
    "Detective",
    "Devil",
    "Dinosaur",
    "Doctor",
    "Dog",
    "Dragon",
    "Druid",
    "Elder",
    "Eldrazi",
    "Elemental",
    "Elf",
    "Equipment",
    "Eternal",
    "Faerie",
    "Fox",
    "Fungus",
    "Giant",
    "Goblin",
    "God",
    "Golem",
    "Halfling",
    "Hero",
    "Horror",
    "Human",
    "Hydra",
    "Insect",
    "Island",
    "Kavu",
    "Kirin",
    "Klingon",
    "Knight",
    "Kor",
    "Lizard",
    "Mercenary",
    "Merfolk",
    "Monk",
    "Mutant",
    "Nightmare",
    "Ninja",
    "Nixilis",
    "Noble",
    "Officer",
    "Ogre",
    "Orc",
    "Otter",
    "Phyrexian",
    "Pilot",
    "Pirate",
    "Plains",
    "Raccoon",
    "Rat",
    "Robot",
    "Rogue",
    "Saga",
    "Samurai",
    "Saproling",
    "Scientist",
    "Serpent",
    "Shade",
    "Shaman",
    "Shapeshifter",
    "Soldier",
    "Sorcerer",
    "Sphinx",
    "Spider",
    "Spirit",
    "Spy",
    "Swamp",
    "Tower",
    "Treasure",
    "Treefolk",
    "Turtle",
    "Vampire",
    "Villain",
    "Vulcan",
    "Warlock",
    "Warrior",
    "Wizard",
    "Wolf",
    "Wurm",
    "Zombie",
    "Time Lord",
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
