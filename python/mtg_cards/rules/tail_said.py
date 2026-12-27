"""What one card or a few say, sentence by sentence, with what that is.

`SAID` has the words of an instruction, the targets it announces, and what it does. `%1` is what
the first group of the pattern means as a number, and `%X` the X that was announced.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from mtg_cards.parse import NUM, Refused, Text, number, rule

HAND = "In(Hand), OwnedBy(Target(0))"
YARD = "In(Graveyard), OwnedBy(Target(0))"
MINE = "ControlledBy(You)"
ALL = "N(1000)"
PLAYER, CREATURE = "(what: [Player])", "(what: [Type(Creature)])"
OPPONENT = "(what: [Opponent])"
SPELL = "In(Stack), Spell"
#: What a list of kinds of cards has to do with each of them.
COLORS = ("White", "Blue", "Black", "Red", "Green")
PERMANENTS = ("Artifact", "Battle", "Creature", "Enchantment", "Land", "Planeswalker")


def revealed(who: str = "Target(0)") -> str:
    return f"Reveal(what: All([In(Hand), OwnedBy({who})]))"


def each_keeps(who: str, choices: list[str], then: str) -> list[str]:
    """Each of these players chooses, and then it happens to all of them at the same time."""
    own = 'ControlledBy(Slot("p"))'
    each = [
        f'Choose(who: Slot("p"), from: [{c.format(own)}], slot: "kept {i}")'
        if "min:" not in c
        else f'Choose(who: Slot("p"), {c.format(own)}, slot: "kept {i}")'
        for i, c in enumerate(choices)
    ]
    slots = ", ".join(['Slot("chosen")', *(f'Slot("kept {i}")' for i in range(len(choices)))])
    return [
        'Note(what: Each([]), slot: "chosen")',
        f'ForEach(what: {who}, slot: "p", do: [{", ".join(each)}, '
        f'Note(what: Each([{slots}]), slot: "chosen")])',
        then,
    ]


def one_by_one(kinds: list[str], zone: str, to: str, slot: str = "back") -> list[str]:
    """Up to one of each of these, no card twice, and then all of them together."""
    out = [f'Note(what: Each([]), slot: "{slot}")']
    for k in kinds:
        out.append(
            f'Choose(from: [{k}, {zone}, OwnedBy(You), Not(Among(Slot("{slot}")))], min: N(0), slot: "one")'
        )
        out.append(f'Note(what: Each([Slot("{slot}"), Slot("one")]), slot: "{slot}")')
    return [*out, f'Move(what: Slot("{slot}"), to: {to}, slot: "{slot}")']


SAID: list[tuple[str, list[str], list[str]]] = [
    # ---- Spells ----
    (
        rf"counter up to ({NUM}) target spells",
        [f"(what: [{SPELL}], min: N(0), max: %1)"],
        ["Counter(Target(0))"],
    ),
    (
        rf"counter up to ({NUM}) target spells and/or abilities",
        ["(what: [In(Stack)], min: N(0), max: %1)"],
        ["Counter(Target(0))"],
    ),
    (
        r"counter target spell\. You may cast a spell that shares a card type with it from your hand"
        r" without paying its mana cost",
        [f"(what: [{SPELL}])"],
        [
            "Counter(Target(0))",
            "CastFree(what: All([In(Hand), OwnedBy(You), Not(Type(Land)), SharesCardType(Target(0))]))",
        ],
    ),
    # ---- From one zone to another ----
    (
        r"shuffle all creature cards from target player's graveyard into that player's library",
        [PLAYER],
        [f"Move(what: All([Type(Creature), {YARD}]), to: Library)", "Shuffle(who: Target(0))"],
    ),
    (
        r"exile all artifacts, creatures, and lands from the battlefield, all cards from all graveyards, "
        r"and all cards from all hands",
        [],
        [
            "Move(what: All([OneOf([AllOf([In(Battlefield), OneOf([Type(Artifact), Type(Creature), "
            "Type(Land)])]), In(Graveyard), In(Hand)])]), to: Exile)"
        ],
    ),
    (
        r"exile all creatures and graveyards",
        [],
        [
            "Move(what: All([OneOf([AllOf([In(Battlefield), Type(Creature)]), In(Graveyard)])]), to: Exile)"
        ],
    ),
    (
        r"exile all cards from target player's hand and graveyard",
        [PLAYER],
        ["Move(what: All([OneOf([In(Hand), In(Graveyard)]), OwnedBy(Target(0))]), to: Exile)"],
    ),
    (
        r"target opponent reveals their hand\. Exile all noncreature, nonland cards from that player's hand and graveyard",
        [OPPONENT],
        [
            revealed(),
            "Move(what: All([Not(Type(Creature)), Not(Type(Land)), OneOf([In(Hand), In(Graveyard)]), "
            "OwnedBy(Target(0))]), to: Exile)",
        ],
    ),
    (
        r"return all creatures on the battlefield and all creature cards in graveyards to their owners' hands",
        [],
        ["Move(what: All([Type(Creature), OneOf([In(Battlefield), In(Graveyard)])]), to: Hand)"],
    ),
    (
        r"exile any number of target creatures and all Auras attached to them",
        ["(what: [Type(Creature)], min: N(0), max: N(99))"],
        [
            'Move(what: Each([Target(0), All([Subtype("Aura"), AttachedTo([Among(Target(0))])])]), to: Exile)'
        ],
    ),
    (
        r"return target creature to its owner's hand\. You create a token that's a copy of that creature",
        [CREATURE],
        ["Move(what: Target(0), to: Hand)", "Create(token: CopyOf(of: Target(0)))"],
    ),
    (
        r"put target creature card from an opponent's graveyard onto the battlefield tapped under your control, "
        r"then exile that player's graveyard",
        ["(what: [Type(Creature), In(Graveyard), OwnedBy(Opponents)])"],
        [
            "Move(what: Target(0), to: Battlefield, under: You, tapped: true)",
            "Move(what: All([In(Graveyard), OwnedBy(Owner(Target(0)))]), to: Exile)",
        ],
    ),
    (
        r"exile X target cards from target player's graveyard\. For each card exiled this way, "
        r"that player loses 1 life and you gain 1 life",
        [PLAYER, f"(what: [{YARD}], min: %X, max: %X)"],
        [
            'Move(what: Target(1), to: Exile, slot: "gone")',
            'ForEach(what: Slot("gone"), slot: "one", do: [LoseLife(who: Target(0), amount: N(1)), '
            "GainLife(who: You, amount: N(1))])",
        ],
    ),
    (
        r"discard X cards, then return a card from your graveyard to your hand for each card discarded this way",
        [],
        [
            'Discard(who: You, count: %X, slot: "gone")',
            'Choose(from: [In(Graveyard), OwnedBy(You)], min: Count(Slot("gone")), max: Count(Slot("gone")), '
            'slot: "back")',
            'Move(what: Slot("back"), to: Hand)',
        ],
    ),
    (
        r"for each color, return up to one target (creature )?card of that color from your graveyard to your hand",
        [
            f"(what: [Color({c}), %KIn(Graveyard), OwnedBy(You)], min: N(0), max: N(1))"
            for c in COLORS
        ],
        [f"Move(what: Each([{', '.join(f'Target({i})' for i in range(5))}]), to: Hand)"],
    ),
    (
        r"for each permanent type, return up to one card of that type from your graveyard to the battlefield\. "
        r"You lose 3 life for each card returned this way",
        [],
        [
            *one_by_one([f"Type({k})" for k in PERMANENTS], "In(Graveyard)", "Battlefield"),
            'LoseLife(who: You, amount: Times(3, Count(Slot("back"))))',
        ],
    ),
    (
        r"choose a creature card with mana value 1 in your graveyard, then do the same for creature cards with "
        r"mana value 2 and 3\. Return those cards to the battlefield",
        [],
        [
            x.replace(", min: N(0)", "")
            for x in one_by_one(
                [f"Type(Creature), ManaValue(Eq, N({n}))" for n in (1, 2, 3)],
                "In(Graveyard)",
                "Battlefield",
            )
        ],
    ),
    (
        r"return a Pirate card from your graveyard to your hand, then do the same for Vampire, Dinosaur, and Merfolk",
        [],
        [
            x
            for k in ("Pirate", "Vampire", "Dinosaur", "Merfolk")
            for x in (
                f'Choose(from: [Subtype("{k}"), In(Graveyard), OwnedBy(You)], slot: "back")',
                'Move(what: Slot("back"), to: Hand)',
            )
        ],
    ),
    (
        r"choose target creature card in a graveyard that was put there from the battlefield this turn\. "
        r"Put that card onto the battlefield under your control",
        [
            "(what: [Type(Creature), In(Graveyard), Happened(when: Moves(from: Battlefield, to: Graveyard))])"
        ],
        ["Move(what: Target(0), to: Battlefield, under: You)"],
    ),
    # ---- Libraries ----
    (
        r"shuffle a card from your hand into your library",
        [],
        [
            'Choose(from: [In(Hand), OwnedBy(You)], slot: "shuffled")',
            'Move(what: Slot("shuffled"), to: Library)',
            "Shuffle()",
        ],
    ),
    (
        rf"search target player's library for up to ({NUM}) cards and exile them\. Then that player shuffles",
        [PLAYER],
        [
            'Search(of: Target(0), max: %1, slot: "gone")',
            'Move(what: Slot("gone"), to: Exile)',
            "Shuffle(who: Target(0))",
        ],
    ),
    (
        r"search target player's library for up to X cards, where X is the number of Swamps you control, "
        r"and exile them\. Then that player shuffles",
        [PLAYER],
        [
            f'Search(of: Target(0), max: Count(All([Subtype("Swamp"), {MINE}])), slot: "gone")',
            'Move(what: Slot("gone"), to: Exile)',
            "Shuffle(who: Target(0))",
        ],
    ),
    (
        r"scry 5, then reveal the top card of your library\. If it's a creature card, "
        r"you draw cards equal to its power and you gain life equal to its toughness",
        [],
        [
            "Act(act: Scry, count: N(5))",
            'Note(what: Top(), slot: "shown")',
            'Reveal(what: Slot("shown"))',
            'If(cond: Is(Slot("shown"), [Type(Creature)]), then: ['
            'Remember(slot: "tough", value: Toughness(Slot("shown"))), '
            'Draw(who: You, count: Power(Slot("shown"))), GainLife(who: You, amount: Stored("tough"))])',
        ],
    ),
    (
        r"choose any target\. Scry 3, then reveal the top card of your library\. "
        r"~ deals damage equal to that card's mana value to that permanent or player",
        ["(what: [AnyTarget])"],
        [
            "Act(act: Scry, count: N(3))",
            'Note(what: Top(), slot: "shown")',
            'Reveal(what: Slot("shown"))',
            'Damage(to: Target(0), amount: ManaValue(Slot("shown")))',
        ],
    ),
    (
        r"choose any target\. Draw three cards, then discard a card\. "
        r"~ deals damage equal to the discarded card's mana value to that permanent or player",
        ["(what: [AnyTarget])"],
        [
            "Draw(who: You, count: N(3))",
            'Discard(who: You, slot: "gone")',
            'Damage(to: Target(0), amount: ManaValue(Slot("gone")))',
        ],
    ),
    (
        r"choose a card name, then target player mills a card\. If a card with the chosen name was milled this way, "
        r"you draw two cards\. Otherwise, you draw a card",
        [PLAYER],
        [
            'ChooseWord(from: CardNames([]), slot: "name")',
            'Mill(who: Target(0), slot: "gone")',
            'If(cond: Compare(Count(Those(Slot("gone"), [Chosen("name")])), Ge, N(1)), '
            "then: [Draw(who: You, count: N(2))], or_else: [Draw(who: You)])",
        ],
    ),
    (
        r"choose a card name, then target player mills a card\. If a card with the chosen name was milled this way, "
        r"you gain life equal to its mana value",
        [PLAYER],
        [
            'ChooseWord(from: CardNames([]), slot: "name")',
            'Mill(who: Target(0), slot: "gone")',
            'If(cond: Compare(Count(Those(Slot("gone"), [Chosen("name")])), Ge, N(1)), '
            'then: [GainLife(who: You, amount: ManaValue(Slot("gone")))])',
        ],
    ),
    (
        r"choose a card type, then reveal the top four cards of your library\. Put all cards of the chosen type "
        r"revealed this way into your hand and the rest into your graveyard",
        [],
        [
            'ChooseWord(from: Any(CardType), slot: "kind")',
            'Note(what: Top(count: N(4)), slot: "shown")',
            'Reveal(what: Slot("shown"))',
            'Note(what: Those(Slot("shown"), [Chosen("kind")]), slot: "kept")',
            'Move(what: Those(Slot("shown"), [Not(Among(Slot("kept")))]), to: Graveyard)',
            'Move(what: Slot("kept"), to: Hand)',
        ],
    ),
    # ---- Hands ----
    (
        r"choose a color\. Target player reveals their hand and discards all cards of that color",
        [PLAYER],
        [
            'ChooseWord(from: Any(Color), slot: "color")',
            revealed(),
            f'Discard(who: Target(0), these: All([Chosen("color"), {HAND}]))',
        ],
    ),
    (
        r"choose a color\. Target player reveals their hand and you choose a card of that color from it\. "
        r"That player discards that card",
        [PLAYER],
        [
            'ChooseWord(from: Any(Color), slot: "color")',
            revealed(),
            f'Choose(from: [Chosen("color"), {HAND}], slot: "picked")',
            'Discard(who: Target(0), these: Slot("picked"))',
        ],
    ),
    (
        r"choose a card type\. Target opponent reveals their hand\. Create two 1/1 green Saproling creature tokens "
        r"for each card of the chosen type revealed this way",
        [OPPONENT],
        [
            'ChooseWord(from: Any(CardType), slot: "kind")',
            revealed(),
            f'Create(count: Times(2, Count(All([Chosen("kind"), {HAND}]))), token: New(colors: [Green], '
            'types: [Creature], subtypes: ["Saproling"], power: N(1), toughness: N(1)))',
        ],
    ),
    (
        r"choose a card type\. Target opponent reveals their hand\. ~ deals 3 damage to that player "
        r"for each card of the chosen type revealed this way",
        [OPPONENT],
        [
            'ChooseWord(from: Any(CardType), slot: "kind")',
            revealed(),
            f'Damage(to: Target(0), amount: Times(3, Count(All([Chosen("kind"), {HAND}]))))',
        ],
    ),
    (
        r"target player reveals their hand\. ~ deals damage to that player equal to the number of white cards in their hand",
        [PLAYER],
        [revealed(), f"Damage(to: Target(0), amount: Count(All([Color(White), {HAND}])))"],
    ),
    (
        r"target opponent reveals their hand\. You draw a card for each (Mountain and red|Forest and green) card in it",
        [OPPONENT],
        [revealed(), f"Draw(who: You, count: Count(All([%W, {HAND}])))"],
    ),
    (
        r"target player chooses a card in their hand and discards the rest",
        [PLAYER],
        [
            f'Choose(who: Target(0), from: [{HAND}], slot: "kept")',
            f'Discard(who: Target(0), these: All([{HAND}, Not(Among(Slot("kept")))]))',
        ],
    ),
    (
        r"target player draws cards equal to the number of cards in their hand, then discards that many cards",
        [PLAYER],
        [
            'Remember(slot: "many", value: HandSize(Target(0)))',
            'Draw(who: Target(0), count: Stored("many"))',
            'Discard(who: Target(0), count: Stored("many"))',
        ],
    ),
    (
        r"target player discards two cards, then draws as many cards as they discarded this way",
        [PLAYER],
        [
            'Discard(who: Target(0), count: N(2), slot: "gone")',
            'Draw(who: Target(0), count: Count(Slot("gone")))',
        ],
    ),
    (
        r"any number of target players each discard a number of cards equal to the greatest mana value among "
        r"permanents you control",
        ["(what: [Player], min: N(0), max: N(99))"],
        [f"Discard(who: Target(0), count: Highest(ManaValue, All([{MINE}])))"],
    ),
    (
        r"draw cards equal to the number of cards target opponent discarded this turn",
        [OPPONENT],
        ["Draw(who: You, count: HowOften(when: Discards(who: Target(0))))"],
    ),
    (
        r"draw X cards, where X is the number of cards that were put into target player's graveyard from their library this turn",
        [PLAYER],
        [
            "Draw(who: You, count: HowOften(when: Moves(what: [OwnedBy(Target(0))], from: Library, to: Graveyard)))"
        ],
    ),
    (
        r"draw X cards\. For each card drawn this way, discard a card unless you sacrifice a permanent",
        [],
        [
            'Draw(who: You, count: %X, slot: "drawn")',
            'ForEach(what: Slot("drawn"), slot: "one", do: ['
            "MayPay(cost: [Sacrifice(what: [])], or_else: [Discard(who: You)])])",
        ],
    ),
    (
        r"each player with fewer cards in hand than the player with the most cards in hand draws cards equal to the difference",
        [],
        [
            'Remember(slot: "most", value: Most(of: Players, each: HandSize(Slot("it"))))',
            'ForEach(what: Players, slot: "p", do: ['
            'Draw(who: Slot("p"), count: Sum([Stored("most"), Times(-1, HandSize(Slot("p")))]))])',
        ],
    ),
    (
        r"each player may draw up to two cards\. For each card less than two a player draws this way, that player gains 2 life",
        [],
        [
            'ForEach(what: Players, slot: "p", do: ['
            'ChooseNumber(who: Slot("p"), max: N(2), slot: "many"), '
            'Draw(who: Slot("p"), count: Stored("many"), slot: "drawn"), '
            'GainLife(who: Slot("p"), amount: Sum([N(4), Times(-2, Count(Slot("drawn")))]))])'
        ],
    ),
    (
        r"draw a card for each creature target player controls, then draw a card for each creature another target player controls",
        [PLAYER, "(what: [Player, Not(Among(Target(0)))])"],
        [
            f"Draw(who: You, count: Count(All([Type(Creature), ControlledBy(Target({i}))])))"
            for i in (0, 1)
        ],
    ),
    (
        r"target player discards a card at random\. Then that player discards another card at random unless they pay (\{\d+\})",
        [PLAYER],
        [
            "Discard(who: Target(0), random: true)",
            'MayPay(who: Target(0), cost: [Mana("%0")], or_else: [Discard(who: Target(0), random: true)])',
        ],
    ),
    (
        r"target creature's controller reveals a card at random from their hand\. ~ deals damage to that creature "
        r"and that player equal to the revealed card's mana value",
        [CREATURE],
        [
            'Choose(from: [In(Hand), OwnedBy(Controller(Target(0)))], random: true, slot: "shown")',
            'Reveal(what: Slot("shown"))',
            'Damage(to: Each([Target(0), Controller(Target(0))]), amount: ManaValue(Slot("shown")))',
        ],
    ),
    # ---- Life ----
    (
        r"count the number of cards in your library\. Your life total becomes that number",
        [],
        ["SetLife(who: You, to: CardsIn(Library, You))"],
    ),
    (
        r"destroy all artifacts\. They can't be regenerated\. The controller of each of those artifacts "
        r"gains life equal to its mana value",
        [],
        [
            'Note(what: All([Type(Artifact)]), slot: "gone")',
            'DestroyForGood(Slot("gone"))',
            'ForEach(what: Slot("gone"), slot: "one", do: '
            '[GainLife(who: Controller(Slot("one")), amount: ManaValue(Slot("one")))])',
        ],
    ),
    (
        r"destroy target Wall\. It can't be regenerated\. ~ deals damage equal to that Wall's mana value to the Wall's controller",
        ['(what: [Subtype("Wall")])'],
        [
            "DestroyForGood(Target(0))",
            "Damage(to: Controller(Target(0)), amount: ManaValue(Target(0)))",
        ],
    ),
    (
        r"you gain 1 life for each tapped artifact, creature, and land you control",
        [],
        [
            "GainLife(who: You, amount: Count(All([Tapped, OneOf([Type(Artifact), Type(Creature), "
            f"Type(Land)]), {MINE}])))"
        ],
    ),
    (
        r"if the difference between your life total and target player's life total is 5 or less, "
        r"exchange life totals with that player",
        [PLAYER],
        [
            "If(cond: AllOf([Compare(Life(You), Le, Sum([Life(Target(0)), N(5)])), "
            "Compare(Life(Target(0)), Le, Sum([Life(You), N(5)]))]), "
            "then: [ExchangeLife(Each([You, Target(0)]))])"
        ],
    ),
    # ---- Creatures ----
    (
        r"untap target creature and each other creature that shares a color with it\. Those creatures get \+2/\+0 until end of turn",
        [CREATURE],
        [
            'Note(what: Each([Target(0), All([Type(Creature), SharesColor(Target(0))])]), slot: "those")',
            'Untap(Slot("those"))',
            'Lasting(what: Slot("those"), does: [Boost(power: N(2))])',
        ],
    ),
    (
        r"~ deals X damage to target creature and each other creature that shares a color with it\. "
        r"You gain life equal to the damage dealt this way",
        [CREATURE],
        [
            "Damage(to: Each([Target(0), All([Type(Creature), SharesColor(Target(0))])]), amount: %X, "
            'total: "dealt")',
            'GainLife(who: You, amount: Stored("dealt"))',
        ],
    ),
    (
        r"choose target creature you control and target creature an opponent controls\. "
        r"Each of those creatures deals damage equal to its toughness to the other",
        [f"(what: [Type(Creature), {MINE}])", "(what: [Type(Creature), ControlledBy(Opponents)])"],
        [
            'Remember(slot: "mine", value: Toughness(Target(0)))',
            'Remember(slot: "theirs", value: Toughness(Target(1)))',
            'Damage(source: Target(0), to: Target(1), amount: Stored("mine"))',
            'Damage(source: Target(1), to: Target(0), amount: Stored("theirs"))',
        ],
    ),
    (
        r"target creature you control gets \+2/\+2 until end of turn if its power is 2\. "
        r"Then it fights target creature you don't control",
        [f"(what: [Type(Creature), {MINE}])", f"(what: [Type(Creature), Not({MINE})])"],
        [
            "If(cond: Is(Target(0), [Power(Eq, N(2))]), "
            "then: [Lasting(what: Target(0), does: [Boost(power: N(2), toughness: N(2))])])",
            "Fight(Target(0), Target(1))",
        ],
    ),
    (
        r"~ deals damage to target creature equal to the number of creatures you control in excess of "
        r"the number of creatures target opponent controls",
        [CREATURE, OPPONENT],
        [
            f"Damage(to: Target(0), amount: Max([N(0), Sum([Count(All([Type(Creature), {MINE}])), "
            "Times(-1, Count(All([Type(Creature), ControlledBy(Target(1))])))])]))"
        ],
    ),
    (
        r"zombies you control get \+2/\+1 until end of turn\. Other creatures you control get \+1/\+1 until end of turn",
        [],
        [
            f'Lasting(what: All([Subtype("Zombie"), {MINE}]), does: [Boost(power: N(2), toughness: N(1))])',
            f'Lasting(what: All([Type(Creature), Not(Subtype("Zombie")), {MINE}]), '
            "does: [Boost(power: N(1), toughness: N(1))])",
        ],
    ),
    (
        r"choose a creature on the battlefield\. Any number of target creatures you control each become a copy "
        r"of that creature until end of turn",
        [f"(what: [Type(Creature), {MINE}], min: N(0), max: N(99))"],
        [
            'Choose(from: [Type(Creature)], slot: "model")',
            'BecomeCopy(what: Target(0), of: Slot("model"), until: EndOfTurn)',
        ],
    ),
    (
        r"choose a creature type\. If you control more creatures of that type than each other player, "
        r"you gain control of all creatures of that type",
        [],
        [
            'ChooseWord(from: Any(CreatureType), slot: "kind")',
            'If(cond: Not(Exists([Player, Not(Among(You)), Controls([Type(Creature), Chosen("kind")], Ge, '
            f'Count(All([Type(Creature), Chosen("kind"), {MINE}])))])), '
            'then: [Lasting(what: All([Type(Creature), Chosen("kind")]), does: [Control(You)], until: Forever)])',
        ],
    ),
    (
        r"you and target opponent each gain control of all creatures the other controls until end of turn\. "
        r"Untap those creatures\. Those creatures gain haste until end of turn",
        [OPPONENT],
        [
            f'Note(what: All([Type(Creature), {MINE}]), slot: "mine")',
            'Note(what: All([Type(Creature), ControlledBy(Target(0))]), slot: "theirs")',
            'Lasting(what: Slot("mine"), does: [Control(Target(0))])',
            'Lasting(what: Slot("theirs"), does: [Control(You)])',
            'Untap(Each([Slot("mine"), Slot("theirs")]))',
            'Lasting(what: Each([Slot("mine"), Slot("theirs")]), does: [Gain([Keyword(Haste)])])',
        ],
    ),
    (
        r"simultaneously untap all tapped creatures and tap all untapped creatures",
        [],
        [
            'Note(what: All([Type(Creature), Tapped]), slot: "tapped")',
            'Note(what: All([Type(Creature), Untapped]), slot: "untapped")',
            'Untap(Slot("tapped"))',
            'Tap(Slot("untapped"))',
        ],
    ),
    (
        r"unattach all Equipment from target creature",
        [CREATURE],
        ['Unattach(All([Subtype("Equipment"), AttachedTo([Among(Target(0))])]))'],
    ),
    (
        r"choose two target creatures\. Tap those creatures, then unattach all Equipment from them",
        ["(what: [Type(Creature)], min: N(2), max: N(2))"],
        ["Tap(Target(0))", 'Unattach(All([Subtype("Equipment"), AttachedTo([Among(Target(0))])]))'],
    ),
    (
        r"destroy target nonblack creature\. It can't be regenerated\. You gain control of all Equipment "
        r"that were attached to it",
        ["(what: [Not(Color(Black)), Type(Creature)])"],
        [
            'Note(what: All([Subtype("Equipment"), AttachedTo([Among(Target(0))])]), slot: "gear")',
            "DestroyForGood(Target(0))",
            'Lasting(what: Slot("gear"), does: [Control(You)], until: Forever)',
        ],
    ),
    (
        r"destroy target Equipment\. If that Equipment was attached to a creature, ~ deals 2 damage to that creature",
        ['(what: [Subtype("Equipment")])'],
        [
            'Note(what: Those(Host(Target(0)), [Type(Creature)]), slot: "bearer")',
            "Destroy(Target(0))",
            'Damage(to: Slot("bearer"), amount: N(2))',
        ],
    ),
    (
        r"destroy target black creature or black planeswalker\. If that permanent was a Liliana planeswalker, "
        r"her controller loses 3 life",
        ["(what: [Color(Black), OneOf([Type(Creature), Type(Planeswalker)])])"],
        [
            "Destroy(Target(0))",
            'If(cond: Is(Target(0), [Subtype("Liliana"), Type(Planeswalker)]), '
            "then: [LoseLife(who: Controller(Target(0)), amount: N(3))])",
        ],
    ),
    (
        r"destroy all lands or all creatures\. Creatures destroyed this way can't be regenerated",
        [],
        [
            'ChooseWord(from: Named(["lands", "creatures"]), slot: "which")',
            'If(cond: Chose("which", "lands"), then: [Destroy(All([Type(Land)]))], '
            "or_else: [DestroyForGood(All([Type(Creature)]))])",
        ],
    ),
    (
        r"each player who controls the most creatures investigates",
        [],
        [
            "Act(act: Investigate, who: All([Player, Controls([Type(Creature)], Ge, Most(of: Players, "
            'each: Count(All([Type(Creature), ControlledBy(Slot("it"))]))))]))'
        ],
    ),
    (
        r"exile target attacking creature\. Create a token that's a copy of that creature\. "
        r"Exile it at the beginning of the next end step",
        ["(what: [Type(Creature), Attacking])"],
        [
            "Move(what: Target(0), to: Exile)",
            'Create(token: CopyOf(of: Target(0)), slot: "made")',
            "Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: "
            '[Move(what: Slot("made"), to: Exile)])))',
        ],
    ),
    # ---- What each player keeps or gives up ----
    (
        r"each player chooses three permanents they control, then sacrifices the rest",
        [],
        each_keeps(
            "Players",
            ["from: [{}], min: N(3), max: N(3)"],
            f'Sacrifice(who: Players, what: [Not(Among(Slot("chosen")))], count: {ALL})',
        ),
    ),
    (
        r"each player chooses from the lands they control a land of each basic land type, then sacrifices the rest",
        [],
        each_keeps(
            "Players",
            [
                f'Type(Land), Subtype("{k}"), {{}}'
                for k in ("Plains", "Island", "Swamp", "Mountain", "Forest")
            ],
            f'Sacrifice(who: Players, what: [Type(Land), Not(Among(Slot("chosen")))], count: {ALL})',
        ),
    ),
    (
        r"each player chooses a land they control of each basic land type\. Return those lands to their owners' hands",
        [],
        each_keeps(
            "Players",
            [
                f'Type(Land), Subtype("{k}"), {{}}'
                for k in ("Plains", "Island", "Swamp", "Mountain", "Forest")
            ],
            'Move(what: Slot("chosen"), to: Hand)',
        ),
    ),
    (
        r"each opponent sacrifices an artifact creature and a nonartifact creature of their choice",
        [],
        each_keeps(
            "Opponents",
            [
                "Type(Artifact), Type(Creature), {}",
                "Not(Type(Artifact)), Type(Creature), {}",
            ],
            f'Sacrifice(who: Opponents, what: [Among(Slot("chosen"))], count: {ALL})',
        ),
    ),
    (
        r"target player sacrifices an artifact and a land of their choice",
        [PLAYER],
        each_keeps(
            "Target(0)",
            # An artifact land is one of the two.
            ["Type(Artifact), {}", 'Type(Land), Not(Among(Slot("kept 0"))), {}'],
            f'Sacrifice(who: Target(0), what: [Among(Slot("chosen"))], count: {ALL})',
        ),
    ),
    (
        r"each player sacrifices a creature of their choice\. Create an X/X black Demon creature token with flying, "
        r"where X is the total power of the creatures sacrificed this way",
        [],
        [
            'Sacrifice(who: Players, what: [Type(Creature)], slot: "gone")',
            'Create(token: New(colors: [Black], types: [Creature], subtypes: ["Demon"], power: Power(Slot("gone")), '
            'toughness: Power(Slot("gone")), abilities: [Keyword(Flying)]))',
        ],
    ),
    (
        r"tap all lands target player controls and that player loses all unspent mana",
        [PLAYER],
        ["Tap(All([Type(Land), ControlledBy(Target(0))]))", "TakeMana(from: Target(0))"],
    ),
    (
        r"if it's a combat phase, you may end the combat phase",
        [],
        ["If(cond: Combat(during: true), then: [May(then: [EndCombatPhase])])"],
    ),
]

WORDS = {
    "Mountain and red": 'OneOf([Subtype("Mountain"), Color(Red)])',
    "Forest and green": 'OneOf([Subtype("Forest"), Color(Green)])',
}


def meant(targets: list[str], does: list[str]) -> Callable[[Text, re.Match[str]], list[str]]:
    def f(t: Text, m: re.Match[str]) -> list[str]:
        if targets and t.targets:
            raise Refused(m[0])

        def put(said: str) -> str:
            if "%1" in said:
                said = said.replace("%1", number(m[1]))
            if "%X" in said:
                said = said.replace("%X", t.x())
            if "%K" in said:
                said = said.replace("%K", "Type(Creature), " if m[1] else "")
            if "%W" in said:
                said = said.replace("%W", WORDS[m[1]])
            return said.replace("%0", m[1] or "") if "%0" in said else said

        done = [put(s) for s in does]
        for s in targets:
            t.targets.append(put(s))
            t.players.append(s.startswith("(what: [Player") or s.startswith("(what: [Opponent"))
        return done

    return f


for _pattern, _targets, _does in SAID:
    rule(_pattern)(meant(_targets, _does))
