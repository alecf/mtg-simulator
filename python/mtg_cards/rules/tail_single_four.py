"""A fourth part of the whole lines that only one card has each."""

from __future__ import annotations

import re

from ..parse import TOGETHER, Parser, Refused, Text, line_rule, more, rule
from .choices_lone import when
from .library_leftovers import COLORS, next_end, triggered
from .tail_single import (
    ALL,
    ARTIFACT,
    CREATURE,
    DIES,
    ENTERS,
    HERS,
    HOST,
    LAND,
    MANY,
    MINE,
    ONE,
    THEIRS,
    UPKEEP,
    activated,
    boost,
    lasting,
    mana,
    put,
    spell,
)
from .tail_single_two import ATTACKS

EACH_UPKEEP_OF = "Step(step: Upkeep, whose: Players)"
#: The player is asked for the slot "they".
AN_OPPONENT = 'Choose(from: [Opponent], slot: "they")'
THEY = 'Slot("they")'
NO_COMBAT_DAMAGE = "Rules(rules: [Cant(what: AssignCombatDamage([Among(@who)]))])"
#: The activated ability that is resolving is the topmost object on the stack. [CR 608.2n]
SELF = "All([In(Stack), Topmost([])])"
FROM_TREASURE = f'Compare(SpentFrom(of: {SELF}, from: [Subtype("Treasure")]), Ge, N(1))'
WHILE_HERE = "While(Is(This, [In(Battlefield)]))"
LAND_TYPES = ("Plains", "Island", "Swamp", "Mountain", "Forest")
OPAL = "only_if: Is(This, [Type(Enchantment)]), "
COMMON_THERE = 'Not(Token), ControlledBy(Linked("player"))'
#: The chosen color is on more of those permanents than any other.
MOST_COMMON = (
    "AllOf(["
    + ", ".join(
        f'AnyOf([Chose("color", "{c}"), Compare(Count(All([Chosen("color"), {COMMON_THERE}])), Gt, '
        f"Count(All([Color({c}), {COMMON_THERE}])))])"
        for c in COLORS
    )
    + "])"
)


def in_graveyard(what: str) -> str:
    """Those that died this way: not what was exiled instead."""
    return f"Those(Now({what}), [In(Graveyard)])"


def halved(who: str) -> str:
    return (
        f"MayPay(who: {who}, cost: [{mana('{2}')}], then: [Damage(to: Target(0), amount: N(2))], "
        "or_else: [Damage(to: Target(0), amount: N(4))])"
    )


def token(p: int, t: int, colors: str, kinds: str, *abilities: str, types: str = "Creature") -> str:
    subtypes = ", ".join(f'"{k}"' for k in kinds.split())
    gives = f", abilities: [{', '.join(abilities)}]" if abilities else ""
    return (
        f"New(colors: [{colors}], types: [{types}], subtypes: [{subtypes}], power: N({p}), "
        f"toughness: N({t}){gives})"
    )


def keeper(cost: str, chosen: str, *does: str) -> str:
    """What the opponent has to be like only as they are chosen."""
    return activated(f"{mana(cost)}, Tap", list(does), f"(what: [Opponent], as_chosen: [{chosen}])")


LINES: dict[str, list[str]] = {
    # ---- Lands ----
    "{2}, {T}: Target snow land is no longer snow.": [
        activated(
            f"{mana('{2}')}, Tap",
            [lasting("Target(0)", "Supertypes(lose: [Snow])", until="Forever")],
            f"(what: [{LAND}, Supertype(Snow)])",
        )
    ],
    "{2}, {T}: Target nonsnow basic land becomes snow.": [
        activated(
            f"{mana('{2}')}, Tap",
            [lasting("Target(0)", "Supertypes(add: [Snow])", until="Forever")],
            f"(what: [{LAND}, Supertype(Basic), Not(Supertype(Snow))])",
        )
    ],
    "{T}, Sacrifice a basic land: Target creature gains landwalk of each of the land types of the sacrificed land until end of "
    "turn.": [
        activated(
            f'Tap, Sacrifice(what: [{LAND}, Supertype(Basic)], slot: "gone")',
            [
                when(
                    f'Is(Slot("gone"), [Subtype("{kind}")])',
                    [lasting("Target(0)", f'Gain([Landwalk([Subtype("{kind}")])])')],
                )
                for kind in LAND_TYPES
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "As long as ~ isn't attacking, its power and toughness are each equal to the number of Forests you control. As long as ~ is "
    "attacking, its power and toughness are each equal to the number of Forests defending player controls.": [
        "Defines([Base(power: @n, toughness: @n)])".replace(
            "@n",
            'If(Is(This, [Attacking]), Count(All([Subtype("Forest"), ControlledBy(Defender)])), '
            f'Count(All([Subtype("Forest"), {MINE}])))',
        )
    ],
    "{T}: Target land becomes a Forest until ~ leaves the battlefield.": [
        activated(
            "Tap",
            [lasting("Target(0)", 'Subtypes(types: ["Forest"])', until=WHILE_HERE)],
            f"(what: [{LAND}])",
        )
    ],
    "Whenever ~ deals combat damage to a player, you may have target land become a Plains until ~ leaves the battlefield.": [
        triggered(
            "Damage(source: [This], to: [Player], combat: true)",
            [
                "May(then: ["
                + lasting("Target(0)", 'Subtypes(types: ["Plains"])', until=WHILE_HERE)
                + "])"
            ],
            f"(what: [{LAND}])",
        )
    ],
    "{T}: Target land becomes a Swamp until its controller's next untap step.": [
        activated(
            "Tap",
            [
                lasting(
                    "Target(0)",
                    'Subtypes(types: ["Swamp"])',
                    until="NextStepOf(Untap, Controller(Target(0)))",
                )
            ],
            f"(what: [{LAND}])",
        )
    ],
    "When enchanted land becomes tapped, destroy it. That land's controller may attach ~ to a land of their choice.": [
        triggered(
            f"Tapped(what: [{HOST}])",
            [
                'Note(what: Controller(Triggering), slot: "they")',
                "Destroy(Triggering)",
                f'Choose(who: {THEY}, from: [{LAND}, HostFor(This)], min: N(0), slot: "one")',
                f"Attach(what: This, to: {ONE})",
            ],
        )
    ],
    "When enchanted land becomes tapped, destroy it and ~ deals 1 damage to that land's controller. That player attaches ~ to a "
    "land of their choice.": [
        triggered(
            f"Tapped(what: [{HOST}])",
            [
                'Note(what: Controller(Triggering), slot: "they")',
                "Destroy(Triggering)",
                f"Damage(to: {THEY}, amount: N(1))",
                f'Choose(who: {THEY}, from: [{LAND}, HostFor(This)], slot: "one")',
                f"Attach(what: This, to: {ONE})",
            ],
        )
    ],
    "At the beginning of each player's end step, tap all untapped Islands that player controls and ~ deals X damage to the player, "
    "where X is the number of Islands tapped this way.": [
        triggered(
            "Step(step: End, whose: Players)",
            [
                f'Tap(All([Subtype("Island"), Untapped, ControlledBy({HERS})]))',
                'ThisWay("tapped")',
                f'Damage(to: {HERS}, amount: Count(Slot("tapped")))',
            ],
        )
    ],
    "When ~ enters, gain control of enchanted land until end of turn.": [
        triggered(ENTERS, [lasting("Host(This)", "Control(You)")])
    ],
    "At the beginning of your upkeep, untap enchanted land. You gain control of that land until end of turn.": [
        triggered(UPKEEP, ["Untap(Host(This))", lasting("Host(This)", "Control(You)")])
    ],
    "Lands can't enter the battlefield.": [f"Cant(what: Enter(what: [{LAND}]))"],
    "At the beginning of each upkeep, any player may sacrifice two lands of their choice or have ~ deal 5 damage to that player. "
    "If a player does either, destroy ~.": [
        triggered(
            EACH_UPKEEP_OF,
            [
                'ForEach(what: Players, slot: "p", do: [MayPay(who: Slot("p"), '
                f"cost: [Sacrifice(what: [{LAND}], count: N(2))], "
                'then: [Note(what: Each([Slot("did"), Slot("p")]), slot: "did")], '
                'or_else: [May(who: Slot("p"), then: [Damage(to: Slot("p"), amount: N(5)), '
                'Note(what: Each([Slot("did"), Slot("p")]), slot: "did")])])])',
                when('Compare(Count(Slot("did")), Ge, N(1))', ["Destroy(This)"]),
            ],
        )
    ],
    "{2}, Remove a +1/+1 counter from ~: Target land becomes a 2/2 creature that's still a land. Put a +1/+1 counter on it.": [
        activated(
            f'{mana("{2}")}, RemoveCounters(kinds: ["+1/+1"])',
            [
                lasting(
                    "Target(0)",
                    "CardTypes(types: [Creature], keep: true)",
                    "Base(power: N(2), toughness: N(2))",
                    until="Forever",
                ),
                put("+1/+1", "Target(0)"),
            ],
            f"(what: [{LAND}])",
        )
    ],
    # ---- Upkeeps ----
    "At the beginning of your upkeep, target opponent gains control of ~ if the number of permanents is even.": [
        triggered(
            UPKEEP,
            [
                when(
                    "Compare(Times(2, Half(of: Count(All([])))), Eq, Count(All([])))",
                    [lasting("This", "Control(Target(0))", until="Forever")],
                )
            ],
            "(what: [Opponent])",
        )
    ],
    "~ can attack as though it had haste unless it entered this turn.": [
        "AsThoughHaste(what: [This, Not(EnteredNow)], to: [Attack])"
    ],
    "At the beginning of your upkeep, put a rust counter on each artifact target opponent controls. Then destroy each artifact with "
    "mana value less than or equal to the number of rust counters on it. Artifacts destroyed this way can't be regenerated.": [
        triggered(
            UPKEEP,
            [
                put("rust", f"All([{ARTIFACT}, ControlledBy(Target(0))])"),
                f'ForEach(what: All([{ARTIFACT}]), slot: "one", do: ['
                + when(
                    f'Compare(ManaValue({ONE}), Le, Counters("rust", {ONE}))',
                    [f'Note(what: Each([Slot("rusty"), {ONE}]), slot: "rusty")'],
                )
                + "])",
                'DestroyForGood(Slot("rusty"))',
            ],
            "(what: [Opponent])",
        )
    ],
    "When ~ leaves the battlefield, remove all rust counters from all permanents.": [
        triggered(
            "Moves(what: [This], from: Battlefield)",
            ['RemoveCounters(kind: "rust", from: All([]))'],
        )
    ],
    "At the beginning of your upkeep, put a wind counter on ~, then sacrifice ~ unless you pay {G} for each wind counter on it. If "
    "you pay, ~ deals damage equal to the number of wind counters on it to each creature and each player.": [
        triggered(
            UPKEEP,
            [
                put("wind", "This"),
                'MayPay(cost: [Repeat(Counters("wind", This), [Mana("{G}")])], then: [Damage('
                f'to: Each([All([{CREATURE}]), Players]), amount: Counters("wind", This))], '
                "or_else: [Sacrifice(who: You, what: [This])])",
            ],
        )
    ],
    "At the beginning of your upkeep, unless you pay {B}{B}{B}, tap ~ and sacrifice a land of an opponent's choice.": [
        triggered(
            UPKEEP,
            [
                f"MayPay(cost: [{mana('{B}{B}{B}')}], or_else: [Tap(This), {AN_OPPONENT}, "
                f'Choose(who: {THEY}, from: [{LAND}, {MINE}], slot: "one"), '
                f"Sacrifice(who: You, what: [Among({ONE})])])"
            ],
        )
    ],
    "At the beginning of your upkeep, you may sacrifice a Forest. If you sacrifice a snow Forest this way, ~ gains trample until end "
    "of turn. If you don't sacrifice a Forest, sacrifice ~ and it deals 7 damage to you.": [
        triggered(
            UPKEEP,
            [
                'MayPay(cost: [Sacrifice(what: [Subtype("Forest")], slot: "gone")], then: ['
                + when(
                    'Is(Slot("gone"), [Supertype(Snow)])',
                    [lasting("This", "Gain([Keyword(Trample)])")],
                )
                + "], or_else: [Sacrifice(who: You, what: [This]), Damage(to: You, amount: N(7))])"
            ],
        )
    ],
    "{T}: ~ deals damage equal to its power to another target creature. That creature deals damage equal to its power to ~.": [
        activated(
            "Tap",
            [
                "Damage(to: Target(0), amount: Power(This))",
                "Damage(source: Target(0), to: This, amount: Power(Target(0)))",
            ],
            f"(what: [{CREATURE}, Other])",
        )
    ],
    "At the beginning of your upkeep, put a +1/+1 counter on ~. Then you may pay {X}, where X is the number of +1/+1 counters on it. "
    "If you don't, tap ~ and it deals X damage to you.": [
        triggered(
            UPKEEP,
            [
                put("+1/+1", "This"),
                'Remember(slot: "many", value: Counters("+1/+1", This))',
                'MayPay(cost: [Generic(Stored("many"))], or_else: [Tap(This), '
                'Damage(to: You, amount: Stored("many"))])',
            ],
        )
    ],
    "At the beginning of your upkeep, put a wage counter on ~. You may pay {2} for each wage counter on it. If you don't, remove all "
    "wage counters from ~ and an opponent gains control of it.": [
        triggered(
            UPKEEP,
            [
                put("wage", "This"),
                'MayPay(cost: [Repeat(Counters("wage", This), [Mana("{2}")])], or_else: ['
                f'RemoveCounters(kind: "wage", from: This), {AN_OPPONENT}, '
                + lasting("This", f"Control({THEY})", until="Forever")
                + "])",
            ],
        )
    ],
    "At the beginning of each player's upkeep, that player may put a +1/+1 counter on target creature of their choice.": [
        triggered(
            EACH_UPKEEP_OF,
            [f"May(who: {HERS}, then: [{put('+1/+1', 'Target(0)')}])"],
            f"(what: [{CREATURE}], by: {HERS})",
        )
    ],
    "At the beginning of your upkeep, put a +1/+0 counter on enchanted creature. If that creature has three or more +1/+0 counters on "
    "it, it deals damage equal to its power to its controller, then destroy that creature and it can't be regenerated.": [
        triggered(
            UPKEEP,
            [
                put("+1/+0", "Host(This)"),
                when(
                    'Compare(Counters("+1/+0", Host(This)), Ge, N(3))',
                    [
                        "Damage(source: Host(This), to: Controller(Host(This)), "
                        "amount: Power(Host(This)))",
                        "DestroyForGood(Host(This))",
                    ],
                ),
            ],
        )
    ],
    "At the beginning of your upkeep, destroy ~ unless you pay {3}{B}{B}{B}. If ~ is destroyed this way, it deals 7 damage to you.": [
        triggered(
            UPKEEP,
            [
                f"MayPay(cost: [{mana('{3}{B}{B}{B}')}], or_else: [Destroy(This), "
                'ThisWay("destroyed"), '
                + when(
                    'Compare(Count(Slot("destroyed")), Ge, N(1))',
                    ["Damage(to: You, amount: N(7))"],
                )
                + "])"
            ],
        )
    ],
    "At the beginning of the upkeep of enchanted creature's controller, that player may pay {3}. If they don't, ~ deals 2 damage to "
    "that player and you tap that creature.": [
        triggered(
            "Step(step: Upkeep, whose: Controller(Host(This)))",
            [
                f"MayPay(who: {HERS}, cost: [{mana('{3}')}], or_else: ["
                f"Damage(to: {HERS}, amount: N(2)), Tap(Host(This))])"
            ],
        )
    ],
    "At the beginning of your upkeep, count the number of permanents you control. Your life total becomes that number.": [
        triggered(UPKEEP, [f"SetLife(who: You, to: Count(All([{MINE}])))"])
    ],
    # ---- Combat ----
    "Whenever ~ becomes blocked by a creature, that creature's controller sacrifices it at end of combat. If the player does, they "
    "create a 0/2 colorless Wall artifact creature token with defender.": [
        triggered(
            f"BecomesBlocked(what: [This], by: [{CREATURE}], each: true)",
            [
                'Note(what: TriggeringOther, slot: "one")',
                "Delayed(ability: (when: Step(step: EndCombat, whose: Players), body: (effects: ["
                f'Note(what: Controller({ONE}), slot: "they"), '
                f'Sacrifice(who: {THEY}, what: [Among({ONE})], slot: "gone"), '
                + when(
                    'Compare(Count(Slot("gone")), Ge, N(1))',
                    [
                        f"Create(who: {THEY}, token: "
                        + token(0, 2, "", "Wall", "Keyword(Defender)", types="Artifact, Creature")
                        + ")"
                    ],
                )
                + "])))",
            ],
        )
    ],
    "Whenever ~ becomes blocked by a nonartifact, non-Dragon creature, that creature gets -X/-0 until end of turn, where X is half the "
    "creature's power, rounded down.": [
        triggered(
            f"BecomesBlocked(what: [This], by: [{CREATURE}, Not({ARTIFACT}), "
            'Not(Subtype("Dragon"))], each: true)',
            [
                lasting(
                    "TriggeringOther",
                    boost("Times(-1, Max([Half(of: Power(TriggeringOther)), N(0)]))"),
                )
            ],
        )
    ],
    "Whenever ~ attacks, if you attacked with exactly one other creature this combat, you may have that creature's base power and "
    "toughness become 4/3 until end of turn.": [
        triggered(
            ATTACKS,
            [
                "May(then: ["
                + lasting(
                    f"All([{CREATURE}, Other, Happened(when: Attacks(what: [{MINE}]), "
                    "during: Combat)])",
                    "Base(power: N(4), toughness: N(3))",
                )
                + "])"
            ],
            more_=f"only_if: Compare(HowMany(when: Attacks(what: [{MINE}, Other]), "
            "during: Combat), Eq, N(1)), ",
        )
    ],
    "Whenever ~ attacks and isn't blocked, you may have defending player activate a mana ability of each land they control and lose all "
    "unspent mana. If you do, ~ assigns no combat damage this turn and at the beginning of your next main phase this turn, you add an "
    "amount of {C} equal to the amount of mana that player lost this way.": [
        triggered(
            "Unblocked(what: [This])",
            [
                f"May(then: [ActivateMana(who: {HERS}, what: [{LAND}]), "
                'Remember(slot: "many", value: Sum(['
                + ", ".join(f"Unspent({c}, {HERS})" for c in (*COLORS, "Colorless"))
                + f"])), TakeMana(from: {HERS}), {NO_COMBAT_DAMAGE.replace('@who', 'This')}, "
                "Delayed(this_turn: true, next: true, ability: (when: AnyOf(["
                "Step(step: PrecombatMain, whose: You), Step(step: PostcombatMain, whose: You)]), "
                "body: (effects: [AddManaOf(choices: These([Colorless]), "
                'count: Stored("many"))])))])',
            ],
        )
    ],
    "{4}, {T}: Whenever target creature deals combat damage to a non-Wall creature this turn, destroy that non-Wall creature. When the "
    "targeted creature leaves the battlefield this turn, sacrifice ~. Activate only before blockers are declared.": [
        activated(
            f"{mana('{4}')}, Tap",
            [
                'Note(what: Target(0), slot: "one")',
                f"Delayed(this_turn: true, ability: (when: Damage(source: [Among({ONE})], "
                f'to: [{CREATURE}, Not(Subtype("Wall"))], combat: true), '
                "body: (effects: [Destroy(TriggeringOther)])))",
                f"Delayed(this_turn: true, ability: (when: Moves(what: [Among({ONE})], "
                "from: Battlefield), body: (effects: [Sacrifice(who: You, what: [This])])))",
            ],
            f"(what: [{CREATURE}])",
            "only_if: Combat(before: Some(DeclareBlockers)), ",
        )
    ],
    "{T}: Target creature you control with toughness 2 or less gets +1/+1 and gains flying until end of turn. When ~ leaves the "
    "battlefield this turn, sacrifice that creature. When the creature leaves the battlefield this turn, sacrifice ~.": [
        activated(
            "Tap",
            [
                lasting("Target(0)", boost("N(1)", "N(1)"), "Gain([Keyword(Flying)])"),
                'Note(what: Target(0), slot: "one")',
                "Delayed(this_turn: true, ability: (when: Moves(what: [This], from: Battlefield), "
                f"body: (effects: [Sacrifice(who: You, what: [Among({ONE})])])))",
                f"Delayed(this_turn: true, ability: (when: Moves(what: [Among({ONE})], "
                "from: Battlefield), body: (effects: [Sacrifice(who: You, what: [This])])))",
            ],
            f"(what: [{CREATURE}, {MINE}, Toughness(Le, N(2))])",
        )
    ],
    "{T}: Until end of turn, target creature can't be blocked by creatures with power 2 or less and/or Walls.": [
        activated(
            "Tap",
            [
                f"Rules(rules: [Cant(what: Block(what: [{CREATURE}, OneOf([Power(Le, N(2)), "
                'Subtype("Wall")])], whom: [Among(Target(0))]))])'
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "When ~ enters, count the number of +1/+1 counters on creatures you control. Creatures your opponents control with power less than "
    "or equal to that number can't block this turn.": [
        triggered(
            ENTERS,
            [
                f'Remember(slot: "many", value: Counters("+1/+1", All([{CREATURE}, {MINE}])))',
                f"Rules(rules: [Cant(what: Block(what: [{CREATURE}, {THEIRS}, "
                'Power(Le, Stored("many"))]))])',
            ],
        )
    ],
    "Gain control of target nonartifact, nonblack creature that attacked you this turn and put a -1/-0 counter on it.": [
        spell(
            [lasting("Target(0)", "Control(You)", until="Forever"), put("-1/-0", "Target(0)")],
            f"(what: [{CREATURE}, Not({ARTIFACT}), Not(Color(Black)), "
            "Happened(when: Attacks(what: [], whom: [Among(You)]))])",
        )
    ],
    "Target creature you don't control gets -2/-0 until end of turn and attacks this turn if able.": [
        spell(
            [
                lasting("Target(0)", boost("N(-2)")),
                "Rules(rules: [Must(what: Attack(what: [Among(Target(0))]))])",
            ],
            f"(what: [{CREATURE}, Not({MINE})])",
        )
    ],
    "Tap all creatures blocking target attacking creature. Prevent all combat damage that would be dealt this turn by that creature and "
    "each creature blocking it.": [
        spell(
            [
                f"Tap(All([{CREATURE}, BlockingWhat(Target(0))]))",
                f"Note(what: Each([Target(0), All([{CREATURE}, BlockingWhat(Target(0))])]), "
                'slot: "all")',
                f"Rules(rules: [Replace(would: Damage(by: [Among({ALL})], combat: true), "
                "does: [Prevent(None)])])",
            ],
            f"(what: [{CREATURE}, Attacking])",
        )
    ],
    "Whenever enchanted creature attacks and isn't blocked, its controller may have it deal damage equal to its power plus 2 to another "
    "target creature. If that player does, the attacking creature assigns no combat damage this turn.": [
        triggered(
            f"Unblocked(what: [{HOST}])",
            [
                "May(who: Controller(Triggering), then: [Damage(source: Triggering, "
                "to: Target(0), amount: Sum([Power(Triggering), N(2)])), "
                f"{NO_COMBAT_DAMAGE.replace('@who', 'Triggering')}])"
            ],
            f"(what: [{CREATURE}, Not(Among(Triggering))])",
        )
    ],
    "Target creature gains first strike until end of turn. If it doesn't have rampage, that creature gains rampage 2 until end of turn.": [
        spell(
            [
                lasting("Target(0)", "Gain([Keyword(FirstStrike)])"),
                when(
                    "Not(Is(Target(0), [Has(Rampage)]))",
                    [lasting("Target(0)", "Gain([Named(word: Rampage, n: N(2))])")],
                ),
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "{1}: ~'s power becomes the toughness of target creature blocking or being blocked by ~ minus 1 until end of turn, and its toughness "
    "becomes 1 plus the power of that creature until end of turn.": [
        activated(
            mana("{1}"),
            [
                lasting(
                    "This",
                    "Base(power: Sum([Toughness(Target(0)), N(-1)]), "
                    "toughness: Sum([N(1), Power(Target(0))]))",
                )
            ],
            f"(what: [{CREATURE}, OneOf([BlockingWhat(This), BlockedByWhat(This)])])",
        )
    ],
    "During target player's next turn, creatures that player controls attack you if able.": [
        spell(
            [
                f"Rules(rules: [Must(what: Attack(what: [{CREATURE}, ControlledBy(Target(0))], "
                "whom: You))], until: DuringNextTurn(Target(0)))"
            ],
            "(what: [Player])",
        )
    ],
    "{U}{U}: For each attacking creature without flying, its controller may pay {1}. If that player doesn't, creatures you control "
    "blocking that creature gain first strike until end of turn.": [
        activated(
            mana("{U}{U}"),
            [
                f'ForEach(what: All([{CREATURE}, Attacking, Not(Has(Flying))]), slot: "one", '
                f"do: [MayPay(who: Controller({ONE}), cost: [{mana('{1}')}], or_else: ["
                + lasting(
                    f"All([{CREATURE}, {MINE}, BlockingWhat({ONE})])",
                    "Gain([Keyword(FirstStrike)])",
                )
                + "])])"
            ],
        )
    ],
    # ---- Pumps ----
    "{1}, Remove X ki counters from ~: For each counter removed, ~ gets +2/+0 until end of turn.": [
        activated(
            f'{mana("{1}")}, RemoveCounters(kinds: ["ki"], count: X)',
            [lasting("This", boost("Times(2, X)"))],
        )
    ],
    "Tap an untapped red creature you control other than ~: ~ gets +X/+0 until end of turn, where X is the power of the creature "
    "tapped this way.": [
        activated(
            f'TapUntapped(what: [{CREATURE}, Color(Red), Other], slot: "tapped")',
            [lasting("This", boost('Power(Slot("tapped"))'))],
        )
    ],
    "Tap an untapped creature you control: ~ gets +X/+0 until end of turn, where X is the power of the creature tapped this way.": [
        activated(
            f'TapUntapped(what: [{CREATURE}], slot: "tapped")',
            [lasting("This", boost('Power(Slot("tapped"))'))],
        )
    ],
    "Tap enchanted creature: Target creature other than the creature tapped this way gets +2/+1 until end of turn. Activate only if "
    "enchanted creature is untapped.": [
        activated(
            f'TapUntapped(what: [{HOST}], slot: "tapped")',
            [lasting("Target(0)", boost("N(2)", "N(1)"))],
            f"(what: [{CREATURE}, Not({HOST})])",
        )
    ],
    "{2}{B}: Target creature gets +2/+0 until end of turn. If mana from a Treasure was spent to activate this ability, that creature "
    "also gains deathtouch until end of turn.": [
        activated(
            mana("{2}{B}"),
            [
                lasting("Target(0)", boost("N(2)")),
                when(FROM_TREASURE, [lasting("Target(0)", "Gain([Keyword(Deathtouch)])")]),
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "{R}{G}: ~ gets +1/+1 until end of turn. If mana from a Treasure was spent to activate this ability, put a +1/+1 counter on ~ "
    "instead.": [
        activated(
            mana("{R}{G}"),
            [
                when(
                    FROM_TREASURE,
                    [put("+1/+1", "This")],
                    [lasting("This", boost("N(1)", "N(1)"))],
                )
            ],
        )
    ],
    "{3}: ~ gets +1/+1 until end of turn. If exactly three colors of mana were spent to activate this ability, put a +1/+1 counter on "
    "it instead.": [
        activated(
            mana("{3}"),
            [
                when(
                    f"Compare(ColorsSpentOn({SELF}), Eq, N(3))",
                    [put("+1/+1", "This")],
                    [lasting("This", boost("N(1)", "N(1)"))],
                )
            ],
        )
    ],
    "Target creature gets +2/+2 until end of turn. If it's paired with a creature, that creature also gets +2/+2 until end of turn.": [
        spell(
            [lasting("Each([Target(0), PairedWith(Target(0))])", boost("N(2)", "N(2)"))],
            f"(what: [{CREATURE}])",
        )
    ],
    "Creatures target player controls get -1/-1 until end of turn. If this spell was kicked, those creatures get -2/-2 until end of turn "
    "instead.": [
        spell(
            [
                when(
                    'Paid("Kicker")',
                    [
                        lasting(
                            f"All([{CREATURE}, ControlledBy(Target(0))])", boost("N(-2)", "N(-2)")
                        )
                    ],
                    [
                        lasting(
                            f"All([{CREATURE}, ControlledBy(Target(0))])", boost("N(-1)", "N(-1)")
                        )
                    ],
                )
            ],
            "(what: [Player])",
        )
    ],
    "{2}{R}: Another target creature with an art sticker on it gets +2/+0 and gains menace until end of turn.": [
        activated(
            mana("{2}{R}"),
            [lasting("Target(0)", boost("N(2)"), "Gain([Keyword(Menace)])")],
            f"(what: [{CREATURE}, Other, Stickered(Some(Art))])",
        )
    ],
    # ---- Damage and destruction ----
    "Destroy target creature. If a white creature dies this way, ~ deals damage to that creature's controller equal to the creature's "
    "power.": [
        spell(
            [
                "Destroy(Target(0))",
                when(
                    "AllOf([Is(Now(Target(0)), [In(Graveyard)]), Is(Target(0), [Color(White)])])",
                    ["Damage(to: Controller(Target(0)), amount: Power(Target(0)))"],
                ),
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "Destroy all nonblack creatures. ~ deals X plus 3 damage to you, where X is the number of creatures that died this way.": [
        spell(
            [
                f"Destroy(All([{CREATURE}, Not(Color(Black))]))",
                'ThisWay("destroyed")',
                f"Damage(to: You, amount: Sum([Count({in_graveyard('Slot("destroyed")')}), N(3)]))",
            ]
        )
    ],
    "Destroy all green creatures or all white creatures. They can't be regenerated. You lose 2 life for each creature that died this "
    "way.": [
        spell(
            [
                'ChooseWord(from: These([Color(Green), Color(White)]), slot: "which")',
                f'DestroyForGood(All([{CREATURE}, Chosen("which")]))',
                'ThisWay("destroyed")',
                f"LoseLife(who: You, amount: Times(2, Count({in_graveyard('Slot("destroyed")')})))",
            ]
        )
    ],
    "Destroy two target nonblack creatures unless either one is a color the other isn't. They can't be regenerated.": [
        spell(
            [
                when(
                    "AllOf(["
                    + ", ".join(
                        f"Not(Compare(Count(Those(TargetsOf(This), [Color({c})])), Eq, N(1)))"
                        for c in COLORS
                    )
                    + "])",
                    ["DestroyForGood(Target(0))"],
                )
            ],
            f"(what: [{CREATURE}, Not(Color(Black))], min: N(2), max: N(2))",
        )
    ],
    "~ deals 4 damage to any target unless that permanent's controller or that player pays {2}. If they do, ~ deals 2 damage to the "
    "permanent or player.": [
        spell(
            [
                when(
                    "Is(Target(0), [Player])",
                    [halved("Target(0)")],
                    [halved("Controller(Target(0))")],
                )
            ],
            "(what: [AnyTarget])",
        )
    ],
    "{1}: Any player may pay {1}. If no one does, the next time a source of your choice would deal damage to you this turn, prevent that "
    "damage.": [
        activated(
            mana("{1}"),
            [
                'ForEach(what: Players, slot: "p", do: ['
                + when(
                    'Compare(Count(Slot("paid")), Eq, N(0))',
                    [
                        f'MayPay(who: Slot("p"), cost: [{mana("{1}")}], '
                        'then: [Note(what: Slot("p"), slot: "paid")])'
                    ],
                )
                + "])",
                when(
                    'Compare(Count(Slot("paid")), Eq, N(0))',
                    [
                        'ChooseSource(slot: "source")',
                        'Rules(rules: [Replace(would: Damage(by: [Among(Slot("source"))], '
                        "to: [Among(You)]), next: Time, does: [Prevent(None)])])",
                    ],
                ),
            ],
        )
    ],
    "When ~ enters, target creature an opponent controls gets -2/-2 until end of turn if that opponent controls no other creatures.": [
        triggered(
            ENTERS,
            [
                when(
                    f"Not(Exists([{CREATURE}, ControlledBy(Controller(Target(0))), "
                    "Not(Among(Target(0)))]))",
                    [lasting("Target(0)", boost("N(-2)", "N(-2)"))],
                )
            ],
            f"(what: [{CREATURE}, {THEIRS}])",
        )
    ],
    "{2}{R}: ~ deals 1 damage to target creature token, player, or planeswalker.": [
        activated(
            mana("{2}{R}"),
            ["Damage(to: Target(0), amount: N(1))"],
            f"(what: [OneOf([AllOf([{CREATURE}, Token]), Player, Type(Planeswalker)])])",
        )
    ],
    "Destroy target nonblack creature that entered since your last turn ended.": [
        spell(
            ["Destroy(Target(0))"],
            f"(what: [{CREATURE}, Not(Color(Black)), Happened(when: Moves(what: [], "
            "to: Battlefield), during: SinceYourLastTurn)])",
        )
    ],
    "When ~ dies, distribute three -1/-1 counters among one, two, or three target creatures. For each -1/-1 counter you put on a creature "
    "this way, remove a -1/-1 counter from that creature at the beginning of the next end step.": [
        triggered(
            DIES,
            [
                'ForEach(what: Target(0), slot: "one", do: [PutCounters(kind: "-1/-1", '
                f'count: Divided, on: {ONE}, slot: "many"), '
                + next_end(f'RemoveCounters(kind: "-1/-1", count: Stored("many"), from: {ONE})')
                + "])"
            ],
            f"(what: [{CREATURE}], min: N(1), max: N(3), divide: N(3))",
        )
    ],
    "When ~ dies, the base power and toughness of each creature that dealt damage to it this turn become 0/2.": [
        triggered(
            DIES,
            [
                lasting(
                    f"All([{CREATURE}, Happened(when: Damage(source: [{CREATURE}], "
                    "to: [Among(Triggering)]))])",
                    "Base(power: N(0), toughness: N(2))",
                    until="Forever",
                )
            ],
        )
    ],
    "When ~ dies, you may pay {1}{U}. If you do, for each creature that dealt damage to ~ this turn, destroy that creature unless its "
    "controller pays 2 life. A creature destroyed this way can't be regenerated.": [
        triggered(
            DIES,
            [
                f"MayPay(cost: [{mana('{1}{U}')}], then: [ForEach(what: All([{CREATURE}, "
                f"Happened(when: Damage(source: [{CREATURE}], to: [Among(Triggering)]))]), "
                f'slot: "one", do: [MayPay(who: Controller({ONE}), cost: [Life(N(2))], '
                f"or_else: [DestroyForGood({ONE})])])])"
            ],
        )
    ],
    "When ~ enters, you may pay {U}. If you don't, destroy target Knight and it can't be regenerated.": [
        triggered(
            ENTERS,
            [f"MayPay(cost: [{mana('{U}')}], or_else: [DestroyForGood(Target(0))])"],
            '(what: [Subtype("Knight")])',
        )
    ],
    # ---- The stack ----
    "You may change any targets of target Arcane spell.": [
        spell(
            ["ChangeTargets(what: Target(0), how: New)"],
            '(what: [In(Stack), Spell, Subtype("Arcane")])',
        )
    ],
    # ---- What becomes what ----
    "When an opponent casts a creature spell, if ~ is an enchantment, ~ becomes a 4/4 Giant creature with protection from each of that "
    "spell's colors.": [
        triggered(
            f"Casts(who: Opponents, what: [{CREATURE}])",
            [
                lasting(
                    "This",
                    "CardTypes(types: [Creature])",
                    'Subtypes(types: ["Giant"])',
                    "Base(power: N(4), toughness: N(4))",
                    until="Forever",
                ),
                *(
                    when(
                        f"Is(Triggering, [Color({c})])",
                        [
                            lasting(
                                "This",
                                f"Gain([Named(word: Protection, what: [Color({c})])])",
                                until="Forever",
                            )
                        ],
                    )
                    for c in COLORS
                ),
            ],
            more_=OPAL,
        )
    ],
    "When an opponent casts a spell, if ~ is an enchantment, ~ becomes an Illusion creature with power and toughness each equal to that "
    "spell's mana value.": [
        triggered(
            "Casts(who: Opponents)",
            [
                lasting(
                    "This",
                    "CardTypes(types: [Creature])",
                    'Subtypes(types: ["Illusion"])',
                    "Base(power: ManaValue(Triggering), toughness: ManaValue(Triggering))",
                    until="Forever",
                )
            ],
            more_=OPAL,
        )
    ],
    "As ~ enters, sacrifice any number of creatures. ~'s power becomes the total power of those creatures and its toughness becomes their "
    "total toughness.": [
        f'Replace(would: Enter(), does: [First([Choose(from: [{CREATURE}, {MINE}], {MANY}, slot: "all"), '
        f'Remember(slot: "power", value: Power({ALL})), '
        f'Remember(slot: "toughness", value: Toughness({ALL})), '
        f'Remember(slot: "many", value: Count({ALL})), '
        f'Sacrifice(who: You, what: [Among({ALL})], count: Stored("many")), '
        'Change([Being([Base(power: Stored("power"), toughness: Stored("toughness"))])])])])'
    ],
    "As long as an opponent controls a creature with flying not named ~, ~ has flying. The same is true for first strike, trample, and "
    "protection from any color.": [
        f"Static(what: [This], does: [GainLike(words: [Flying, FirstStrike, Trample], "
        f'from: All([{CREATURE}, {THEIRS}, Not(Named("Escaped Shapeshifter"))]))])',
        *(
            f"Static(what: [This], only_if: Exists([{CREATURE}, {THEIRS}, "
            f'Not(Named("Escaped Shapeshifter")), HasExactly({shield})]), '
            f"does: [Gain([{shield}])])"
            for shield in (f"Named(word: Protection, what: [Color({c})])" for c in COLORS)
        ),
    ],
    # ---- Text ----
    "{T}: Change the text of target white enchantment you control that doesn't have cumulative upkeep by replacing all instances of one "
    'color word with another. That enchantment gains "Cumulative upkeep {1}."': [
        activated(
            "Tap",
            [
                "ChangeText(what: Target(0), kinds: [Color], until: Forever)",
                lasting(
                    "Target(0)",
                    f"Gain([Named(word: CumulativeUpkeep, cost: [{mana('{1}')}])])",
                    until="Forever",
                ),
            ],
            f"(what: [Type(Enchantment), Color(White), {MINE}, Not(Has(CumulativeUpkeep))])",
        )
    ],
    # ---- Players ----
    "Cast this spell only if you control fewer creatures than each opponent.": [
        f"CastOnlyIf(Not(Exists([Opponent, Controls([{CREATURE}], Le, "
        f"Count(All([{CREATURE}, {MINE}])))])))"
    ],
    "If you've been dealt damage by two or more creatures this turn, you may pay {R} rather than pay this spell's mana cost.": [
        f"AlternativeCost(cost: [{mana('{R}')}], only_if: Compare(HowMany(when: Damage("
        f"source: [{CREATURE}], to: [Among(You)])), Ge, N(2)))"
    ],
    "{U}, Sacrifice ~: Untap all creatures of the creature type of your choice.": [
        activated(
            f"{mana('{U}')}, Sacrifice(what: [This])",
            [
                'ChooseWord(from: Any(CreatureType), slot: "type")',
                f'Untap(All([{CREATURE}, Chosen("type")]))',
            ],
        )
    ],
    "{G}: Until end of turn, ~ can be the target of spells and abilities controlled by target player as though it didn't have shroud.": [
        activated(
            mana("{G}"),
            ["Rules(who: Target(0), rules: [TargetAsThough(what: [This], lacks: Shroud)])"],
            "(what: [Player])",
        )
    ],
    '{2}{G}: ~ deals 1 damage to target creature. Create a 1/1 green Splinter creature token. It has flying and "Cumulative upkeep {G}." '
    "When it leaves the battlefield, it deals 1 damage to you and each creature you control.": [
        activated(
            mana("{2}{G}"),
            [
                "Damage(to: Target(0), amount: N(1))",
                "Create(token: "
                + token(
                    1,
                    1,
                    "Green",
                    "Splinter",
                    "Keyword(Flying)",
                    'Named(word: CumulativeUpkeep, cost: [Mana("{G}")])',
                )
                + ', slot: "one")',
                f"Delayed(ability: (when: Moves(what: [Among({ONE})], from: Battlefield), "
                f"body: (effects: [Damage(source: {ONE}, to: Each([You, All([{CREATURE}, "
                f"{MINE}])]), amount: N(1))])))",
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "Untap target creature and gain control of it until end of turn. That creature gains haste until end of turn. If {W} was spent to "
    'cast this spell, the creature gains "Whenever ~ deals combat damage, you gain that much life" until end of turn.': [
        spell(
            [
                "Untap(Target(0))",
                lasting("Target(0)", "Control(You)"),
                lasting("Target(0)", "Gain([Keyword(Haste)])"),
                when(
                    "Compare(ManaSpent(White), Ge, N(1))",
                    [
                        lasting(
                            "Target(0)",
                            "Gain(["
                            + triggered(
                                "Damage(source: [This], combat: true)",
                                ["GainLife(who: You, amount: TriggeringAmount)"],
                                more_="together: true, to_all: true, ",
                            )
                            + "])",
                        )
                    ],
                ),
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "{G}, {T}: Choose target opponent who controls more creatures than you do as you activate this ability. Create a 2/2 green Beast "
    "creature token.": [
        keeper(
            "{G}",
            f"Controls([{CREATURE}], Gt, Count(All([{CREATURE}, {MINE}])))",
            f"Create(token: {token(2, 2, 'Green', 'Beast')})",
        )
    ],
    "{R}, {T}: Choose target opponent who has more life than you do as you activate this ability. ~ deals 2 damage to that player.": [
        keeper("{R}", "Life(Gt, Life(You))", "Damage(to: Target(0), amount: N(2))")
    ],
    "{W}, {T}: Choose target opponent who has more life than you do as you activate this ability. You gain 3 life.": [
        keeper("{W}", "Life(Gt, Life(You))", "GainLife(who: You, amount: N(3))")
    ],
    "{U}, {T}: Choose target opponent who has at least two more cards in hand than you do as you activate this ability. Draw a card.": [
        keeper("{U}", "HasCards(Hand, Ge, Sum([HandSize(You), N(2)]))", "Draw(who: You)")
    ],
    "As ~ enters, choose a color and an opponent.": [
        'Replace(would: Enter(), does: [First([ChooseWord(from: Any(Color), slot: "color"), '
        'Choose(from: [Opponent], slot: "player"), Link("color"), Link("player")])])'
    ],
    "White creatures get +1/+1 as long as the chosen color is the most common color among nontoken permanents the chosen player controls but "
    "isn't tied for most common.": [
        f"Static(what: [{CREATURE}, Color(White)], only_if: {MOST_COMMON}, "
        f"does: [{boost('N(1)', 'N(1)')}])"
    ],
    "When the chosen color isn't the most common color among nontoken permanents the chosen player controls or is tied for most common, "
    "sacrifice ~.": [
        triggered(f"State(Not({MOST_COMMON}))", ["Sacrifice(who: You, what: [This])"])
    ],
    "If a permanent with a wind counter on it would untap during its controller's untap step, remove all wind counters from it instead.": [
        'Replace(would: Untap(what: [HasCounter("wind")]), only_if: AllOf([During(Untap), '
        "TurnOf(Controller(Triggering))]), "
        'does: [Do([RemoveCounters(kind: "wind", from: Triggering)])])'
    ],
    "You gain 3 life plus an additional 3 life for each additional {1}{G} you paid.": [
        spell(['GainLife(who: You, amount: Sum([N(3), Times(3, TimesPaid("extra"))]))'])
    ],
    "Destroy target artifact. For each additional {1}{R} you paid, destroy another target artifact. For each additional {1}{G} you paid, "
    "destroy another target artifact, and you gain 1 life.": [
        spell(
            ["Destroy(Target(0))", "GainLife(who: You, amount: TimesPaidGreen)"],
            f"(what: [{ARTIFACT}], min: @paid, max: @paid)".replace(
                "@paid", 'Sum([N(1), TimesPaid("extra"), TimesPaidGreen])'
            ),
        )
    ],
    "Prevent all combat damage that would be dealt this turn. If this spell's additional cost was paid, this effect doesn't affect combat "
    "damage that would be dealt by red creatures.": [
        spell(
            [
                when(
                    'Paid("extra")',
                    [
                        "Rules(rules: [Replace(would: Damage(by: [Not(AllOf([Color(Red), "
                        f"{CREATURE}]))], combat: true), does: [Prevent(None)])])"
                    ],
                    ["Rules(rules: [Replace(would: Damage(combat: true), does: [Prevent(None)])])"],
                )
            ]
        )
    ],
}


@line_rule("|".join(map(re.escape, LINES)))
def whole(p: Parser, m: re.Match[str]) -> list[str]:
    if re.search(r"\bX\b", m[0]):
        p.x_said = True
    return LINES[m[0]]


# ---- Clauses ----


@rule(r"[Uu]nattach enchanted Equipment")
def unattach_it(t: Text, m: re.Match[str]) -> list[str]:
    return ["Unattach(Host(This))"]


@more("event", r"an Aura becomes attached to ~")
def enchanted(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    return 'Attached(what: [Subtype("Aura")], to: [This])'


@more("event", r"you cast a spell using teamwork")
def as_a_team(t: Text, m: re.Match[str]) -> str:
    t.it = "Triggering"
    return 'Casts(who: You, what: [PaidFor("Teamwork")])'


@rule(r"tap that creature and it doesn't untap during its controller's next untap step")
def held(t: Text, m: re.Match[str]) -> list[str]:
    """In a paragraph of its own: the one target that the spell has."""
    if t.targets != [f"what: [{CREATURE}]"] and t.targets != [f"(what: [{CREATURE}])"]:
        raise Refused(f"{m[0]}: {t.targets}")
    return [
        "Tap(Target(0))",
        "Rules(rules: [Cant(what: UntapInStep([Among(Target(0))]))], "
        "until: AfterUntap(Controller(Target(0))))",
    ]


# ---- More mana for a spell ----

AGAIN = "XIs(Ge, N(-1))"


@more("cost", r"Pay ((?:\{[^{}X]+\})+)( any number of times)?")
def pay_more(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return [f'Mana("{m[1]}")', *([AGAIN] if m[2] else [])], "Battlefield"


@more("cost", r"Pay \{1\}\{R\} and/or \{1\}\{G\} any number of times")
def pay_either(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    return ['Mana("{1}{R}")', AGAIN, 'Mana("{1}{G}")', AGAIN], "Battlefield"


def as_often(p: Parser, found: list[str]) -> list[str]:
    """Any number of times, and one or two such costs."""
    out: list[str] = []
    for a in found:
        a = a.replace("TimesPaidGreen", 'TimesPaid("green")')
        costs = re.findall(rf'(Mana\("[^"]+"\)), {re.escape(AGAIN)}', a)
        if a.startswith('OptionalCost(name: "extra"') and costs:
            for name, cost in zip(("extra", "green"), costs, strict=False):
                out.append(f'OptionalCost(name: "{name}", cost: [{cost}], repeat: true)')
        else:
            out.append(a)
    return out


TOGETHER.insert(0, as_often)
