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
}

KINDS = [
    "Adventure",
    "Ally",
    "Angel",
    "Assassin",
    "Aura",
    "Avatar",
    "Background",
    "Bat",
    "Beast",
    "Bird",
    "Borg",
    "Case",
    "Chandra",
    "Citizen",
    "Cleric",
    "Construct",
    "Demon",
    "Detective",
    "Devil",
    "Dinosaur",
    "Dragon",
    "Druid",
    "Elder",
    "Elf",
    "Equipment",
    "Fox",
    "Giant",
    "Goblin",
    "God",
    "Halfling",
    "Hero",
    "Horror",
    "Human",
    "Knight",
    "Kor",
    "Mercenary",
    "Merfolk",
    "Monk",
    "Nixilis",
    "Ogre",
    "Otter",
    "Phyrexian",
    "Pirate",
    "Robot",
    "Rogue",
    "Saga",
    "Samurai",
    "Saproling",
    "Shade",
    "Shaman",
    "Shapeshifter",
    "Soldier",
    "Sphinx",
    "Spider",
    "Treasure",
    "Turtle",
    "Vampire",
    "Villain",
    "Warlock",
    "Warrior",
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
