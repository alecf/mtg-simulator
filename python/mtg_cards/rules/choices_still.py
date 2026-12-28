"""Still more effects that one card has: what depends on how many, on who has the most, or on what
was given up for it."""

from __future__ import annotations

import re

from ..parse import Text, listing, number, rule
from .choices_lone import Table, any_of, as_said, when
from .choices_single import announce, look, pick
from .choices_solo import STILL, token

CREATURE, LAND = "Type(Creature)", "Type(Land)"
BASIC = f"{LAND}, Supertype(Basic)"
HERS, IT, TOP = "TriggeringPlayer", 'Slot("it")', 'Slot("top")'
ALL = 'Slot("all")'
ONE = 'Slot("one")'
ANY = "min: N(0), max: N(1000)"
MY_DEAD = "In(Graveyard), OwnedBy(You)"
CARDS = "OneOf([Type(Instant), Type(Sorcery)])"
OPPONENT = 'Choose(from: [Opponent], slot: "player")'
SEVEN = f"Count(All([{MY_DEAD}]))"
SPAWN = (
    'New(types: [Creature], subtypes: ["Eldrazi", "Spawn"], power: N(0), toughness: N(1), abilities: ['
    "Activated(cost: [Sacrifice(what: [This])], body: (effects: [AddMana([Colorless])]))])"
)


def order(cards: str) -> list[str]:
    """Put these cards of a library back on top in any order."""
    return [
        f'Note(what: {cards}, slot: "rest")',
        'Choose(from: [In(Library), Among(Slot("rest"))], min: Count(Slot("rest")), max: Count(Slot("rest")), ordered: true, '
        'slot: "order")',
        'Arrange(Slot("order"))',
    ]


REST: Table = {
    # ---- Libraries ----
    "you may search your library for a basic land card, reveal it, then shuffle and put that card on top. If you control a Dragon, "
    "put that card onto the battlefield tapped instead": (
        "",
        [],
        [
            f'May(then: [Search(what: [{BASIC}], reveal: true, slot: "one"), '
            + when(
                'Exists([Subtype("Dragon"), ControlledBy(You)])',
                [f"Move(what: {ONE}, to: Battlefield, tapped: true)", "Shuffle()"],
                [f"Shuffle(except: {ONE})"],
            )
            + "])"
        ],
    ),
    "search your library for a basic land card, reveal it, put it into your hand, then shuffle. If this spell was kicked, search "
    "your library for two basic land cards instead of one": (
        "",
        [],
        [
            when(
                "{?this spell was kicked?}",
                [f'Search(what: [{BASIC}], max: N(2), reveal: true, slot: "it")'],
                [f'Search(what: [{BASIC}], reveal: true, slot: "it")'],
            ),
            f"Move(what: {IT}, to: Hand)",
            "Shuffle()",
        ],
    ),
    "search your library for a creature card with deathtouch, hexproof, reach, or trample and reveal it. Shuffle and put that card on "
    "top": (
        "",
        [],
        [
            f"Search(what: [{CREATURE}, OneOf([Has(Deathtouch), Has(Hexproof), Has(Reach), Has(Trample)])], reveal: true, "
            'slot: "it")',
            f"Shuffle(except: {IT})",
        ],
    ),
    "search your library for an Equipment card and reveal it. If you reveal a card named Hammer of ~ this way, put it onto the "
    "battlefield. Otherwise, put that card into your hand. Then shuffle": (
        "",
        [],
        [
            'Search(what: [Subtype("Equipment")], reveal: true, slot: "it")',
            when(
                f'Compare(Count(Those({IT}, [Named("Hammer of Nazahn")])), Ge, N(1))',
                [f"Move(what: {IT}, to: Battlefield)"],
                [f"Move(what: {IT}, to: Hand)"],
            ),
            "Shuffle()",
        ],
    ),
    "you may look at the top two cards of that library. You may exile one of those cards. Then put the rest on top of that library "
    "in any order": (
        "",
        [],
        [
            f"May(then: {listing([look('N(2)', HERS), pick(slot='gone', most='N(1)'), 'Move(what: Slot("gone"), to: Exile)', *order(f'Those({TOP}, [In(Library), Not(Among(Slot("gone")))])')])})"
        ],
    ),
    "exile all cards from your library face down, then shuffle all cards from your graveyard into your library": (
        "",
        [],
        [
            "Move(what: All([In(Library), OwnedBy(You)]), to: Exile, face_down: ())",
            f"Move(what: All([{MY_DEAD}]), to: Library)",
            "Shuffle()",
        ],
    ),
    "each player reveals a number of cards from the top of their library equal to the number of nonland permanents they control, "
    "puts all permanent cards they revealed this way onto the battlefield, and puts the rest into their graveyard": (
        "",
        [],
        [
            'ForEach(what: Players, slot: "p", do: [Note(what: Each([Slot("all"), Top(of: Slot("p"), count: '
            f'Count(All([Not({LAND}), ControlledBy(Slot("p"))])))]), slot: "all")])',
            f"Reveal(what: {ALL})",
            f"Move(what: Those({ALL}, [Not({CARDS})]), to: Battlefield, under: Owner)",
            f"Move(what: Those({ALL}, [{CARDS}]), to: Graveyard)",
        ],
    ),
    "exile it and the top six cards of your library in a face-down pile. If you do, shuffle that pile and put it back on top of your "
    "library": (
        "Moves(",
        [],
        [
            when(
                "Compare(Count(Those(Now(This), [In(Graveyard)])), Ge, N(1))",
                [
                    "Did(act: Pile, who: You)",
                    "Move(what: Each([Those(Now(This), [In(Graveyard)]), Top(count: N(6))]), to: Exile, face_down: (), "
                    'slot: "it")',
                    f"Move(what: {IT}, to: Library, random: true)",
                ],
            )
        ],
    ),
    "reveal the top X cards of your library, where X is the number of basic land types among lands you control. An opponent separates "
    "those cards into two piles. Put one pile into your hand and the other into your graveyard": (
        "",
        [],
        [
            f'Note(what: Top(count: BasicLandTypes(All([{LAND}, ControlledBy(You)]))), slot: "top")',
            f"Reveal(what: {TOP})",
            OPPONENT,
            f'Piles(what: {TOP}, by: Slot("player"), slot: "one", other: "two")',
            'Move(what: Slot("one"), to: Hand)',
            'Move(what: Slot("two"), to: Graveyard)',
        ],
    ),
    "you may exile this spell and four cards named ~ from your graveyard. If you do, search your library for a "
    "Sphinx creature card, put it onto the battlefield, then shuffle": (
        "",
        [],
        [
            f'MayPay(cost: [Exile(what: [{MY_DEAD}, Named("Sphinx\'s Approach")], count: N(4))], then: [Move(what: This, to: Exile), '
            f'Search(what: [Subtype("Sphinx"), {CREATURE}], slot: "it"), Move(what: {IT}, to: Battlefield), Shuffle()])'
        ],
    ),
    # ---- Graveyards ----
    "return target permanent card in an opponent's graveyard to the battlefield under their control. When that permanent enters, "
    "return up to one target permanent card with equal or lesser mana value from your graveyard to the battlefield": (
        "",
        [f"(what: [In(Graveyard), OwnedBy(Opponents), Not({CARDS})])"],
        [
            'Move(what: Target(0), to: Battlefield, under: Owner, slot: "it")',
            when(
                f"Compare(Count({IT}), Ge, N(1))",
                [
                    f"Reflexive(body: (targets: [(what: [{MY_DEAD}, Not({CARDS}), ManaValue(Le, ManaValue({IT}))], min: N(0))], "
                    "effects: [Move(what: Target(0), to: Battlefield)]))"
                ],
            ),
        ],
    ),
    "each player mills three cards. Exile up to two creature cards put into graveyards this way. Create an X/X blue Zombie creature "
    "token, where X is the total power of the cards exiled this way": (
        "",
        [],
        [
            'Mill(who: Players, count: N(3), slot: "gone")',
            f'Choose(from: [In(Graveyard), Among(Slot("gone")), {CREATURE}], min: N(0), max: N(2), slot: "two")',
            'Move(what: Slot("two"), to: Exile, slot: "it")',
            'Create(token: New(colors: [Blue], types: [Creature], subtypes: ["Zombie"], '
            f"power: Power({IT}), toughness: Power({IT})))",
        ],
    ),
    "return any number of other creature cards with total power X or less from your graveyard to the battlefield, where X is ~'s "
    "power. Exile this card": (
        "Moves(",
        [],
        [
            f"Choose(from: [{MY_DEAD}, {CREATURE}, Not(Among(Now(This)))], {ANY}, together: [Total(Power, Le, Power(This))], "
            'slot: "back")',
            'Move(what: Slot("back"), to: Battlefield)',
            "Move(what: Those(Now(This), [In(Graveyard)]), to: Exile)",
        ],
    ),
    "exile two target cards from an opponent's graveyard": (
        "",
        [
            "(what: [In(Graveyard), OwnedBy(Opponents)], min: N(2), max: N(2), together: [SamePlayer])"
        ],
        ["Move(what: Target(0), to: Exile)"],
    ),
    "target instant or sorcery card in your graveyard gains flashback = until end of turn. That "
    "card gains flashback {0} until end of turn instead if ~ is saddled": (
        "",
        [f"(what: [{CARDS}, {MY_DEAD}])"],
        [
            when(
                "Is(This, [Designated(Saddled)])",
                [
                    'Lasting(what: Target(0), does: [Gain([Named(word: Flashback, cost: [Mana("{0}")])])])'
                ],
                [
                    "Lasting(what: Target(0), does: [Gain([Named(word: Flashback, cost: [ManaCostOf(of: This)])])])"
                ],
            )
        ],
    ),
    # ---- What is destroyed, sacrificed, or discarded ----
    "sacrifice it. If you do, it deals 4 damage to each creature blocking it": (
        "BecomesBlocked(",
        [],
        [
            f'Note(what: All([{CREATURE}, BlockingWhat(Triggering)]), slot: "all")',
            "MayPay(must: true, cost: [Sacrifice(what: [Among(Triggering)])], then: ["
            'Damage(source: Triggering, to: Slot("all"), amount: N(4))])',
        ],
    ),
    "destroy all creatures. They can't be regenerated. If there are seven or more cards in your graveyard, instead destroy all "
    "creatures, then create two 1/1 white Spirit creature tokens with flying. Creatures destroyed this way can't be regenerated": (
        "",
        [],
        [
            f'Remember(slot: "many", value: {SEVEN})',
            f"DestroyForGood(All([{CREATURE}]))",
            when(
                'Compare(Stored("many"), Ge, N(7))',
                [
                    f"Create(count: N(2), token: {token(1, 1, 'White', 'Spirit', 'Keyword(Flying)')})"
                ],
            ),
        ],
    ),
    "destroy all enchantments. If there are seven or more cards in your graveyard, instead destroy all enchantments, then return all "
    "cards in your graveyard destroyed this way to the battlefield": (
        "",
        [],
        [
            f'Remember(slot: "many", value: {SEVEN})',
            'Note(what: All([Type(Enchantment)]), slot: "all")',
            'Destroy(Slot("all"))',
            when(
                'Compare(Stored("many"), Ge, N(7))',
                [f'Move(what: Those(Now(Slot("all")), [{MY_DEAD}]), to: Battlefield)'],
            ),
        ],
    ),
    "each opponent discards a card. Each player who discarded a card with the greatest mana value among cards discarded this way "
    "loses life equal to that mana value": (
        "",
        [],
        [
            'Discard(who: Opponents, count: N(1), slot: "gone")',
            'LoseLife(who: Owner(Those(Slot("gone"), [ManaValue(Ge, Highest(ManaValue, Slot("gone")))])), '
            'amount: Highest(ManaValue, Slot("gone")))',
        ],
    ),
    "each player discards a card. Each opponent who discarded a card that shares a card type with the card you discarded loses 3 "
    "life": (
        "",
        [],
        [
            'Discard(who: Players, count: N(1), slot: "gone")',
            'Note(what: Those(Slot("gone"), [OwnedBy(You)]), slot: "mine")',
            'LoseLife(who: Owner(Those(Slot("gone"), [OwnedBy(Opponents), SharesCardType(Slot("mine"))])), amount: N(3))',
        ],
    ),
    "target player sacrifices a creature of their choice other than enchanted creature": (
        "",
        ["(what: [Player])"],
        [f"Sacrifice(who: Target(0), what: [{CREATURE}, Not(Among(Host(This)))])"],
    ),
    "you may sacrifice a creature. If you do, return that card to the battlefield under its owner's control with three +1/+1 "
    "counters on it and you become the monarch": (
        "",
        [],
        [
            f'MayPay(cost: [Sacrifice(what: [{CREATURE}], slot: "gone")], then: ['
            'Move(what: Those(Now(Slot("gone")), [In(Graveyard)]), to: Battlefield, under: Owner, counters: [("+1/+1", N(3))]), '
            "Take(title: Monarch)])"
        ],
    ),
    "you may pay {2}{B}. If you do, choose a color, then that player reveals their hand and discards all cards of that color": (
        "Damage(",
        [],
        [
            'MayPay(cost: [Mana("{2}{B}")], then: [ChooseWord(from: Any(Color), slot: "color"), '
            f"Reveal(what: All([In(Hand), OwnedBy({HERS})])), "
            f'Discard(who: {HERS}, these: All([In(Hand), OwnedBy({HERS}), Chosen("color")]))])'
        ],
    ),
    # ---- Counters ----
    "put an egg counter on another target creature without an egg counter on it. When that creature dies, if it has an egg counter on "
    "it, draw a card and create a 1/1 black Insect creature token with flying": (
        "",
        [f'(what: [{CREATURE}, Other, CounterCount("egg", Eq, N(0))])'],
        [
            'PutCounters(kind: "egg", on: Target(0))',
            'Note(what: Target(0), slot: "it")',
            f"Delayed(next: true, ability: (when: Moves(what: [Among({IT})], from: Battlefield, to: Graveyard), "
            'only_if: Compare(Counters("egg", Triggering), Ge, N(1)), body: (effects: [Draw(who: You), '
            f"Create(token: {token(1, 1, 'Black', 'Insect', 'Keyword(Flying)')})])))",
        ],
    ),
    "that player may put a doom counter on ~ or remove a doom counter from it. Then if it has three or more doom counters on it, "
    "sacrifice ~. When you do, it deals 6 damage to each creature": (
        "Step(",
        [],
        [
            f'May(who: {HERS}, then: [ChooseWord(who: {HERS}, from: Named(["put", "remove"]), slot: "way"), '
            + when(
                'Chose("way", "put")',
                ['PutCounters(kind: "doom", on: This)'],
                ['RemoveCounters(kind: "doom", count: N(1), from: This)'],
            )
            + "])",
            when(
                'Compare(Counters("doom", This), Ge, N(3))',
                [
                    "MayPay(must: true, cost: [Sacrifice(what: [This])], then: ["
                    f"Reflexive(body: (effects: [Damage(to: All([{CREATURE}]), amount: N(6))]))])"
                ],
            ),
        ],
    ),
    "put a +1/+1 counter on target creature that crewed it this turn. Then if that creature is a Mutant, Ninja, or Turtle, double the "
    "number of +1/+1 counters on it": (
        "",
        [f"(what: [{CREATURE}, TappedFor(Crew, This)])"],
        [
            'PutCounters(kind: "+1/+1", on: Target(0))',
            when(
                'Is(Target(0), [OneOf([Subtype("Mutant"), Subtype("Ninja"), Subtype("Turtle")])])',
                ['DoubleCounters(on: Target(0), kind: "+1/+1")'],
            ),
        ],
    ),
    # ---- Others ----
    'if you control an Eldrazi Spawn, create three 0/1 colorless Eldrazi Spawn creature tokens. They have "Sacrifice this token: Add '
    '{C}." Otherwise, create one of those tokens': (
        "",
        [],
        [
            when(
                'Exists([Subtype("Eldrazi"), Subtype("Spawn"), ControlledBy(You)])',
                [f"Create(count: N(3), token: {SPAWN})"],
                [f"Create(token: {SPAWN})"],
            )
        ],
    ),
    "~ deals X damage to target creature, where X is 2 plus the number of cards in your graveyard that are instant cards, sorcery "
    "cards, and/or have an Adventure": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            "Damage(to: Target(0), amount: Sum([N(2), "
            f"Count(All([{MY_DEAD}, OneOf([Type(Instant), Type(Sorcery), HasAdventure])]))]))"
        ],
    ),
    "~ deals 1 damage to any target. That permanent's controller or that player creates a 1/1 green Squirrel creature token": (
        "",
        ["(what: [AnyTarget])"],
        [
            "Damage(to: Target(0), amount: N(1))",
            f"Create(who: Controller(Target(0)), token: {token(1, 1, 'Green', 'Squirrel')})",
        ],
    ),
    "you may attach it to target creature you control. If you do, that creature gains first strike until end of turn and must be "
    "blocked this turn if able": (
        "",
        [f"(what: [{CREATURE}, ControlledBy(You)])"],
        [
            when(
                f"AllOf([{STILL.format(0)}, Is(This, [])])",
                [
                    "May(then: [Attach(what: This, to: Target(0)), Lasting(what: Target(0), does: [Gain([Keyword(FirstStrike)])]), "
                    "Rules(rules: [Must(what: BeBlocked(what: [Among(Target(0))]))])])"
                ],
            )
        ],
    ),
    "you may attach target Equipment you control with mana value 2 or 3 to ~": (
        "",
        [
            '(what: [Subtype("Equipment"), ControlledBy(You), OneOf([ManaValue(Eq, N(2)), ManaValue(Eq, N(3))])])'
        ],
        ["May(then: [Attach(what: Target(0), to: This)])"],
    ),
    "you may attach that Equipment to target creature you control": (
        'Moves(what: [OneOf([This, AllOf([Subtype("Equipment")',
        [f"(what: [{CREATURE}, ControlledBy(You)])"],
        ["May(then: [Attach(what: Triggering, to: Target(0))])"],
    ),
    "you may untap all lands you control. If you do, you can't cast spells until your next turn": (
        "",
        [],
        [
            f"May(then: [Untap(All([{LAND}, ControlledBy(You)])), "
            "Rules(rules: [Cant(what: Use(Spells(cast_by: You)))], until: NextTurn(You))])"
        ],
    ),
    "target opponent may have you draw a card. If they don't, you may put a creature card with equal or lesser toughness from your "
    "hand onto the battlefield": (
        "Moves(",
        ["(what: [Opponent])"],
        [
            "May(who: Target(0), then: [Draw(who: You)], or_else: ["
            f'Choose(from: [In(Hand), OwnedBy(You), {CREATURE}, Toughness(Le, Toughness(Triggering))], min: N(0), slot: "it"), '
            f"Move(what: {IT}, to: Battlefield)])"
        ],
    ),
    "target creature you control fights target creature the opponent to your left controls. Then that player may copy this spell and "
    "may choose new targets for the copy": (
        "",
        [
            f"(what: [{CREATURE}, ControlledBy(You)])",
            f"(what: [{CREATURE}, ControlledBy(LeftOf(You))])",
        ],
        [
            "Fight(Target(0), Target(1))",
            "May(who: LeftOf(You), then: [Copy(who: LeftOf(You), what: This, new_targets: true)])",
        ],
    ),
}
REST[
    "~'s owner shuffles it into their library. If that player does, they reveal cards from the top of that library until a card "
    "named ~ is revealed. The player puts that card onto the battlefield and all other cards revealed this way "
    "into their graveyard"
] = (
    "",
    [],
    [
        when(
            "Is(This, [])",
            [
                'Note(what: Owner(This), slot: "player")',
                "Move(what: This, to: Library)",
                'Shuffle(who: Slot("player"))',
                'Note(what: TopUntil(of: Slot("player"), what: [Named("Mirror-Mad Phantasm")]), slot: "top")',
                f"Reveal(what: {TOP})",
                f'Move(what: Those({TOP}, [Named("Mirror-Mad Phantasm")]), to: Battlefield, under: Owner)',
                f'Move(what: Those({TOP}, [Not(Named("Mirror-Mad Phantasm"))]), to: Graveyard)',
            ],
        )
    ],
)
WURM = (
    'New(colors: [Green], types: [Creature], subtypes: ["Phyrexian", "Wurm"], power: Stored("many"), toughness: Stored("many"), '
    "abilities: [Keyword(Trample), Named(word: Toxic, n: N(1))])"
)
REST[
    "create an X/X green Phyrexian Wurm creature token with trample and toxic 1, where X is the amount of mana spent to cast this "
    "spell. Then for each opponent with three or more poison counters, you create another one of those tokens"
] = (
    "",
    [],
    [
        'Remember(slot: "many", value: SpentOn(This))',
        f"Create(token: {WURM})",
        f'Create(count: Count(Those(Opponents, [CounterCount("poison", Ge, N(3))])), token: {WURM})',
    ],
)


@rule(any_of(REST))
def rest(t: Text, m: re.Match[str]) -> list[str]:
    return as_said(REST, t, m)


@rule(
    r"(?:it|~) deals (\w+) damage to each of up to one target creature, up to one target player, and/or up to one target "
    r"planeswalker"
)
def one_of_each(t: Text, m: re.Match[str]) -> list[str]:
    first = len(t.targets)
    announce(t, [f"(what: [{x}], min: N(0))" for x in (CREATURE, "Player", "Type(Planeswalker)")])
    those = ", ".join(f"Target({first + i})" for i in range(3))
    return [f"Damage(to: Each([{those}]), amount: {number(m[1])})"]
