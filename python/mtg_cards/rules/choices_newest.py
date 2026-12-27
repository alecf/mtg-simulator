"""Single cards again: bids, copies for each other target, chosen numbers, what waits in exile, and so on."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, rule
from .choices_lines import (
    ALL,
    CARDS,
    CREATURE,
    ENTERS,
    HAND,
    IT,
    LAND,
    MINE,
    YARD,
    activated,
    rules,
    some,
    triggered,
)  # fmt: skip
from .choices_lone import Table, any_of, as_said, when
from .choices_single import look
from .choices_solo import token

FOREVER = ", until: Forever"
FIVE = "White", "Blue", "Black", "Red", "Green"
ONES = "BasePower(Eq, N(1)), BaseToughness(Eq, N(1))"
SOON = "Happened(when: Discards(who: You))"
WALKER = "Type(Planeswalker)"
SOME_ONE = "OneOf([In(Battlefield), Player])"


def for_each_other(what: str, of: str) -> str:
    """Copies for each other permanent or player that it could target."""
    others = f"Not(Among(TargetsOf({what})))"
    return f"Copy(what: {what}, each: Some({of.format(others)}))"


ANY_OTHER = "Each([All([{0}]), Those(Players, [Player, {0}])])"


def auction(who: str, first: list[str]) -> list[str]:
    """Bids in turn order, until all others have declined to top the high one."""
    others = 'Sum([Count(Slot("in")), N(-1)])'
    asks = when(
        f'Compare(Stored("stood"), Lt, {others})',
        [
            'ChooseNumber(who: Slot("p"), max: N(1000000), slot: "more")',
            when(
                'Compare(Stored("more"), Ge, N(1))',
                [
                    'Remember(slot: "high", value: Sum([Stored("high"), Stored("more")]))',
                    'Note(what: Slot("p"), slot: "leader")',
                    'Remember(slot: "stood", value: N(0))',
                ],
                ['Remember(slot: "stood", value: Sum([Stored("stood"), N(1)]))'],
            ),
        ],
    )
    return [
        f'Note(what: {who}, slot: "in")',
        *first,
        'Note(what: You, slot: "leader")',
        'Remember(slot: "stood", value: N(0))',
        f'Process(does: [ForEach(what: Slot("in"), slot: "p", after_you: true, do: [{asks}])], '
        f'again: Compare(Stored("stood"), Lt, {others}))',
        'LoseLife(who: Slot("leader"), amount: Stored("high"))',
    ]


def spent_on(slot: str, what: str) -> str:
    return f'Rules(rules: [Replace(would: Damage(by: [Among(Slot("{slot}"))]), next: Time, does: [{what}])])'


LINES: dict[str, list[str]] = {
    # Etrata, Deadly Fugitive
    'Face-down creatures you control have "{2}{U}{B}: Turn ~ face up. If you can\'t, exile it, then you may cast the exiled card '
    'without paying its mana cost."': [
        f"Static(what: [FaceDown, {CREATURE}, {MINE}], does: [Gain(["
        + activated(
            'Mana("{2}{U}{B}")',
            "TurnFaceUp(This)",
            when(
                "Is(This, [In(Battlefield), FaceDown])",
                ['Move(what: This, to: Exile, slot: "it")', f"CastFree(what: {IT})"],
            ),
        )
        + "])])"
    ],
    # Ethereal Valkyrie
    "Whenever ~ enters or attacks, draw a card, then exile a card from your hand face down. It becomes foretold. Its foretell cost is "
    "its mana cost reduced by {2}.": [
        triggered(
            f"AnyOf([{ENTERS}, Attacks(what: [This])])",
            "Draw(who: You)",
            f'Choose(from: [{HAND}], slot: "one")',
            'Move(what: Slot("one"), to: Exile, face_down: (), slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Named(word: Foretell, cost: [ManaCostOf(of: This, less: 2)])])]{FOREVER})",
            f"Act(act: BecomeForetold, what: {IT})",
        )
    ],
    # Lilah, Undefeated Slickshot
    "Whenever you cast a multicolored instant or sorcery spell from your hand, exile that spell instead of putting it into your "
    "graveyard as it resolves. If you do, it becomes plotted.": [
        triggered(
            f"Casts(who: You, what: [ColorCount(Ge, N(2)), {CARDS}, CastFrom(Hand)])",
            rules(
                "Replace(would: Move(what: [Among(Triggering)], from: Stack, to: Graveyard, resolving: true), does: [To(zone: "
                "Exile), Also([Act(act: BecomePlotted, what: Now(Triggering))])])",
                more=FOREVER,
            ),
        )
    ],
    # The Foretold Soldier
    "Whenever ~ deals damage, exile it face down. It becomes foretold.": [
        triggered(
            "Damage(source: [This])",
            'Move(what: This, to: Exile, face_down: (), slot: "it")',
            f"Act(act: BecomeForetold, what: {IT})",
            more="together: true, to_all: true, ",
        )
    ],
    # Reservoir Kraken
    "At the beginning of each combat, if ~ is untapped, any opponent may tap an untapped creature they control. If they do, tap ~ and "
    'create a 1/1 blue Fish creature token with "This token can\'t be blocked."': [
        triggered(
            "Step(step: BeginCombat, whose: Players)",
            'Remember(slot: "done", value: N(0))',
            f'ForEach(what: Opponents, slot: "p", do: [MayPay(who: Slot("p"), cost: [TapUntapped(what: [{CREATURE}])], then: '
            '[Remember(slot: "done", value: N(1))])])',
            when(
                'Compare(Stored("done"), Ge, N(1))',
                [
                    "Tap(This)",
                    f"Create(token: {token(1, 1, 'Blue', 'Fish', 'Cant(what: Block(whom: [This]))')})",
                ],
            ),
            more="only_if: Not(Is(This, [Tapped])), ",
        )
    ],
    # Radiant Performer
    "When ~ enters, if you cast it from your hand, choose target spell or ability that targets only a single permanent or player. Copy "
    "that spell or ability for each other permanent or player the spell or ability could target. Each copy targets a different one of "
    "those permanents and players.": [
        triggered(
            ENTERS,
            for_each_other("Target(0)", ANY_OTHER),
            targets=f"(what: [In(Stack), TargetsOnly([{SOME_ONE}])])",
            more="only_if: Is(This, [WasCast(You), WasCastFrom(Hand)]), ",
        )
    ],
    # Agrus Kos, Eternal Soldier
    "Whenever ~ becomes the target of an ability that targets only it, you may pay {1}{R/W}. If you do, copy that ability for each "
    "other creature you control that ability could target. Each copy targets a different one of those creatures.": [
        triggered(
            "Targeted(what: [This], by: [Not(Spell), TargetsOnly([Among(This)])])",
            'MayPay(cost: [Mana("{1}{R/W}")], then: ['
            + for_each_other("TriggeringOther", f"All([{CREATURE}, {MINE}, Other, {{0}}])")
            + "])",
        )
    ],
    # Ore-Rich Stalactite and what it becomes, in two lines
    "Craft with four or more red instant and/or sorcery cards {3}{R}{R}": [
        f'Named(word: Craft, what: [Color(Red), {CARDS}], n: OrMore(N(4)), cost: [Mana("{{3}}{{R}}{{R}}")])'
    ],
    "{1}{R}, {T}: Choose an exiled card used to craft ~ at random. You may cast that card without paying its mana cost.": [
        activated(
            'Mana("{1}{R}"), Tap',
            'Choose(from: [In(Exile), Among(CraftedWith)], random: true, slot: "it")',
            f"CastFree(what: {IT})",
        )
    ],
    # Sunbird Standard
    "{T}: For each color among the exiled cards used to craft ~, add one mana of that color.": [
        activated(
            "Tap",
            *(
                when(f"Exists([In(Exile), Among(CraftedWith), Color({c})])", [f"AddMana([{c}])"])
                for c in FIVE
            ),
        )
    ],
    # Jasmine Boreal of the Seven, in two lines
    "{T}: Add {G}{W}. Spend this mana only to cast creature spells with no abilities.": [
        activated(
            "Tap",
            *(
                f"AddManaOf(choices: These([{c}]), only: [Cast([{CREATURE}, NoAbilities])])"
                for c in ("Green", "White")
            ),
        )
    ],
    "Creatures you control with no abilities can't be blocked by creatures with abilities.": [
        f"Cant(what: Block(what: [{CREATURE}, Not(NoAbilities)], whom: [{CREATURE}, {MINE}, NoAbilities]))"
    ],
    # Shadow Urchin
    "Whenever a creature you control with one or more counters on it dies, exile that many cards from the top of your library. Until "
    "your next end step, you may play those cards.": [
        triggered(
            f"Moves(what: [{CREATURE}, {MINE}], from: Battlefield, to: Graveyard)",
            'Move(what: Top(count: AllCounters(Triggering)), to: Exile, slot: "it")',
            rules(f"MayPlay(what: {IT})", more=", until: NextStepOf(End, You)"),
            more="only_if: Compare(AllCounters(Triggering), Ge, N(1)), ",
        )
    ],
    # Guildpact Paragon
    "Whenever you cast a spell that's exactly two colors, look at the top six cards of your library. You may reveal a card that's "
    "exactly two colors from among them and put it into your hand. Put the rest on the bottom of your library in a random order.": [
        triggered(
            "Casts(who: You, what: [ColorCount(Eq, N(2))])",
            look("N(6)"),
            'Choose(from: [In(Library), Among(Slot("top")), ColorCount(Eq, N(2))], min: N(0), slot: "one")',
            'Reveal(what: Slot("one"))',
            'Move(what: Slot("one"), to: Hand)',
            'Move(what: Those(Slot("top"), [In(Library), Not(Among(Slot("one")))]), to: Library, bottom: true, random: true)',
        )
    ],
    # Llanowar Greenwidow
    '{7}{G}: Return this card from your graveyard to the battlefield tapped. It gains "If ~ would leave the battlefield, '
    'exile it instead of putting it anywhere else." This ability costs {1} less to activate for each basic land type among lands you '
    "control.": [
        activated(
            'Mana("{7}{G}")',
            'Move(what: This, to: Battlefield, tapped: true, slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Replace(would: Move(what: [This], from: Battlefield), does: [To(zone: Exile)])])]"
            f"{FOREVER})",
            more='zone: Graveyard, costs: [(by: Less(mana: "{1}"), times: BasicLandTypes(All([Type(Land), ControlledBy(You)])))], ',
        )
    ],
    # Obosh, the Preypiercer
    "If a source you control with an odd mana value would deal damage to a permanent or player, it deals double that damage to that "
    "permanent or player instead.": [
        f"Replace(would: Damage(by: [{MINE}, Not(EvenManaValue)]), does: [Amount(Times(2, TriggeringAmount))])"
    ],
    # Boiling Rock Rioter
    "Whenever ~ attacks, you may cast an Ally spell from among cards you own exiled with ~.": [
        triggered(
            "Attacks(what: [This])",
            'CastPaying(what: All([In(Exile), Among(Linked("exiled")), OwnedBy(You)]), only: [Subtype("Ally")])',
        )
    ],
    # Jared Carthalion, in two lines
    "+1: Create a 3/3 Kavu creature token with trample that's all colors.": [
        activated(
            "Loyalty(N(1))",
            f"Create(token: {token(3, 3, ', '.join(FIVE), 'Kavu', 'Keyword(Trample)')})",
        )
    ],
    "−6: Return target multicolored card from your graveyard to your hand. If that card was all colors, draw a card and create two "
    "Treasure tokens.": [
        activated(
            "Loyalty(N(-6))",
            'Note(what: Those(Target(0), [ColorCount(Eq, N(5))]), slot: "all")',
            "Move(what: Target(0), to: Hand)",
            when(some(ALL), ["Draw(who: You)", "Create(token: Named(Treasure), count: N(2))"]),
            targets=f"(what: [{YARD}, ColorCount(Ge, N(2))])",
        )
    ],
    # Saheeli, the Gifted
    "−7: For each artifact you control, create a token that's a copy of it. Those tokens gain haste. Exile those tokens at the "
    "beginning of the next end step.": [
        activated(
            "Loyalty(N(-7))",
            f'Create(token: CopyOf(of: All([Type(Artifact), {MINE}])), slot: "made")',
            f'Lasting(what: Slot("made"), does: [Gain([Keyword(Haste)])]{FOREVER})',
            'Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [Move(what: Slot("made"), to: Exile)])))',
        )
    ],
    # Sanctum Prelate, in two lines
    "As ~ enters, choose a number.": [
        'Replace(would: Enter(), does: [First([ChooseNumber(max: N(1000000), slot: "number"), Link("number")])])'
    ],
    "Noncreature spells with mana value equal to the chosen number can't be cast.": [
        f'Cant(what: Use(Spells(what: [Not({CREATURE}), ManaValue(Eq, Stored("number"))])))'
    ],
    # Key to the Side-Door
    "{1}, {T}, Discard a legendary card with the same name as a legendary permanent you control: Draw two cards.": [
        activated(
            f'Mana("{{1}}"), Tap, Discard(what: [Supertype(Legendary), NameOf(All([Supertype(Legendary), {MINE}]))])',
            "Draw(who: You, count: N(2))",
        )
    ],
    # Mutated Cultist
    "When you cast this spell, remove all counters from up to one target permanent or opponent. The next spell you cast this turn costs "
    "{1} less to cast for each counter removed this way.": [
        triggered(
            "Casts(who: You, what: [This])",
            'Remember(slot: "n", value: AllCounters(Target(0)))',
            "RemoveCounters(from: Target(0))",
            'NextSpell(rules: [CostChange(of: Next(), by: Less(mana: "{1}"), times: Stored("n"))])',
            targets="(what: [OneOf([In(Battlefield), Opponent])], min: N(0))",
            more="zone: Stack, ",
        )
    ],
    # Bess, Soul Nourisher, in two lines
    "Whenever one or more other creatures you control with base power and toughness 1/1 enter, put a +1/+1 counter on ~.": [
        triggered(
            f"Moves(what: [{CREATURE}, Other, {MINE}, {ONES}], to: Battlefield)",
            'PutCounters(kind: "+1/+1", on: This)',
            more="together: true, ",
        )
    ],
    "Whenever ~ attacks, each other creature you control with base power and toughness 1/1 gets +X/+X until end of turn, where X is the "
    "number of +1/+1 counters on ~.": [
        triggered(
            "Attacks(what: [This])",
            'Remember(slot: "n", value: Counters("+1/+1", This))',
            f"Lasting(what: All([{CREATURE}, Other, {MINE}, {ONES}]), does: [Boost(power: Stored(\"n\"), toughness: Stored(\"n\"))])",
        )
    ],
    # Strict Proctor
    "Whenever a permanent entering causes a triggered ability to trigger, counter that ability unless its controller pays {2}.": [
        triggered(
            "Triggers(Moves(what: [], to: Battlefield))",
            'MayPay(who: Controller(Triggering), cost: [Mana("{2}")], or_else: [Counter(Triggering)])',
        )
    ],
    # Spinerock Tyrant
    "Whenever you cast an instant or sorcery spell with a single target, you may copy it. If you do, those spells gain wither. You may "
    "choose new targets for the copy.": [
        triggered(
            f"Casts(who: You, what: [{CARDS}, TargetCount(Eq, 1)])",
            'May(then: [Copy(what: Triggering, new_targets: true, slot: "copies"), Lasting(what: Each([Triggering, '
            f'Slot("copies")]), does: [Gain([Keyword(Wither)])]{FOREVER})])',
        )
    ],
    # Ashling the Pilgrim
    "{1}{R}: Put a +1/+1 counter on ~. If this is the third time this ability has resolved this turn, remove all +1/+1 counters from ~, "
    "and it deals that much damage to each creature and each player.": [
        activated(
            'Mana("{1}{R}")',
            'PutCounters(kind: "+1/+1", on: This)',
            when(
                "Compare(TimesResolved, Eq, N(3))",
                [
                    'Remember(slot: "n", value: Counters("+1/+1", This))',
                    'RemoveCounters(kind: "+1/+1", from: This)',
                    f'Damage(to: Each([All([{CREATURE}]), Players]), amount: Stored("n"))',
                ],
            ),
        )
    ],
    # Embermouth Sentinel
    "When ~ enters, you may search your library for a basic land card, reveal it, then shuffle and put that card on top. If you control "
    "a Dragon, put that card onto the battlefield tapped instead.": [
        triggered(
            ENTERS,
            f'May(then: [Search(what: [Supertype(Basic), {LAND}], reveal: true, slot: "it"), '
            + when(
                f'Exists([Subtype("Dragon"), {MINE}])',
                [f"Move(what: {IT}, to: Battlefield, tapped: true)", "Shuffle()"],
                [f"Shuffle(except: {IT})"],
            )
            + "])",
        )
    ],
    # Dark Matter Manipulator
    "~ gets +2/+0 for every seven cards in your graveyard.": [
        f"Static(what: [This], does: [Boost(power: Times(2, Share(of: Count(All([{YARD}])), parts: 7)))])"
    ],
    # Spiders-Man, Heroic Horde
    "When ~ enters, if they were cast using web-slinging, you gain 3 life and create two 2/1 green Spider creature tokens with reach.": [
        triggered(
            ENTERS,
            "GainLife(who: You, amount: N(3))",
            f"Create(token: {token(2, 1, 'Green', 'Spider', 'Keyword(Reach)')}, count: N(2))",
            more='only_if: Paid("WebSlinging"), ',
        )
    ],
    # Hoarder's Overflow
    "When ~ enters and whenever you expend 4, put a stash counter on it.": [
        triggered(
            f"AnyOf([{ENTERS}, Expends(who: You, n: 4)])", 'PutCounters(kind: "stash", on: This)'
        )
    ],
    # Oko, Shadowmoor Scion
    '−6: Choose a creature type. You get an emblem with "Creatures you control of the chosen type get +3/+3 and have vigilance and '
    'hexproof."': [
        activated(
            "Loyalty(N(-6))",
            'ChooseWord(from: Any(CreatureType), slot: "type")',
            f'Emblem(abilities: [Static(what: [{CREATURE}, {MINE}, Chosen("type")], does: [Boost(power: N(3), toughness: N(3)), '
            "Gain([Keyword(Vigilance), Keyword(Hexproof)])])])",
        )
    ],
    # Kaya, Intangible Slayer
    "−3: Exile target creature or enchantment. If it wasn't an Aura, create a token that's a copy of it, except it's a 1/1 white Spirit "
    "creature with flying in addition to its other types.": [
        activated(
            "Loyalty(N(-3))",
            'Note(what: Those(Target(0), [Not(Subtype("Aura"))]), slot: "one")',
            "Move(what: Target(0), to: Exile)",
            'Create(token: CopyOf(of: Slot("one"), except: [Is([Colors(colors: [White]), CardTypes(types: [Creature], keep: true), '
            'Subtypes(types: ["Spirit"], keep: true), Base(power: N(1), toughness: N(1)), Gain([Keyword(Flying)])])]))',
            targets=f"(what: [OneOf([{CREATURE}, Type(Enchantment)])])",
        )
    ],
    # Wizard's Spellbook
    "{T}: Exile target instant or sorcery card from a graveyard. Roll a d20. Activate only as a sorcery.\n1—9 | Copy that card. You may "
    "cast the copy.\n10—19 | Copy that card. You may cast the copy by paying {1} rather than paying its mana cost.\n20 | Copy each card "
    "exiled with ~. You may cast any number of the copies without paying their mana costs.": [
        activated(
            "Tap",
            'Move(what: Target(0), to: Exile, slot: "exiled")',
            'Link("exiled")',
            'RollDice(sides: 20, slot: "roll")',
            (COPIED := 'CopyCard(what: Slot("exiled"), slot: "copy")')
            and f'Table(of: Stored("roll"), rows: [(from: 1, to: 9, does: [{COPIED}, CastPaying(what: Slot("copy"))]), '
            f'(from: 10, to: 19, does: [{COPIED}, CastFor(what: Slot("copy"), cost: [Mana("{{1}}")])]), (from: 20, to: 20, does: '
            '[CopyCard(what: All([In(Exile), Among(Linked("exiled"))]), slot: "copies"), CastFree(what: Slot("copies"), '
            "any_number: true)])])",
            targets=f"(what: [In(Graveyard), {CARDS}])",
            more="sorcery_speed: true, ",
        )
    ],
    # Typhoid Mary, Fractured
    "Whenever ~ attacks, choose one at random. If you discarded a card this turn, you choose one instead.\n• Mary — Create a Treasure "
    "token.\n• ~ — Draw a card.\n• Bloody Mary — Each opponent loses 2 life and you gain 2 life.": [
        f"Triggered(when: Attacks(what: [This]), provided: {cond}, body: (modes: ({how}options: [(effects: [Create(token: "
        "Named(Treasure))]), (effects: [Draw(who: You)]), (effects: [LoseLife(who: Opponents, amount: N(2)), GainLife(who: You, "
        "amount: N(2))])])))"
        for cond, how in (
            (f"Not({SOON})", "random: true, "),
            (SOON, ""),
        )
    ],
}  # fmt: skip


@line_rule(r"((?:.|\n)+)")
def whole_line(p: Parser, m: re.Match[str]) -> list[str]:
    if not (does := LINES.get(m[1])):
        raise Refused(m[1])
    return does


PARTS: Table = {
    # Illicit Auction
    "each player may bid life for control of target creature. You start the bidding with a bid of 0. In turn order, each player may top "
    "the high bid. The bidding ends if the high bid stands. The high bidder loses life equal to the high bid and gains control of the "
    "creature": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            *auction("Players", ['Remember(slot: "high", value: N(0))']),
            'Lasting(what: Target(0), does: [Control(Slot("leader"))], until: Forever)',
        ],
    ),
    # Mages' Contest
    "you and target spell's controller bid life. You start the bidding with a bid of 1. In turn order, each player may top the high "
    "bid. The bidding ends if the high bid stands. The high bidder loses life equal to the high bid. If you win the bidding, counter "
    "that spell": (
        "",
        ["(what: [In(Stack), Spell])"],
        [
            *auction(
                "Each([You, Controller(Target(0))])", ['Remember(slot: "high", value: N(1))']
            ),
            when('Is(Slot("leader"), [Among(You)])', ["Counter(Target(0))"]),
        ],
    ),
    # Pain's Reward
    "each player may bid life. You start the bidding with a bid of any number. In turn order, each player may top the high bid. The "
    "bidding ends if the high bid stands. The high bidder loses life equal to the high bid and draws four cards": (
        "",
        [],
        [
            *auction("Players", ['ChooseNumber(max: N(1000000), slot: "high")']),
            'Draw(who: Slot("leader"), count: N(4))',
        ],
    ),
    # Jace's Machinations
    "until end of turn, you may activate loyalty abilities of Jace planeswalkers you control on any player's turn any time you could "
    "cast an instant": (
        "",
        [],
        [rules(f'LoyaltyAsInstant([Subtype("Jace"), {WALKER}, {MINE}])')],
    ),
    # The Tale of Tamiyo, in two parts
    "mill two cards. If two cards that share a card type were milled this way, draw a card and repeat this process": (
        "",
        [],
        [
            f'Process(does: [Note(what: Each([]), slot: "again"), Mill(who: You, count: N(2), slot: "all"), ForEach(what: {ALL}, '
            'slot: "one", do: ['
            + when(
                f'Exists([Among({ALL}), Not(Among(Slot("one"))), SharesCardType(Slot("one")), OneOf([In(Graveyard), In(Exile), '
                "In(Library), In(Hand), In(Command)])])",
                ['Note(what: You, slot: "again")'],
            )
            + "]), "
            + when(some('Slot("again")'), ["Draw(who: You)"])
            + "], again: Compare(Count(Slot(\"again\")), Ge, N(1)))",
        ],
    ),
    "exile any number of target instant, sorcery, and/or Tamiyo planeswalker cards from your graveyard. Copy them. You may cast any "
    "number of the copies": (
        "",
        [
            f'(what: [{YARD}, OneOf([Type(Instant), Type(Sorcery), AllOf([Subtype("Tamiyo"), {WALKER}])])], min: N(0), max: N(1000))'
        ],
        [
            'Move(what: Target(0), to: Exile, slot: "it")',
            f'CopyCard(what: {IT}, slot: "copies")',
            'Choose(from: [In(Exile), Among(Slot("copies"))], min: N(0), max: N(1000), ordered: true, slot: "cast")',
            'ForEach(what: Slot("cast"), slot: "one", do: [CastPaying(what: Slot("one"))])',
        ],
    ),
    # Desperate Gambit
    "choose a source you control and flip a coin. If you win the flip, the next time that source would deal damage this turn, it deals "
    "double that damage instead. If you lose the flip, the next time it would deal damage this turn, prevent that damage": (
        "",
        [],
        [
            f'ChooseSource(what: [{MINE}], slot: "it")',
            'FlipCoin(who: You, slot: "won")',
            when(
                'Compare(Stored("won"), Ge, N(1))',
                [spent_on("it", "Amount(Times(2, TriggeringAmount))")],
                [spent_on("it", "Prevent(None)")],
            ),
        ],
    ),
    # Galvanic Relay
    "exile the top card of your library. During your next turn, you may play that card": (
        "",
        [],
        [
            'Move(what: Top(), to: Exile, slot: "it")',
            rules(
                f"MayPlay(what: {IT}, later: true, only_if: Some(TurnOf(You)))",
                more=", until: EndOfNextTurn(You)",
            ),
        ],
    ),
    # The Parting of the Ways
    "exile the top five cards of your library. For each nonland card exiled this way, put a number of time counters on that card equal "
    "to its mana value. If it doesn't have suspend, it gains suspend": (
        "",
        [],
        [
            'Move(what: Top(count: N(5)), to: Exile, slot: "all")',
            f'Note(what: Those({ALL}, [In(Exile), Not({LAND})]), slot: "it")',
            f'ForEach(what: {IT}, slot: "one", do: [PutCounters(kind: "time", count: ManaValue(Slot("one")), on: Slot("one"))])',
            f"Lasting(what: Those({IT}, [Not(Has(Suspend))]), until: Forever, does: [Gain([Keyword(SuspendOnly)])])",
        ],
    ),
    # Emergency Powers
    "each player shuffles their hand and graveyard into their library, then draws seven cards. Exile ~": (
        "",
        [],
        [
            "Move(what: Each([All([In(Hand)]), All([In(Graveyard)])]), to: Library)",
            "Shuffle(who: Players)",
            "Draw(who: Players, count: N(7))",
            "Move(what: This, to: Exile)",
        ],
    ),
    # Graven Lore
    "scry X, where X is the amount of {S} spent to cast this spell, then draw three cards": (
        "",
        [],
        [
            "Act(act: Scry, count: SpentFrom(of: This, from: [Supertype(Snow)]))",
            "Draw(who: You, count: N(3))",
        ],
    ),
    # Ride Down
    "destroy target blocking creature. Creatures that were blocked by that creature this combat gain trample until end of turn": (
        "",
        [f"(what: [{CREATURE}, Blocking])"],
        [
            'Note(what: Those(Target(0), [Happened(when: Blocks(what: []), during: Combat)]), slot: "one")',
            f'Note(what: All([{CREATURE}, BlockedByWhat(Slot("one"))]), slot: "it")',
            "Destroy(Target(0))",
            f"Lasting(what: {IT}, does: [Gain([Keyword(Trample)])])",
        ],
    ),
    # Reverse the Sands
    "redistribute any number of players' life totals": ("", [], ["RedistributeLife(Players)"]),
    # Spiteful Repossession
    "~ deals damage to each opponent who controls more lands than you equal to the difference. Then create a number of Treasure tokens "
    "equal to the damage dealt this way": (
        "",
        [],
        [
            'ForEach(what: Opponents, slot: "p", do: [Remember(slot: "n", value: Sum([Count(All([Type(Land), '
            f'ControlledBy(Slot("p"))])), Times(-1, Count(All([{LAND}, {MINE}])))])), '
            + when(
                'Compare(Stored("n"), Ge, N(1))',
                [
                    'Damage(to: Slot("p"), amount: Stored("n"), total: "dealt")',
                    'Remember(slot: "all", value: Sum([Stored("all"), Stored("dealt")]))',
                ],
            )
            + "])",
            'Create(token: Named(Treasure), count: Stored("all"))',
        ],
    ),
    # Vault 101: Birthday Party
    "you may put an Aura or Equipment card from your hand or graveyard onto the battlefield. If an Equipment is put onto the "
    "battlefield this way, you may attach it to a creature you control": (
        "",
        [],
        [
            'Choose(from: [OneOf([In(Hand), In(Graveyard)]), OwnedBy(You), OneOf([Subtype("Aura"), Subtype("Equipment")])], min: '
            'N(0), slot: "one")',
            'Move(what: Slot("one"), to: Battlefield, slot: "new")',
            when(
                'Is(Slot("new"), [In(Battlefield), Subtype("Equipment")])',
                [
                    f'Choose(from: [{CREATURE}, {MINE}], min: N(0), slot: "whom")',
                    'Attach(what: Slot("new"), to: Slot("whom"))',
                ],
            ),
        ],
    ),
    # Gale's Redirection, in three parts
    "exile target spell, then roll a d20 and add that spell's mana value": (
        "",
        ["(what: [In(Stack), Spell])"],
        [
            'Remember(slot: "more", value: ManaValue(Target(0)))',
            'Move(what: Target(0), to: Exile, slot: "it")',
            'RollDice(sides: 20, plus: Some(Stored("more")), slot: "roll")',
        ],
    ),
    "you may cast the exiled card for as long as it remains exiled, and you may spend mana as though it were mana of any color to cast "
    "that spell": ("also", [], [
        rules(
            f"MayPlay(what: Those({IT}, [Not(Type(Land))]))",
            f"AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now({IT}))])), colors_only: true)",
            more=FOREVER,
        )
    ]),
    "you may cast the exiled card without paying its mana cost for as long as it remains exiled": (
        "also",
        [],
        [rules(f"MayPlay(what: Those({IT}, [Not(Type(Land))]), paying: Some([]))", more=FOREVER)],
    ),
}  # fmt: skip


@rule(any_of(PARTS))
def part(t: Text, m: re.Match[str]) -> list[str]:
    if "roll a d20" in m[1]:
        t.notes["roll"] = "one"  # What the table is about.
    return as_said(PARTS, t, m)
