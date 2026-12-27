"""More whole lines that only one card has each."""

from __future__ import annotations

import re

from ..parse import TOGETHER, Parser, Text, line_rule, more
from .choices_lone import when
from .choices_solo import token
from .library_leftovers import next_end, triggered
from .tail_single import (
    ALL,
    ARTIFACT,
    COMBAT,
    CREATURE,
    DIES,
    ENTERS,
    HERS,
    HOST,
    IT,
    LAND,
    MANY,
    MINE,
    ONE,
    THEIRS,
    activated,
    boost,
    lasting,
    mana,
    put,
    spell,
    turned_down,
)

ATTACKS = "Attacks(what: [This])"
#: "Another of those", once it has been chosen.
COLLECT = f'Note(what: Each([{ALL}, {ONE}]), slot: "all"), Note(what: Each([]), slot: "one")'
TREASURE = "Named(Treasure)"
SPELLS = "OneOf([Type(Instant), Type(Sorcery)])"
FLYING = "Has(Flying)"


def later(event: str, *does: str) -> str:
    """Once, as that happens."""
    return f"Delayed(ability: (when: {event}, body: (effects: [{', '.join(does)}])))"


def add(color: str, *only: str, count: int = 1) -> str:
    n = f", count: N({count})" if count > 1 else ""
    return f"AddManaOf(choices: These([{color}]){n}, only: [{', '.join(only)}])"


def shares(kinds: tuple[str, ...]) -> str:
    """It is of one of these types, and so is the first target."""
    each = (f"AllOf([{k}, SharesCardType(Those(Target(0), [{k}]))])" for k in kinds)
    return f"OneOf([{', '.join(each)}])"


TWIN = (
    'New(name: "Stangg Twin", colors: [Red, Green], supertypes: [Legendary], types: [Creature], '
    'subtypes: ["Human", "Warrior"], power: N(3), toughness: N(4))'
)
SQUIRREL = token(1, 1, "Green", "Squirrel")
LAST_CHOSEN = [
    triggered(COMBAT, ['Choose(from: [Opponent], slot: "player")', 'LinkAnew("player")'])
]
TO_LAST_CHOSEN = f'{CREATURE}, Attacking, AttackingWhom(Linked("player"))'

LINES: dict[str, list[str]] = {
    # ---- Counters ----
    "Proliferate, then choose any number of permanents you control that had a counter put on them this way. Those "
    "permanents phase out.": [
        spell(
            [
                'Act(act: Proliferate, slot: "all")',
                f'Choose(from: [Among({ALL}), {MINE}], {MANY}, slot: "one")',
                f"Phase(out: {ONE})",
            ]
        )
    ],
    "When ~ dies, if it had one or more -1/-1 counters on it, its owner draws that many cards and each other player "
    "loses that much life.": [
        triggered(
            DIES,
            [
                'Draw(who: Owner(Triggering), count: Counters("-1/-1", Triggering))',
                "LoseLife(who: All([Player, Not(Among(Owner(Triggering)))]), "
                'amount: Counters("-1/-1", Triggering))',
            ],
            more_='only_if: Compare(Counters("-1/-1", Triggering), Ge, N(1)), ',
        )
    ],
    "{2}, {T}: Draw a card and put a point counter on ~. Then if it has five or more point counters on it, sacrifice it "
    "and create a Treasure token.": [
        activated(
            f"{mana('{2}')}, Tap",
            [
                "Draw(who: You)",
                put("point", "This"),
                when(
                    'Compare(Counters("point", This), Ge, N(5))',
                    ["Sacrifice(who: You, what: [This])", f"Create(token: {TREASURE})"],
                ),
            ],
        )
    ],
    "At the beginning of combat on your turn, draw a card for every five creature types among non-Borg creatures you "
    "control. If you draw three or more cards this way, put two +1/+1 counters on each creature you control.": [
        triggered(
            COMBAT,
            [
                "Draw(who: You, count: Quotient(CreatureTypesAmong(All("
                f'[{CREATURE}, Not(Subtype("Borg")), {MINE}])), N(5)), slot: "drawn")',
                when(
                    'Compare(Count(Slot("drawn")), Ge, N(3))',
                    [put("+1/+1", f"All([{CREATURE}, {MINE}])", "N(2)")],
                ),
            ],
        )
    ],
    # ---- The stack ----
    "Choose target spell or ability with one or more targets. Roll a d20 and add the greatest power among creatures you "
    "control.\n1—14 | You may choose new targets for that spell or ability.\n15+ | You may choose new targets for that "
    "spell or ability. Then copy it. You may choose new targets for the copy.": [
        spell(
            [
                f"RollDice(sides: 20, plus: Highest(Power, All([{CREATURE}, {MINE}])), "
                'slot: "roll")',
                'Table(of: Stored("roll"), rows: ['
                "(from: 0, to: 14, does: [ChangeTargets(what: Target(0), how: New)]), "
                "(from: 15, does: [ChangeTargets(what: Target(0), how: New), "
                "Copy(what: Target(0), new_targets: true)])])",
            ],
            "(what: [In(Stack), TargetCount(Ge, 1)])",
        )
    ],
    "Counter all spells your opponents control and all abilities your opponents control. Create a 1/1 blue and black "
    "Faerie creature token with flying for each spell and ability countered this way.": [
        spell(
            [
                f'Note(what: All([In(Stack), {THEIRS}]), slot: "all")',
                f'Remember(slot: "many", value: Count({ALL}))',
                f"Counter({ALL})",
                # Those that can't be countered are still there.
                f'Create(count: Sum([Stored("many"), Times(-1, Count(All([In(Stack), Among({ALL})])))]), '
                f"token: {token(1, 1, 'Blue, Black', 'Faerie', 'Keyword(Flying)')})",
            ]
        )
    ],
    "Whenever a player casts a spell, if no colored mana was spent to cast it, counter that spell.": [
        triggered(
            "Casts(who: Players)",
            ["Counter(Triggering)"],
            more_="only_if: Compare(ColorsSpentOn(Triggering), Eq, N(0)), ",
        )
    ],
    "Whenever one or more creatures you control become the target of an activated ability, draw a card. This ability "
    "triggers only once each turn.": [
        triggered(
            f"Targeted(what: [{CREATURE}, {MINE}], by: [In(Stack), ActivatedAbility])",
            ["Draw(who: You)"],
            more_="together: true, per_turn: 1, ",
        )
    ],
    "Whenever you cast a spell that targets only a single creature, gain control of that creature until end of turn. If "
    "it's your turn, untap that creature and it gains haste until end of turn.": [
        triggered(
            f"Casts(who: You, what: [TargetsOnly([{CREATURE}])])",
            [
                'Note(what: TargetsOf(Triggering), slot: "it")',
                lasting(IT, "Control(You)"),
                when(
                    "TurnOf(You)",
                    [f"Untap({IT})", lasting(IT, "Gain([Keyword(Haste)])")],
                ),
            ],
        )
    ],
    "Whenever you cast a spell that has convoke, ~ deals 1 damage to each opponent and each battle they protect.": [
        triggered(
            "Casts(who: You, what: [Has(Convoke)])",
            [
                "Damage(to: Each([Opponents, All([Type(Battle), ProtectedBy(Opponents)])]), amount: N(1))"
            ],
        )
    ],
    "Whenever you cast an instant or sorcery spell, creatures you control get +1/+0 until end of turn for each color of "
    "mana spent to cast that spell.": [
        triggered(
            f"Casts(who: You, what: [{SPELLS}])",
            [lasting(f"All([{CREATURE}, {MINE}])", boost("ColorsSpentOn(Triggering)"))],
        )
    ],
    # ---- Mana ----
    "{T}: Add {G}. When you spend this mana to cast a Dragon creature spell, it enters with an additional +1/+1 counter on "
    "it and gains hexproof until your next turn.": [
        activated(
            "Tap",
            [
                'AddManaOf(choices: These([Green]), when_spent: (on: Cast([Type(Creature), Subtype("Dragon")]), '
                "body: (effects: [Rules(rules: [Replace(would: Enter(what: [Among(Triggering)]), "
                'does: [Counters(kind: "+1/+1")])], until: Forever), '
                + lasting("Triggering", "Gain([Keyword(Hexproof)])", until="NextTurn(You)")
                + "])))"
            ],
        )
    ],
    "{T}: Add {U}. Spend this mana only to cast an instant or sorcery spell or a kicked spell.": [
        activated("Tap", [add("Blue", f"Cast([{SPELLS}])", 'Cast([PaidFor("Kicker")])')])
    ],
    "{T}: Add {U}. Spend this mana only to cast an enchantment spell, unlock a door, or turn a permanent face up.": [
        activated(
            "Tap",
            [
                add(
                    "Blue",
                    "Cast([Type(Enchantment)])",
                    "Special(of: Unlock)",
                    "Special(of: TurnFaceUp)",
                )
            ],
        )
    ],
    "{T}: Add {U}. Spend this mana only to pay a disturb cost or cast an instant or sorcery spell.": [
        activated("Tap", [add("Blue", "Word(Disturb)", f"Cast([{SPELLS}])")])
    ],
    "{T}: Add {R}{R}. Spend this mana only to activate power-up abilities.": [
        activated("Tap", [add("Red", "Word(PowerUp)", count=2)])
    ],
    "At the beginning of each end step, each player who tapped a land for mana this turn sacrifices a land of their "
    "choice. ~ deals 2 damage to each player who sacrificed a Plains this way.": [
        triggered(
            "Step(step: End, whose: Players)",
            [
                f"Sacrifice(who: All([Player, Happened(when: TappedForMana(what: [{LAND}]), to: Player)]), "
                f'what: [{LAND}], slot: "gone")',
                'Damage(to: Controller(Those(Slot("gone"), [Subtype("Plains")])), amount: N(2))',
            ],
        )
    ],
    "When ~ enters, each player sacrifices all lands they control except for three.": [
        triggered(
            ENTERS,
            [
                f'ForEach(what: Players, slot: "p", do: [Choose(who: Slot("p"), from: [{LAND}, '
                f'ControlledBy(Slot("p"))], min: N(3), max: N(3), slot: "one"), {COLLECT}])',
                f"Sacrifice(who: Players, what: [{LAND}, Not(Among({ALL}))], count: N(1000))",
            ],
        )
    ],
    # ---- Control ----
    "Exchange control of target artifact or creature and another target permanent that shares one of those types with "
    "it.": [
        spell(
            ["ExchangeControl(what: Each([Target(0), Target(1)]))"],
            f"(what: [OneOf([{ARTIFACT}, {CREATURE}])]), "
            f"(what: [Not(Among(Target(0))), {shares((ARTIFACT, CREATURE))}])",
        )
    ],
    "{5}, Sacrifice ~: Exchange control of target artifact, creature, or land you control and target permanent an "
    "opponent controls that shares one of those types with it. If those permanents are exchanged this way, destroy all "
    "Auras attached to them.": [
        activated(
            f"{mana('{5}')}, Sacrifice(what: [This])",
            [
                'ExchangeControl(what: Each([Target(0), Target(1)]), slot: "all")',
                f'Destroy(All([Subtype("Aura"), AttachedTo([Among({ALL})])]))',
            ],
            f"(what: [OneOf([{ARTIFACT}, {CREATURE}, {LAND}]), {MINE}]), "
            f"(what: [{THEIRS}, {shares((ARTIFACT, CREATURE, LAND))}])",
        )
    ],
    "Whenever an Aura you control becomes attached to a nonland permanent an opponent controls with mana value less than "
    "or equal to that Aura's mana value, gain control of that permanent for as long as that Aura is attached to it.": [
        triggered(
            f'Attached(what: [Subtype("Aura"), {MINE}], to: [Not({LAND}), {THEIRS}])',
            [
                'Note(what: Triggering, slot: "one")',
                lasting(
                    "TriggeringOther",
                    "Control(You)",
                    until=f'While(Exists([Among({ONE}), AttachedTo([Among(Slot("#those"))])]))',
                ),
            ],
            more_="provided: Is(TriggeringOther, [ManaValue(Le, ManaValue(Triggering))]), ",
        )
    ],
    "Whenever you're dealt combat damage, the attacking player gains control of ~ and untaps it.": [
        triggered(
            "Damage(source: [], to: [Among(You)], combat: true)",
            [
                lasting("This", "Control(All([Player, ActivePlayer]))", until="Forever"),
                "Untap(This)",
            ],
            more_="together: true, ",
        )
    ],
    "Whenever three or more creatures you control with flying attack, each player gains control of a nonland permanent of "
    "your choice controlled by the player to their right.": [
        triggered(
            f"AttacksWith(who: You, what: [{FLYING}], least: 3)",
            [
                f'ForEach(what: Players, slot: "p", do: [Choose(from: [Not({LAND}), '
                f'ControlledBy(RightOf(Slot("p")))], slot: "one"), {COLLECT}])',
                f'ForEach(what: {ALL}, slot: "one", do: ['
                + lasting(ONE, f"Control(LeftOf(Controller({ONE})))", until="Forever")
                + "])",
            ],
        )
    ],
    "Gain control of target artifact or creature until end of turn. Untap that permanent. It gains haste until end of turn. "
    "If it's a Spacecraft, put ten charge counters on it. If you do, remove ten charge counters from it at the beginning "
    "of the next end step.": [
        spell(
            [
                lasting("Target(0)", "Control(You)"),
                "Untap(Target(0))",
                lasting("Target(0)", "Gain([Keyword(Haste)])"),
                when(
                    'Is(Target(0), [Subtype("Spacecraft")])',
                    [
                        'Note(what: Target(0), slot: "it")',
                        put("charge", IT, "N(10)"),
                        'ThisWay("done")',
                        when(
                            'Compare(Count(Slot("done")), Ge, N(1))',
                            [next_end(f'RemoveCounters(kind: "charge", count: N(10), from: {IT})')],
                        ),
                    ],
                ),
            ],
            f"(what: [OneOf([{ARTIFACT}, {CREATURE}])])",
        )
    ],
    # ---- Combat ----
    "At the beginning of combat on your turn, choose an opponent.": LAST_CHOSEN,
    "Creatures attacking the last chosen player have menace.": [
        f"Static(what: [{TO_LAST_CHOSEN}], does: [Gain([Keyword(Menace)])])"
    ],
    "Creatures attacking the last chosen player get +1/+0.": [
        f"Static(what: [{TO_LAST_CHOSEN}], does: [{boost('N(1)')}])"
    ],
    "{X}{U}: This turn, creatures can't attack unless their controller pays {X} for each attacking creature they control.": [
        activated(
            mana("{X}{U}"),
            [
                'Remember(slot: "much", value: X)',
                'Rules(rules: [AttackCost(cost: [Mana("{1}")], times: Stored("much"))])',
            ],
        )
    ],
    "Target opponent skips all combat phases of their next turn.": [
        spell(
            [
                "Rules(rules: [Replace(would: Phase(phase: Combat, whose: Target(0)), does: [Do([])])], "
                "until: DuringNextTurn(Target(0)))"
            ],
            "(what: [Opponent])",
        )
    ],
    "Whenever ~ attacks, create a 1/1 green Squirrel creature token that's tapped and attacking for each Attraction you've "
    "visited this turn.": [
        triggered(
            ATTACKS,
            [f"Create(count: Visited(You), token: {SQUIRREL}, tapped: true, combat: Attacking())"],
        )
    ],
    "Whenever equipped creature attacks, you may sacrifice a permanent other than that creature or ~. If you do, draw a "
    "card.": [
        triggered(
            f"Attacks(what: [{HOST}])",
            [
                "MayPay(cost: [Sacrifice(what: [Not(Among(Triggering)), Not(This)])], then: [Draw(who: You)])"
            ],
        )
    ],
    "Whenever ~ attacks, create TWIN, a legendary 3/4 red and green Human Warrior creature token. It enters tapped and "
    "attacking. For each Aura and Equipment attached to ~, create a token that's a copy of it attached to ~ Twin. "
    "Sacrifice all tokens created this way at the beginning of the next end step.": [
        triggered(
            ATTACKS,
            [
                f'Create(token: {TWIN}, tapped: true, combat: Attacking(), slot: "twin")',
                'Create(token: CopyOf(of: All([OneOf([Subtype("Aura"), Subtype("Equipment")]), '
                'AttachedTo([This])])), attached: Slot("twin"), slot: "others")',
                'Note(what: Each([Slot("twin"), Slot("others")]), slot: "all")',
                next_end(f"Sacrifice(who: You, what: [Among({ALL})], count: N(1000))"),
            ],
        )
    ],
    "When ~ enters, create TWIN, a legendary 3/4 red and green Human Warrior creature token. Exile that token when ~ "
    "leaves the battlefield. Sacrifice ~ when that token leaves the battlefield.": [
        triggered(
            ENTERS,
            [
                f'Create(token: {TWIN}, slot: "twin")',
                later(
                    "Moves(what: [This], from: Battlefield)", 'Move(what: Slot("twin"), to: Exile)'
                ),
                later(
                    'Moves(what: [Among(Slot("twin"))], from: Battlefield)',
                    "Sacrifice(who: You, what: [This])",
                ),
            ],
        )
    ],
    "{T}: Destroy target creature of your choice, then destroy target creature of an opponent's choice. Activate only "
    "during your turn, before attackers are declared.": [
        activated(
            "Tap",
            ["Destroy(Target(0))", "Destroy(Target(1))"],
            f'(what: [{CREATURE}]), (what: [{CREATURE}], by: Slot("they"))',
            'opponent: "they", only_if: AllOf([TurnOf(You), Combat(before: Some(DeclareAttackers))]), ',
        )
    ],
    "Up to two target creatures each get +0/+3 until end of turn. Untap those creatures. At this turn's next end of combat, "
    "tap each creature that was blocked by one of those creatures this turn and it doesn't untap during its controller's "
    "next untap step.": [
        spell(
            [
                lasting("Target(0)", boost("N(0)", "N(3)")),
                "Untap(Target(0))",
                'Note(what: Target(0), slot: "all")',
                "Delayed(this_turn: true, next: true, ability: (when: Step(step: EndCombat, whose: Players), "
                f"body: (effects: [Note(what: All([{CREATURE}, Happened(when: Blocks(what: [Among({ALL})], "
                f'each: true), to: Other)]), slot: "they"), Tap(Slot("they")), '
                'ForEach(what: Slot("they"), slot: "one", do: [Rules(rules: [Cant(what: UntapInStep('
                f"[Among({ONE})]))], until: AfterUntap(Controller({ONE})))])])))",
            ],
            f"(what: [{CREATURE}], min: N(0), max: N(2))",
        )
    ],
    "Whenever ~ blocks, exchange its power and the power of target creature it's blocking until end of combat.": [
        triggered(
            "Blocks(what: [This])",
            [
                when(
                    f"Exists([This, {CREATURE}])",
                    [
                        'Remember(slot: "its", value: Power(This))',
                        'Remember(slot: "other", value: Power(Target(0)))',
                        lasting("This", 'Base(power: Stored("other"))', until="EndOfCombat"),
                        lasting("Target(0)", 'Base(power: Stored("its"))', until="EndOfCombat"),
                    ],
                )
            ],
            f"(what: [{CREATURE}, BlockedByWhat(This)])",
        )
    ],
    # ---- Pumps and what creatures become ----
    "Turn target creature face down. It's a 2/2 Cyberman artifact creature.": [
        spell([turned_down("Cyberman", "Artifact")], f"(what: [{CREATURE}])")
    ],
    "Whenever ~ attacks or blocks, it gets +X/+X until end of turn, where X is the greatest power and/or toughness among "
    "other creatures you control.": [
        triggered(
            f"AnyOf([{ATTACKS}, Blocks(what: [This])])",
            [
                'Remember(slot: "much", value: Max(['
                + ", ".join(
                    f"Highest({s}, All([{CREATURE}, {MINE}, Other]))"
                    for s in ("Power", "Toughness")
                )
                + "]))",
                lasting("This", boost('Stored("much")', 'Stored("much")')),
            ],
        )
    ],
    "{T}: Until end of turn, target creature has base power 1 or base toughness 1.": [
        activated(
            "Tap",
            [
                'ChooseWord(from: Named(["power", "toughness"]), slot: "which")',
                when(
                    'Chose("which", "power")',
                    [lasting("Target(0)", "Base(power: N(1))")],
                    [lasting("Target(0)", "Base(toughness: N(1))")],
                ),
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "Until end of turn, target creature becomes a green and blue Fractal with base power and toughness each equal to X plus "
    "1.": [
        spell(
            [
                lasting(
                    "Target(0)",
                    "Colors(colors: [Green, Blue])",
                    'Subtypes(types: ["Fractal"])',
                    "Base(power: Sum([X, N(1)]), toughness: Sum([X, N(1)]))",
                )
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "Until end of turn, target nonland permanent loses all abilities and becomes your choice of a blue Frog creature with "
    "base power and toughness 1/1 or a blue Octopus creature with base power and toughness 4/4.": [
        spell(
            [
                'ChooseWord(from: Named(["Frog", "Octopus"]), slot: "which")',
                *(
                    when(
                        f'Chose("which", "{kind}")',
                        [
                            lasting(
                                "Target(0)",
                                "LoseAbilities",
                                "CardTypes(types: [Creature])",
                                f'Subtypes(types: ["{kind}"])',
                                "Colors(colors: [Blue])",
                                f"Base(power: N({n}), toughness: N({n}))",
                            )
                        ],
                    )
                    for kind, n in (("Frog", 1), ("Octopus", 4))
                ),
            ],
            f"(what: [Not({LAND})])",
        )
    ],
    "Until end of turn, target artifact or creature becomes an artifact creature with base power and toughness 4/3. If "
    "this spell's additional cost was paid, it has base power and toughness 1/1 until end of turn instead.": [
        spell(
            [
                lasting(
                    "Target(0)",
                    "CardTypes(types: [Artifact, Creature], keep: true)",
                    "Base(power: If(@evidence, N(1), N(4)), toughness: If(@evidence, N(1), N(3)))",
                )
            ],
            f"(what: [OneOf([{ARTIFACT}, {CREATURE}])])",
        )
    ],
    "Whenever ~ attacks, you may have it get +4/+0 until end of turn. If you do, sacrifice it at the beginning of the next "
    "end step.": [
        triggered(
            ATTACKS,
            [
                "May(then: ["
                + lasting("This", boost("N(4)"))
                + ", "
                + next_end("Sacrifice(who: You, what: [This])")
                + "])"
            ],
        )
    ],
    "Attacking creatures you control get +X/+0 until end of turn, where X is the number of attacking creatures. Sacrifice "
    "those creatures at the beginning of the next end step.": [
        spell(
            [
                f'Note(what: All([{CREATURE}, Attacking, {MINE}]), slot: "all")',
                lasting(ALL, boost(f"Count(All([{CREATURE}, Attacking]))")),
                next_end(f"Sacrifice(who: You, what: [Among({ALL})], count: N(1000))"),
            ]
        )
    ],
    'As long as ~ is enchanted, equipped, and has a counter on it, ~ has "Whenever Kosei deals combat damage to an opponent, you '
    'draw that many cards and Kosei deals that much damage to each other opponent."': [
        'Static(what: [This], only_if: AllOf([Exists([Subtype("Aura"), AttachedTo([This])]), '
        'Exists([Subtype("Equipment"), AttachedTo([This])]), Is(This, [HasCounter(None)])]), does: [Gain(['
        + triggered(
            "Damage(source: [This], to: [Opponent], combat: true)",
            [
                "Draw(who: You, count: TriggeringAmount)",
                f"Damage(to: All([Opponent, Not(Among({HERS}))]), amount: TriggeringAmount)",
            ],
        )
        + "])])"
    ],
    "Each power-up ability of permanents you control can be activated an additional time.": [
        f"MoreActivations(what: [{MINE}], word: PowerUp, n: 1)"
    ],
    # ---- Auras ----
    "Enchanted creature can't attack or block. It loses all abilities and has \"{T}: Remove a task counter from Heliod's Punishment. "
    "Then if it has no task counters on it, destroy Heliod's Punishment.\"": [
        f"Cant(what: Attack(what: [{HOST}]))",
        f"Cant(what: Block(what: [{HOST}]))",
        f"Static(what: [{HOST}], does: [LoseAbilities, Gain(["
        + activated(
            "Tap",
            [
                'RemoveCounters(kind: "task", count: N(1), from: Giver)',
                when('Not(Is(Giver, [HasCounter("task")]))', ["Destroy(Giver)"]),
            ],
        )
        + "])])",
    ],
    "When ~ enters attached to a creature, each other nontoken creature you control becomes a copy of that creature.": [
        triggered(
            ENTERS,
            [
                f"BecomeCopy(what: All([{CREATURE}, Not(Token), {MINE}, Not({HOST})]), "
                "of: Host(This), until: Forever)"
            ],
            more_=f"provided: Is(Host(This), [{CREATURE}]), ",
        )
    ],
    "Nontoken creatures you control enter as a copy of enchanted creature.": [
        f"Replace(would: Enter(what: [{CREATURE}, Not(Token), {MINE}]), "
        "does: [CopyOf(of: Host(This))])"
    ],
    # ---- Entering ----
    "Whenever one or more other creatures you control enter, if ~ is suspected, you may suspect one of the other "
    "creatures. If you do, ~ is no longer suspected.": [
        triggered(
            f"Moves(what: [{CREATURE}, {MINE}, Other], to: Battlefield)",
            [
                "Choose(from: [Among(Triggering), Not(Designated(Suspected))], min: N(0), "
                'slot: "one")',
                when(
                    f"Compare(Count({ONE}), Ge, N(1))",
                    [f"Act(act: Suspect, what: {ONE})", "NoLonger(is: Suspected)"],
                ),
            ],
            more_="together: true, only_if: Is(This, [Designated(Suspected)]), ",
        )
    ],
    "When ~ enters, tap target artifact or creature an opponent controls. If {S} was spent to cast this spell, that "
    "permanent doesn't untap during its controller's next untap step.": [
        triggered(
            ENTERS,
            [
                "Tap(Target(0))",
                when(
                    "Compare(SpentFrom(of: This, from: [Supertype(Snow)]), Ge, N(1))",
                    [
                        "Rules(rules: [Cant(what: UntapInStep([Among(Target(0))]))], "
                        "until: AfterUntap(Controller(Target(0))))"
                    ],
                ),
            ],
            f"(what: [OneOf([{ARTIFACT}, {CREATURE}]), {THEIRS}])",
        )
    ],
    "When ~ enters, tap up to one target creature. If an opponent controls that creature, put a stun counter on it.": [
        triggered(
            ENTERS,
            [
                "Tap(Target(0))",
                when(f"Is(Target(0), [{THEIRS}])", [put("stun", "Target(0)")]),
            ],
            f"(what: [{CREATURE}], min: N(0))",
        )
    ],
    "When ~ enters, it deals damage to any target equal to twice the number of Goblins it devoured.": [
        triggered(
            ENTERS,
            [
                'Damage(to: Target(0), amount: Times(2, Count(Those(Linked("devoured"), '
                '[Subtype("Goblin")]))))'
            ],
            "(what: [AnyTarget])",
        )
    ],
    "When Kiora enters, create a 5/5 red Dragon creature token with flying.": [
        triggered(ENTERS, [f"Create(token: {token(5, 5, 'Red', 'Dragon', 'Keyword(Flying)')})"])
    ],
    # ---- Sacrifices ----
    "{T}, Sacrifice ~ and any number of other non-Eldrazi creatures: Create a 3/2 colorless Eldrazi Horror creature token for "
    "each creature sacrificed this way.": [
        activated(
            f'Tap, Sacrifice(what: [This], slot: "it"), Sacrifice(what: [{CREATURE}, Other, '
            'Not(Subtype("Eldrazi"))], count: OrMore(N(0)), slot: "gone")',
            [
                f'Create(count: Sum([Count(Those({IT}, [{CREATURE}])), Count(Slot("gone"))]), '
                f"token: {token(3, 2, '', 'Eldrazi Horror')})"
            ],
        )
    ],
    "As an additional cost to cast this spell, sacrifice a creature or sacrifice a modified creature.": [
        f"AdditionalCost([OneOf([[Sacrifice(what: [{CREATURE}])], "
        f'[Sacrifice(what: [{CREATURE}, Modified], slot: "modified")]])])'
    ],
    "Destroy target creature or planeswalker. If the modified creature was sacrificed, draw a card.": [
        spell(
            [
                "Destroy(Target(0))",
                when(
                    'Compare(Count(Slot("modified")), Ge, N(1))',
                    ["Draw(who: You)"],
                ),
            ],
            f"(what: [OneOf([{CREATURE}, Type(Planeswalker)])])",
        )
    ],
    "Target player loses 2 life plus 2 life for each Spirit sacrificed this way. You gain that much life.": [
        spell(
            [
                'Remember(slot: "much", value: Sum([N(2), Times(2, @gone)]))',
                'LoseLife(who: Target(0), amount: Stored("much"))',
                'GainLife(who: You, amount: Stored("much"))',
            ],
            "(what: [Player])",
        )
    ],
    "Target creature gets +3/+0 until end of turn. For each Spirit sacrificed this way, that creature gets an additional "
    "+3/+0 until end of turn.": [
        spell(
            [lasting("Target(0)", boost("Sum([N(3), Times(3, @gone)])"))],
            f"(what: [{CREATURE}])",
        )
    ],
}
for _said in [x for x in LINES if "TWIN" in x]:
    _does = LINES.pop(_said)
    LINES |= {_said.replace("TWIN", twin): _does for twin in ("~ Twin", "Stangg Twin")}
#: "Sacrificed this way", of a cost that may be paid.
GONE = 'If(Paid("extra"), Count(Slot("fed")), N(0))'
EVIDENCE = 'Paid("extra")'


@line_rule("|".join(map(re.escape, LINES)))
def whole(p: Parser, m: re.Match[str]) -> list[str]:
    if "equal to X plus 1" in m[0]:
        p.x_said = True
    return [a.replace("@evidence", EVIDENCE).replace("@gone", GONE) for a in LINES[m[0]]]


def name_the_gone(p: Parser, found: list[str]) -> list[str]:
    """What is sacrificed for the optional cost is asked about by the spell."""
    if GONE not in str(found):
        return found
    return [
        re.sub(
            r'^(OptionalCost\(name: "extra", cost: \[Sacrifice\(.+?, count: OrMore\(N\(0\)\))',
            r'\1, slot: "fed"',
            a,
        )
        for a in found
    ]


# Before it is asked whether what is paid is used.
TOGETHER.insert(0, name_the_gone)


@more("filters", r"(.+) with an activated ability that isn't a mana ability")
def not_only_mana(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "HasActivatedAbility(but_mana: true)"]
