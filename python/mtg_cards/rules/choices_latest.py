"""Single cards in the engine's newer words: secret numbers, what a die decided, and what enters with something."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, rule
from .choices_lines import (
    CARDS,
    CREATURE,
    ENTERS,
    HAND,
    IT,
    MINE,
    YARD,
    activated,
    rules,
    some,
    triggered,
)  # fmt: skip
from .choices_lone import Table, any_of, as_said, when

FOREVER = ", until: Forever"
SPELLBOUND = "to: Graveyard), {0}does: [To(zone: Exile)])"
# "If it would be put into your graveyard, exile it instead", of a spell that is cast from elsewhere.
KEEPS_AWAY = "Replace(would: Move(what: [This], from: Stack, " + SPELLBOUND.format("zone: Stack, ")
EXILES = f"gains: [Gain([{KEEPS_AWAY}])]"
OPENING = "Step(step: Upkeep, whose: {0})"
HIGH = 'Most(of: Players, each: NumberOf("n", Slot("it")))'
# The least of some numbers is the greatest with the signs turned round.
LOW = 'Times(-1, Most(of: Players, each: Times(-1, NumberOf("n", Slot("it")))))'
SILENT, SNITCH = (f'All([Player, ChoseWord("w", "{w}")])' for w in ("silence", "snitch"))
NAMED_IN_HAND = f'[{HAND}, Chosen("name")]'
ALL_OF_THEM = "min: N(0), max: N(1000)"


def enters_with(what: str, slot: str, kind: str) -> str:
    """One more counter on those of these cards that enter like this."""
    return f'Replace(would: Enter(what: [Among(Slot("{slot}")), {what}]), does: [Counters(kind: "{kind}")])'


def everyone(who: str, chose: str) -> str:
    return f"Compare(Count({chose}), Eq, Count({who}))"


def of_the_chosen(word: str, ability: str) -> str:
    chose = ", ".join(f'Chose("{slot}", "{word}")' for slot in ("a", "b"))
    return (
        f'Static(what: [Subtype("Human"), {MINE}], only_if: AnyOf([{chose}]), '
        f"does: [Gain([Keyword({ability})])])"
    )


def of_the_other_type(cast: str, other: str) -> str:
    """Gale: nothing is an instant and a sorcery, so each spell triggers one of two abilities."""
    return triggered(
        f"Casts(who: You, what: [Type({cast}), CastFrom(Hand)])",
        'CastPaying(what: Target(0), slot: "cast")',
        rules(
            'Replace(would: Move(what: [Among(Slot("cast"))], from: Stack, '
            + SPELLBOUND.format(""),
            more=FOREVER,
        ),
        targets=f"(what: [{YARD}, Type({other})], min: N(0))",
    )


LINES: dict[str, list[str]] = {
    # Rings of Brighthearth
    "Whenever you activate an ability, if it isn't a mana ability, you may pay {2}. If you do, copy that ability. You may choose new "
    "targets for the copy.": [
        triggered(
            "Activates(who: You)",
            'MayPay(cost: [Mana("{2}")], then: [Copy(what: TriggeringOther, new_targets: true)])',
        )
    ],
    # Caged Sun
    "Whenever a land's ability causes you to add one or more mana of the chosen color, add an additional one mana of that color.": [
        triggered(
            'AddsMana(who: You, what: [Type(Land)], chosen: "color")',
            'AddManaOf(choices: Chosen("color"))',
        )
    ],
    # Gauntlet of Power
    "Whenever a basic land is tapped for mana of the chosen color, its controller adds an additional one mana of that color.": [
        triggered(
            'TappedForMana(what: [Type(Land), Supertype(Basic)], chosen: "color")',
            'AddManaOf(who: Controller(Triggering), choices: Chosen("color"))',
        )
    ],
    # Clown Car
    "When ~ enters, roll X six-sided dice. For each odd result, create a 1/1 white Clown Robot artifact creature token. For each even "
    "result, put a +1/+1 counter on ~.": [
        triggered(
            ENTERS,
            'RollDice(sides: 6, count: X, slot: "roll")',
            'Create(count: Rolled("roll", Odd), token: New(colors: [White], types: [Artifact, Creature], subtypes: ["Clown", "Robot"], '
            "power: N(1), toughness: N(1)))",
            'PutCounters(kind: "+1/+1", count: Rolled("roll", Even), on: This)',
        )
    ],
    # Karai, Future of the Foot
    "Whenever ~ deals combat damage to a player, return target creature card from your graveyard to your hand. If ~ sneak cost was "
    "paid this turn, instead return that card to the battlefield.": [
        triggered(
            "Damage(source: [This], to: [Player], combat: true)",
            when(
                'AllOf([Paid("Sneak"), Is(This, [EnteredNow])])',
                ["Move(what: Target(0), to: Battlefield)"],
                ["Move(what: Target(0), to: Hand)"],
            ),
            targets=f"(what: [{YARD}, {CREATURE}])",
        )
    ],
    # Liar's Pendulum
    "{2}, {T}: Choose a card name. Target opponent guesses whether a card with that name is in your hand. You may reveal your hand. If "
    "you do and your opponent guessed wrong, draw a card.": [
        activated(
            'Mana("{2}"), Tap',
            'ChooseWord(from: CardNames([]), slot: "name")',
            'ChooseWord(who: Target(0), from: Named(["in their hand", "not in their hand"]), slot: "guess")',
            f"May(then: [Reveal(what: All([{HAND}])), "
            + when(
                f'AnyOf([AllOf([Chose("guess", "in their hand"), Not(Exists({NAMED_IN_HAND}))]), '
                f'AllOf([Chose("guess", "not in their hand"), Exists({NAMED_IN_HAND})])])',
                ["Draw(who: You)"],
            )
            + "])",
            targets="(what: [Opponent])",
        )
    ],
    # Island Sanctuary
    "If you would draw a card during your draw step, instead you may skip that draw. If you do, until your next turn, you can't be "
    "attacked except by creatures with flying and/or islandwalk.": [
        "Replace(would: Draw(who: You), only_if: AllOf([TurnOf(You), During(Draw)]), may: true, does: [Do(["
        + rules(
            'Cant(what: Attack(what: [Not(Has(Flying)), Not(HasExactly(Landwalk([Subtype("Island")])))], whom: You))',
            more=", until: NextTurn(You)",
        )
        + "])])"
    ],
    # Overclocked Electromancer
    "Whenever ~ deals combat damage to a creature, if that creature was dealt excess damage this turn, you get X {E}, where X is that "
    "excess damage.": [
        triggered(
            f"Damage(source: [This], to: [{CREATURE}], combat: true)",
            'PutCounters(kind: "energy", count: HowMuch(when: Excess(what: [Among(TriggeringOther)])), on: You)',
            more="only_if: Compare(HowMuch(when: Excess(what: [Among(TriggeringOther)])), Ge, N(1)), ",
        )
    ],
    # Radiant Scrollwielder
    "At the beginning of your upkeep, exile an instant or sorcery card at random from your graveyard. You may cast it this turn. If a "
    "spell cast this way would be put into your graveyard, exile it instead.": [
        triggered(
            OPENING.format("You"),
            f'Choose(from: [{YARD}, {CARDS}], random: true, slot: "one")',
            'Move(what: Slot("one"), to: Exile, slot: "it")',
            rules(
                f"MayPlay(what: {IT})",
                f"Replace(would: Move(what: [Among(Now({IT}))], from: Stack, " + SPELLBOUND.format(""),
            ),
        )
    ],
    # Gale, Waterdeep Prodigy
    "Whenever you cast an instant or sorcery spell from your hand, you may cast up to one target card of the other type from your "
    "graveyard. If a spell cast from your graveyard this way would be put into your graveyard, exile it instead.": [
        of_the_other_type("Instant", "Sorcery"),
        of_the_other_type("Sorcery", "Instant"),
    ],
    # Invasion of Alara
    "When ~ enters, exile cards from the top of your library until you exile two nonland cards with mana value 4 or less. You may cast "
    "one of those two cards without paying its mana cost. Put one of them into your hand. Then put the other cards exiled this way on "
    "the bottom of your library in a random order.": [
        triggered(
            ENTERS,
            'ExileUntil(until: [Not(Type(Land)), ManaValue(Le, N(4))], count: N(2), slot: "two", all: "all")',
            'CastFree(what: Slot("two"))',
            'Choose(from: [In(Exile), Among(Slot("two"))], slot: "one")',
            'Move(what: Slot("one"), to: Hand)',
            'Move(what: Those(Slot("all"), [In(Exile), Not(Among(Slot("one")))]), to: Library, bottom: true, random: true)',
        )
    ],
    "~ is all colors.": ["Defines([Colors(colors: [White, Blue, Black, Red, Green])])"],
    # Transmutation Font
    "{T}: Create your choice of a Blood token, a Clue token, or a Food token.": [
        activated(
            "Tap",
            'ChooseWord(from: Named(["Blood", "Clue", "Food"]), slot: "token")',
            *(
                when(f'Chose("token", "{kind}")', [f"Create(token: Named({kind}))"])
                for kind in ("Blood", "Clue", "Food")
            ),
        )
    ],
    "{3}, {T}, Sacrifice three artifact tokens with different names: Search your library for an artifact card, put it onto the "
    "battlefield, then shuffle. Activate only as a sorcery.": [
        activated(
            'Mana("{3}"), Tap, Sacrifice(what: [Type(Artifact), Token], count: N(3), together: [DifferentNames])',
            'Search(what: [Type(Artifact)], slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
            "Shuffle()",
            more="sorcery_speed: true, ",
        )
    ],
    # Nils, Discipline Enforcer
    "Each creature with one or more counters on it can't attack you or planeswalkers you control unless its controller pays {X}, where "
    "X is the number of counters on that creature.": [
        f"AttackCost(what: [{CREATURE}, HasCounter(None)], whom: Each([You, All([Type(Planeswalker), {MINE}])]), "
        'cost: [Generic(AllCounters(Slot("it")))])'
    ],
    "At the beginning of your end step, for each player, put a +1/+1 counter on up to one target creature that player controls.": [
        triggered(
            "Step(step: End, whose: You)",
            'PutCounters(kind: "+1/+1", on: Target(0))',
            targets=f"(what: [{CREATURE}], min: N(0), max: N(1), each: Players)",
        )
    ],
    # Moxite Refinery
    "{2}, {T}, Remove X counters from an artifact or creature you control: Choose one. Activate only as a sorcery.\n"
    "• Put X charge counters on target artifact.\n"
    "• Put X +1/+1 counters on target creature.": [
        'Activated(cost: [Mana("{2}"), Tap, RemoveCounters(count: X, from: [OneOf([Type(Artifact), Type(Creature)]), '
        f"{MINE}])], sorcery_speed: true, body: (modes: (options: ["
        '(targets: [(what: [Type(Artifact)])], effects: [PutCounters(kind: "charge", count: X, on: Target(0))]), '
        f'(targets: [(what: [{CREATURE}])], effects: [PutCounters(kind: "+1/+1", count: X, on: Target(0))])])))'
    ],
    # Greymond, Avacyn's Stalwart
    "As ~ enters, choose two abilities from among first strike, vigilance, and lifelink.": [
        "Replace(would: Enter(), does: [First(["
        'ChooseWord(from: Named(["first strike", "vigilance", "lifelink"]), slot: "a"), '
        'ChooseWord(from: Named(["first strike", "vigilance", "lifelink"]), other_than: ["a"], slot: "b"), '
        'Link("a"), Link("b")])])'
    ],
    "Humans you control have each of the chosen abilities.": [
        of_the_chosen("first strike", "FirstStrike"),
        of_the_chosen("vigilance", "Vigilance"),
        of_the_chosen("lifelink", "Lifelink"),
    ],
    # Volatile Stormdrake
    "Flying, hexproof from activated and triggered abilities": [
        "Keyword(Flying)",
        "Named(word: HexproofFrom, what: [OneOf([ActivatedAbility, TriggeredAbility])])",
    ],
    "When ~ enters, exchange control of ~ and target creature an opponent controls. If you do, you get {E}{E}{E}{E}, then sacrifice "
    "that creature unless you pay an amount of {E} equal to its mana value.": [
        triggered(
            ENTERS,
            'ExchangeControl(what: Each([This, Target(0)]), slot: "done")',
            when(
                some('Slot("done")'),
                [
                    'PutCounters(kind: "energy", count: N(4), on: You)',
                    "MayPay(cost: [Energy(ManaValue(Target(0)))], or_else: [Sacrifice(who: You, what: [Among(Target(0))])])",
                ],
            ),
            targets=f"(what: [{CREATURE}, ControlledBy(Opponents)])",
        )
    ],
    # Kozilek, the Great Distortion
    "Discard a card with mana value X: Counter target spell with mana value X.": [
        activated(
            "Discard(what: [ManaValue(Eq, X)])",
            "Counter(Target(0))",
            targets="(what: [In(Stack), Spell, ManaValue(Eq, X)])",
        )
    ],
    # Garnet, Princess of Alexandria
    "Whenever ~ attacks, you may remove a lore counter from each of any number of Sagas you control. Put a +1/+1 counter on ~ for each "
    "lore counter removed this way.": [
        triggered(
            "Attacks(what: [This])",
            f'Choose(from: [Subtype("Saga"), {MINE}, HasCounter("lore")], {ALL_OF_THEM}, slot: "sagas")',
            'RemoveCounters(kind: "lore", count: N(1), from: Slot("sagas"))',
            'PutCounters(kind: "+1/+1", count: Count(Slot("sagas")), on: This)',
        )
    ],
    # Vesuvan Duplimancy
    "Whenever you cast a spell that targets only a single artifact or creature you control, create a token that's a copy of that "
    "artifact or creature, except it's not legendary.": [
        triggered(
            f"Casts(who: You, what: [TargetsOnly([OneOf([Type(Artifact), Type(Creature)]), {MINE}])])",
            "Create(token: CopyOf(of: TargetsOf(Triggering), except: [Is([Supertypes(lose: [Legendary])])]))",
        )
    ],
    # Slippery Bogbonder
    "When ~ enters, put a hexproof counter on target creature. Then move any number of counters from among creatures you control onto "
    "that creature.": [
        triggered(
            ENTERS,
            'PutCounters(kind: "hexproof", on: Target(0))',
            f"MoveCounters(count: N(1000), from: All([{CREATURE}, {MINE}, Not(Among(Target(0)))]), onto: Target(0), up_to: true)",
            targets=f"(what: [{CREATURE}])",
        )
    ],
    # Kinetic Ooze
    "When ~ enters, destroy up to one target artifact or enchantment with mana value X or less. If X is 5 or more, you draw a card. If "
    "X is 10 or more, double the number of +1/+1 counters on any number of other target creatures.": [
        triggered(
            ENTERS,
            "Destroy(Target(0))",
            when("Compare(X, Ge, N(5))", ["Draw(who: You)"]),
            when("Compare(X, Ge, N(10))", ['DoubleCounters(on: Target(1), kind: "+1/+1")']),
            targets="(what: [OneOf([Type(Artifact), Type(Enchantment)]), ManaValue(Le, X)], min: N(0)), "
            f"(what: [{CREATURE}, Other], {ALL_OF_THEM})",
        )
    ],
    # Sin, Unending Cataclysm
    "As ~ enters, remove all counters from any number of artifacts, creatures, and enchantments. ~ enters with X +1/+1 counters on it, "
    "where X is twice the number of counters removed this way.": [
        "Replace(would: Enter(), does: [First(["
        "Choose(from: [OneOf([Type(Artifact), Type(Creature), Type(Enchantment)]), HasCounter(None)], "
        f'{ALL_OF_THEM}, slot: "those"), '
        'Remember(slot: "n", value: Times(2, AllCounters(Slot("those")))), '
        'RemoveCounters(from: Slot("those")), '
        'Change([Counters(kind: "+1/+1", count: Stored("n"))])])])'
    ],
    # Neverwinter Hydra
    "As ~ enters, roll X d6. It enters with a number of +1/+1 counters on it equal to the total of those results.": [
        'Replace(would: Enter(), does: [First([RollDice(sides: 6, count: X, slot: "roll"), '
        'Change([Counters(kind: "+1/+1", count: Stored("roll"))])])])'
    ],
    # Triple Triad
    "At the beginning of your upkeep, each player exiles the top card of their library. Until end of turn, you may play the card you "
    "own exiled this way and each other card exiled this way with lesser mana value than it without paying their mana costs.": [
        triggered(
            OPENING.format("You"),
            'Move(what: Top(of: Players), to: Exile, slot: "all")',
            'Note(what: Those(Slot("all"), [In(Exile), OwnedBy(You)]), slot: "mine")',
            'Note(what: Those(Slot("all"), [In(Exile), Not(OwnedBy(You)), ManaValue(Lt, ManaValue(Slot("mine")))]), slot: "less")',
            rules('MayPlay(what: Each([Slot("mine"), Slot("less")]), paying: Some([]))'),
        )
    ],
    # Garland, Royal Kidnapper
    "Whenever an opponent becomes the monarch, gain control of target creature that player controls for as long as they're the "
    "monarch.": [
        triggered(
            "Takes(who: Opponents, title: Monarch)",
            'Note(what: TriggeringPlayer, slot: "player")',
            'Lasting(what: Target(0), does: [Control(You)], until: While(Is(Slot("player"), [Player, Holds(Monarch)])))',
            targets=f"(what: [{CREATURE}, ControlledBy(TriggeringPlayer)])",
        )
    ],
    "Creatures you control but don't own get +2/+2 and can't be sacrificed.": [
        f"Static(what: [{CREATURE}, {MINE}, Not(OwnedBy(You))], does: [Boost(power: N(2), toughness: N(2))])",
        f"Cant(what: BeSacrificed([{CREATURE}, {MINE}, Not(OwnedBy(You))]))",
    ],
    # Case of the Uneaten Feast
    "To solve — You've gained 5 or more life this turn.": [
        "Triggered(when: Step(step: End, whose: You), only_if: AllOf([Compare(HowMuch(when: GainsLife(who: You)), Ge, N(5)), "
        "Not(Is(This, [Designated(Solved)]))]), body: (effects: [Lasting(what: This, does: [Become(Solved)], until: Forever)]))"
    ],
    'Sacrifice ~: Creature cards in your graveyard gain "You may cast this card from your graveyard" until end of turn.': [
        activated(
            "Sacrifice(what: [This])",
            f"Lasting(what: All([{YARD}, {CREATURE}]), does: [Gain([MayCastFrom(zones: [Graveyard])])])",
        )
    ],
    # Zul Ashur, Lich Lord
    "{T}: You may cast target Zombie creature card from your graveyard this turn.": [
        activated(
            "Tap",
            rules("MayPlayFrom(from: Graveyard, what: [Among(Target(0))])"),
            targets=f'(what: [{YARD}, {CREATURE}, Subtype("Zombie")])',
        )
    ],
    # Vohar, Vodalian Desecrator
    "{2}, Sacrifice ~: You may cast target instant or sorcery card from your graveyard this turn. If that spell would be put into your "
    "graveyard, exile it instead. Activate only as a sorcery.": [
        activated(
            'Mana("{2}"), Sacrifice(what: [This])',
            rules(f"MayPlayFrom(from: Graveyard, what: [Among(Target(0))], {EXILES})"),
            targets=f"(what: [{YARD}, {CARDS}])",
            more="sorcery_speed: true, ",
        )
    ],
    # "Lifetime" Pass Holder
    "Whenever you roll to visit your Attractions, if you roll a 6, you may return this card from your graveyard to the battlefield.": [
        triggered(
            "Does(act: RollToVisit, who: You)",
            "May(then: [Move(what: This, to: Battlefield)])",
            more="zone: Graveyard, only_if: Compare(TriggeringAmount, Eq, N(6)), ",
        )
    ],
}  # fmt: skip


@line_rule(r"((?:.|\n)+)")
def whole_line(p: Parser, m: re.Match[str]) -> list[str]:
    if not (does := LINES.get(m[1])):
        raise Refused(m[1])
    if re.search(r"\bX\b", m[1]):
        p.x_said = True
    return does


PARTS: Table = {
    # Wheel of Misfortune
    "each player secretly chooses a number 0 or greater, then all players reveal those numbers simultaneously and determine the highest "
    "and lowest numbers revealed this way. ~ deals damage equal to the highest number to each player who chose that number. Each player "
    "who didn't choose the lowest number discards their hand, then draws seven cards": (
        "",
        [],
        [
            'ChooseNumber(secret: true, who: Players, max: N(1000000), slot: "n")',
            f'Note(what: All([Player, ChoseNumber("n", Eq, {HIGH})]), slot: "high")',
            f'Note(what: All([Player, Not(ChoseNumber("n", Eq, {LOW}))]), slot: "rest")',
            f'Damage(to: Slot("high"), amount: {HIGH})',
            'Discard(who: Slot("rest"), these: All([In(Hand)]))',
            'Draw(who: Slot("rest"), count: N(7))',
        ],
    ),
    # Prisoner's Dilemma
    "each opponent secretly chooses silence or snitch, then the choices are revealed. If each opponent chose silence, ~ deals 4 damage "
    "to each of them. If each opponent chose snitch, ~ deals 8 damage to each of them. Otherwise, ~ deals 12 damage to each opponent "
    "who chose silence": (
        "",
        [],
        [
            'ChooseWord(secret: true, who: Opponents, from: Named(["silence", "snitch"]), slot: "w")',
            when(
                everyone("Opponents", SILENT),
                ["Damage(to: Opponents, amount: N(4))"],
                [
                    when(
                        everyone("Opponents", SNITCH),
                        ["Damage(to: Opponents, amount: N(8))"],
                        [f"Damage(to: {SILENT}, amount: N(12))"],
                    )
                ],
            ),
        ],
    ),
    # The Last Ronin's Technique
    "create three 1/1 white Ninja Turtle Spirit creature tokens. If this spell's sneak cost was paid, they enter tapped and "
    "attacking": (
        "",
        [],
        [
            when(
                'Paid("Sneak")',
                *(
                    [
                        'Create(count: N(3), token: New(colors: [White], types: [Creature], subtypes: ["Ninja", "Turtle", "Spirit"], '
                        f"power: N(1), toughness: N(1)){how})"
                    ]
                    for how in (", tapped: true, combat: Attacking()", "")
                ),
            )
        ],
    ),
    # Delirium
    "tap target creature that player controls. That creature deals damage equal to its power to the player. Prevent all combat damage "
    "that would be dealt to and dealt by the creature this turn": (
        "",
        [f"(what: [{CREATURE}, ControlledBy(All([Player, ActivePlayer]))])"],
        [
            "Tap(Target(0))",
            "Damage(source: Target(0), to: Controller(Target(0)), amount: Power(Target(0)))",
            rules(
                "Replace(would: Damage(to: [Among(Target(0))], combat: true), does: [Prevent(None)])",
                "Replace(would: Damage(by: [Among(Target(0))], combat: true), does: [Prevent(None)])",
            ),
        ],
    ),
    # Teferi's Reproach
    "choose target opponent. Until that player's next turn, they gain protection from everything and their life total can't change. "
    "All nonland permanents they control phase out": (
        "",
        ["(what: [Opponent])"],
        [
            rules(
                "PlayersHave(who: Target(0), have: [Named(word: Protection)])",
                "Cant(what: GainLife(Target(0)))",
                "Cant(what: LoseLife(Target(0)))",
                more=", until: NextTurn(Target(0))",
            ),
            "Phase(out: All([Not(Type(Land)), ControlledBy(Target(0))]))",
        ],
    ),
    # Avacyn's Judgment
    "~ deals 2 damage divided as you choose among any number of targets. If this spell's madness cost was paid, it deals X damage "
    "divided as you choose among those permanents and/or players instead": (
        "",
        [
            '(what: [AnyTarget], min: N(0), max: If(Paid("Madness"), X, N(2)), divide: If(Paid("Madness"), X, N(2)))'
        ],
        ["Damage(to: Target(0), amount: Divided)"],
    ),
    # Druid of the Emerald Grove, in four parts
    "search your library for up to two basic land cards and reveal them, then roll a d20": (
        "",
        [],
        [
            'Search(what: [Type(Land), Supertype(Basic)], max: N(2), reveal: true, slot: "it")',
            'RollDice(sides: 20, slot: "roll")',
        ],
    ),
    "put those cards into your hand, then shuffle": ("", [], [f"Move(what: {IT}, to: Hand)", "Shuffle()"]),
    "put one of those cards onto the battlefield tapped and the other into your hand, then shuffle": (
        "",
        [],
        [
            f'Choose(from: [In(Library), Among({IT})], slot: "one")',
            'Move(what: Slot("one"), to: Battlefield, tapped: true)',
            f'Move(what: Those({IT}, [Not(Among(Slot("one")))]), to: Hand)',
            "Shuffle()",
        ],
    ),
    "put those cards onto the battlefield tapped, then shuffle": (
        "",
        [],
        [f"Move(what: {IT}, to: Battlefield, tapped: true)", "Shuffle()"],
    ),
    # Mission Briefing
    "surveil 2, then choose an instant or sorcery card in your graveyard. You may cast it this turn. If that spell would be put into "
    "your graveyard, exile it instead": (
        "",
        [],
        [
            "Act(act: Surveil, count: N(2))",
            f'Choose(from: [{YARD}, {CARDS}], slot: "it")',
            rules(f"MayPlayFrom(from: Graveyard, what: [Among({IT})], {EXILES})"),
        ],
    ),
    # Awaken the Maelstrom; its colors are in LINES
    "target player draws two cards. You may put an artifact card from your hand onto the battlefield. Create a token that's a copy of a "
    "permanent you control. Distribute three +1/+1 counters among one, two, or three creatures you control. Destroy target permanent an "
    "opponent controls": (
        "",
        ["(what: [Player])", "(what: [ControlledBy(Opponents)])"],
        [
            "Draw(who: Target(0), count: N(2))",
            f'Choose(from: [{HAND}, Type(Artifact)], min: N(0), slot: "one")',
            'Move(what: Slot("one"), to: Battlefield)',
            f'Choose(from: [In(Battlefield), {MINE}], slot: "like")',
            'Create(token: CopyOf(of: Slot("like")))',
            f'Choose(from: [{CREATURE}, {MINE}], max: N(3), slot: "those")',
            when(
                'Compare(Count(Slot("those")), Eq, N(2))',
                [
                    'Choose(from: [Among(Slot("those"))], slot: "more")',
                    'PutCounters(kind: "+1/+1", count: N(2), on: Slot("more"))',
                    'PutCounters(kind: "+1/+1", on: Those(Slot("those"), [Not(Among(Slot("more")))]))',
                ],
                [
                    'PutCounters(kind: "+1/+1", count: If(Compare(Count(Slot("those")), Eq, N(1)), N(3), N(1)), on: Slot("those"))'
                ],
            ),
            "Destroy(Target(1))",
        ],
    ),
    # Semester's End
    "exile any number of target creatures and/or planeswalkers you control. At the beginning of the next end step, return each of them "
    "to the battlefield under its owner's control. Each of them enters with an additional +1/+1 counter on it if it's a creature and an "
    "additional loyalty counter on it if it's a planeswalker": (
        "",
        [f"(what: [OneOf([Type(Creature), Type(Planeswalker)]), {MINE}], {ALL_OF_THEM})"],
        [
            'Move(what: Target(0), to: Exile, slot: "it")',
            "Delayed(next: true, ability: (when: Step(step: End, whose: Players), body: (effects: ["
            + rules(
                enters_with(CREATURE, "it", "+1/+1"), enters_with("Type(Planeswalker)", "it", "loyalty")
            )
            + f", Move(what: {IT}, to: Battlefield, under: Owner)])))",
        ],
    ),
    # Teferi's Time Twist
    "exile target permanent you control. Return that card to the battlefield under its owner's control at the beginning of the next end "
    "step. If it enters as a creature, it enters with an additional +1/+1 counter on it": (
        "",
        [f"(what: [{MINE}])"],
        [
            'Move(what: Target(0), to: Exile, slot: "it")',
            "Delayed(next: true, ability: (when: Step(step: End, whose: Players), body: (effects: ["
            + rules(enters_with(CREATURE, "it", "+1/+1"))
            + f", Move(what: {IT}, to: Battlefield, under: Owner)])))",
        ],
    ),
    # Finale of Promise
    "you may cast up to one target instant card and/or up to one target sorcery card from your graveyard each with mana value X or less "
    "without paying their mana costs. If a spell cast this way would be put into your graveyard, exile it instead. If X is 10 or more, "
    "copy each of those spells twice. You may choose new targets for the copies": (
        "",
        [
            f"(what: [{YARD}, Type({kind}), ManaValue(Le, X)], min: N(0))"
            for kind in ("Instant", "Sorcery")
        ],
        [
            'CastFree(what: Each([Target(0), Target(1)]), any_number: true, slot: "cast")',
            rules(
                'Replace(would: Move(what: [Among(Slot("cast"))], from: Stack, ' + SPELLBOUND.format(""),
                more=FOREVER,
            ),
            when(
                "Compare(X, Ge, N(10))",
                ['Copy(what: Slot("cast"), count: N(2), new_targets: true)'],
            ),
        ],
    ),
    # Display of Power
    "copy any number of target instant and/or sorcery spells. You may choose new targets for the copies": (
        "",
        [f"(what: [In(Stack), Spell, {CARDS}], {ALL_OF_THEM})"],
        ["Copy(what: Target(0), new_targets: true)"],
    ),
    # Green Sun's Twilight
    "reveal the top X plus one cards of your library. Choose a creature card and/or a land card from among them. Put those cards into "
    "your hand and the rest on the bottom of your library in a random order. If X is 5 or more, instead put the chosen cards onto the "
    "battlefield or into your hand and the rest on the bottom of your library in a random order": (
        "",
        [],
        [
            'Note(what: Top(count: Sum([X, N(1)])), slot: "top")',
            'Reveal(what: Slot("top"))',
            'Choose(from: [In(Library), Among(Slot("top"))], min: N(0), max: N(2), together: [OneEach([[Type(Creature)], [Type(Land)]])], '
            'slot: "those")',
            'Remember(slot: "play", value: N(0))',
            when(
                "Compare(X, Ge, N(5))",
                ['May(then: [Remember(slot: "play", value: N(1))])'],
            ),
            when(
                'Compare(Stored("play"), Eq, N(1))',
                ['Move(what: Slot("those"), to: Battlefield)'],
                ['Move(what: Slot("those"), to: Hand)'],
            ),
            'Move(what: Those(Slot("top"), [In(Library), Not(Among(Slot("those")))]), to: Library, bottom: true, random: true)',
        ],
    ),
    # Treasure Chest
    "trapped! — You lose 3 life": ("", [], ["LoseLife(who: You, amount: N(3))"]),
    "search your library for a card. If it's an artifact card, you may put it onto the battlefield. Otherwise, put that card into your "
    "hand. Then shuffle": (
        "",
        [],
        [
            'Search(slot: "it")',
            when(
                f"Is({IT}, [Type(Artifact)])",
                [f"May(then: [Move(what: {IT}, to: Battlefield)], or_else: [Move(what: {IT}, to: Hand)])"],
                [f"Move(what: {IT}, to: Hand)"],
            ),
            "Shuffle()",
        ],
    ),
}  # fmt: skip


@rule(any_of(PARTS))
def part(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\bX\b", m[1]):
        t.cards.x_said = True
    if "roll a d20" in m[1]:
        t.notes["roll"] = "one"  # What the table is about.
    return as_said(PARTS, t, m)
