"""A fifth part of the whole lines that only one card has each."""

from __future__ import annotations

import re

from ..parse import Parser, Text, line_rule, more, rule
from .choices_lone import when
from .library_leftovers import COLORS, next_end, triggered
from .tail_single import (
    ALL,
    ARTIFACT,
    CREATURE,
    DIES,
    EACH_UPKEEP,
    ENTERS,
    HERS,
    HOST,
    LAND,
    MANY,
    MINE,
    ONE,
    UPKEEP,
    activated,
    lasting,
    mana,
    put,
    spell,
)
from .tail_single_four import AN_OPPONENT, SELF, THEY
from .tail_single_four import token as creature

EITHER = "OneOf([Type(Creature), Type(Planeswalker)])"
SURE = "Rules(rules: [Cant(what: PreventDamage(by: [Among(This)]))])"
WHILE_HERE = "While(Is(This, [In(Battlefield)]))"
ANY_OF_THREE = f"OneOf([{ARTIFACT}, {CREATURE}, {LAND}])"
FROM_THEM = "Named(word: Protection, what: [BelongsTo(Target(0))])"
#: What is in brackets isn't there if it was cast for its cleave cost. [CR 702.148a]
FLARE = f'If(Paid("Cleave"), X, Count(All([{CREATURE}, {MINE}])))'
ADDED = 'Note(what: Each([Slot("lost"), All([ControlledBy(Slot("p")), @])]), slot: "lost")'


def replaced(would: str, does: str, more: str = "") -> str:
    return f"Replace(would: {would}, {more}does: [{does}])"


def gains(word: str, what: str = "This", until: str = "") -> str:
    return lasting(what, f"Gain([Keyword({word})])", until=until)


def one_of(words: list[str], on: str, until: str) -> list[str]:
    """ "+1/+1 counter or it gains [one of these]", chosen as it resolves."""
    names = ", ".join(f'"{w}"' for w in ["+1/+1 counter", *words])
    return [
        f'ChooseWord(from: Named([{names}]), slot: "way")',
        when('Chose("way", "+1/+1 counter")', [put("+1/+1", on)]),
        *(
            when(
                f'Chose("way", "{w}")',
                [gains(w.title().replace(" ", ""), on, until)],
            )
            for w in words
        ),
    ]


def leak(host: str) -> list[str]:
    """Two damage, less what its controller pays: only of this damage is anything prevented."""
    return [
        triggered(
            f"Step(step: Upkeep, whose: Controller({host}))",
            [
                f'MayPay(who: {HERS}, cost: [Mana("{{X}}")], choose_x: true, then: ['
                + when(
                    "Compare(X, Ge, N(1))",
                    [
                        "Rules(rules: [Replace(would: Damage(by: [Among(This)], "
                        f"to: [Among({HERS})]), next: Damage(Min([X, N(2)])), "
                        "does: [Prevent(None)])])"
                    ],
                )
                + "])",
                f"Damage(to: {HERS}, amount: N(2))",
            ],
        )
    ]


LINES: dict[str, list[str]] = {
    # ---- Damage ----
    "Until end of turn, if damage would be dealt to any creature, you may have that damage dealt to you instead.": [
        spell(
            [
                "Rules(rules: ["
                + replaced(f"Damage(to: [{CREATURE}])", "Redirect(You)", "may: true, ")
                + "])"
            ]
        )
    ],
    "If a creature would deal combat damage to you and/or one or more creatures you control, prevent X of that damage, where X is the "
    "number of age counters on ~.": [
        replaced(
            f"Damage(by: [{CREATURE}], to: [OneOf([Among(You), AllOf([{CREATURE}, {MINE}])])], "
            "combat: true, whole: true)",
            'Prevent(Counters("age", This))',
        )
    ],
    "If damage would be dealt to you, put that many delay counters on ~ instead.": [
        replaced(
            "Damage(to: [Among(You)])",
            'Do([PutCounters(kind: "delay", count: TriggeringAmount, on: This)])',
        )
    ],
    "At the beginning of your upkeep, remove all delay counters from ~. For each delay counter removed this way, you lose 1 life unless "
    "you pay {1}{W}.": [
        triggered(
            UPKEEP,
            [
                'Remember(slot: "many", value: Counters("delay", This))',
                'RemoveCounters(kind: "delay", from: This)',
                'Remember(slot: "paid", value: N(0))',
                f"MayPay(cost: [{mana('{1}{W}')}], any_number: true, "
                'max_x: Stored("many"), then: [Remember(slot: "paid", value: X)])',
                'LoseLife(who: You, amount: Sum([Stored("many"), Times(-1, Stored("paid"))]))',
            ],
        )
    ],
    "At the beginning of the upkeep of enchanted creature's controller, that player may pay any amount of mana. ~ deals 2 damage to that "
    "player. Prevent X of that damage, where X is the amount of mana that player paid this way.": leak(
        "Host(This)"
    ),
    "At the beginning of the upkeep of enchanted enchantment's controller, that player may pay any amount of mana. ~ deals 2 damage to "
    "that player. Prevent X of that damage, where X is the amount of mana that player paid this way.": leak(
        "Host(This)"
    ),
    "For each 1 damage that would be dealt to ~, if it has a +1/+1 counter on it, remove a +1/+1 counter from it and prevent that 1 damage.": [
        replaced(
            "Damage(to: [This])",
            "First(["
            'Remember(slot: "many", value: Min([TriggeringAmount, Counters("+1/+1", This)])), '
            'RemoveCounters(kind: "+1/+1", count: Stored("many"), from: This), '
            'Change([Prevent(Stored("many"))])])',
            'only_if: Is(This, [HasCounter("+1/+1")]), ',
        )
    ],
    "If damage would be dealt to ~, instead that damage is dealt, but all other damage already dealt to ~ is healed.": [
        replaced("Damage(to: [This])", "First([Heal(This)])")
    ],
    "When ~ enters, it deals an amount of damage of your choice to you and target creature. The damage can't be prevented.": [
        triggered(
            ENTERS,
            [
                'ChooseNumber(max: N(1000000), slot: "much")',
                SURE,
                'Damage(to: Each([You, Target(0)]), amount: Stored("much"))',
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "~ has echo {X}, where X is your life total.": [
        "Named(word: Echo, cost: [Generic(Life(You))])",
    ],
    'As long as ~ is on the stack, each creature has "{T}: Prevent the next 1 damage that would be dealt to ~ by Torrent of Lava this turn."': [
        f"Static(what: [{CREATURE}, In(Battlefield)], zone: Stack, does: [Gain(["
        + activated(
            "Tap",
            [
                "Rules(rules: [Replace(would: Damage(by: [Among(Giver)], to: [Among(This)]), "
                "next: Damage(N(1)), does: [Prevent(None)])])"
            ],
        )
        + "])])"
    ],
    "{4}, {T}: Roll a six-sided die plus an additional six-sided die for each mana from Treasures spent to activate this ability.": [
        activated(
            f"{mana('{4}')}, Tap",
            [
                f'RollDice(sides: 6, count: Sum([N(1), SpentFrom(of: {SELF}, from: [Subtype("Treasure")])]), '
                'slot: "got")'
            ],
        )
    ],
    "Whenever you roll a 4 or higher, create a 3/3 colorless Robot artifact creature token. If you rolled 6 or higher, instead create that "
    "token and a Treasure token.": [
        triggered(
            "Rolls(who: You)",
            [
                when(
                    "Compare(TriggeringAmount, Ge, N(6))",
                    [
                        f"Create(token: {creature(3, 3, '', 'Robot', types='Artifact, Creature')})",
                        "Create(token: Named(Treasure))",
                    ],
                    [
                        f"Create(token: {creature(3, 3, '', 'Robot', types='Artifact, Creature')})",
                    ],
                )
            ],
            more_="only_if: Compare(TriggeringAmount, Ge, N(4)), ",
        )
    ],
    # ---- Counters and words ----
    "{2}, Discard a card: Put a +1/+1 counter on ~ or ~ gains flying, first strike, or trample.": [
        activated(
            f"{mana('{2}')}, Discard(what: [])",
            one_of(["flying", "first strike", "trample"], "This", "Forever"),
        )
    ],
    "{G}{W}, Discard a card: Put a +1/+1 counter on target creature or that creature gains banding, first strike, or trample.": [
        activated(
            f"{mana('{G}{W}')}, Discard(what: [])",
            one_of(["banding", "first strike", "trample"], "Target(0)", "Forever"),
            f"(what: [{CREATURE}])",
        )
    ],
    "Each non-Human creature you control gets +1/+1 for each of its creature types, to a maximum of 10.": [
        f'Static(what: [{CREATURE}, {MINE}, Not(Subtype("Human"))], does: [Boost(power: @n, '
        "toughness: @n)])".replace("@n", 'Min([N(10), CreatureTypesAmong(Slot("it"))])')
    ],
    "Whenever a creature you control attacks, if it enlisted a creature this combat, the creature that attacked gains double strike until "
    "end of turn. If that creature's power is 4 or greater, draw a card.": [
        triggered(
            f"Attacks(what: [{CREATURE}, {MINE}])",
            [
                gains("DoubleStrike", "Triggering"),
                when("Compare(Power(Triggering), Ge, N(4))", ["Draw(who: You)"]),
            ],
            more_="only_if: Is(Triggering, [Happened(when: Does(act: Enlist), to: Other, "
            "during: Combat)]), ",
        )
    ],
    "Whenever another creature you control dies, put a +1/+1 counter on ~. It gains haste until end of turn if it exploited that creature.": [
        triggered(
            f"Moves(what: [{CREATURE}, {MINE}, Other], from: Battlefield, to: Graveyard)",
            [
                put("+1/+1", "This"),
                when(
                    "Is(Triggering, [Happened(when: Does(act: Exploit, what: [This]), to: Other)])",
                    [gains("Haste")],
                ),
            ],
        )
    ],
    "Pay 2 life, Sacrifice another creature: ~ deals 2 damage to target player and gains indestructible until end of turn.": [
        activated(
            f"Life(N(2)), Sacrifice(what: [{CREATURE}, Other])",
            ["Damage(to: Target(0), amount: N(2))", gains("Indestructible")],
            "(what: [Player])",
        )
    ],
    "Artifacts you control have protection from each mana value among artifacts you control.": [
        f"Static(what: [{ARTIFACT}, {MINE}], only_if: Exists([{ARTIFACT}, {MINE}, "
        f"ManaValue(Eq, N({n}))]), does: [Gain([Named(word: Protection, "
        f"what: [ManaValue(Eq, N({n}))])])])"
        for n in (*range(21), 1000000)
    ],
    "Enchanted creature has protection from each color among permanents you control. This effect doesn't remove ~.": [
        f"Static(what: [{HOST}], only_if: Exists([Color({c}), {MINE}]), does: [Gain(["
        f"Named(word: Protection, what: [Color({c})], spares: [Among(Giver)])])])"
        for c in COLORS
    ],
    "When ~ enters and at the beginning of your first main phase, the next artifact creature spell and the next Spacecraft spell you cast "
    "this turn have undaunted.": [
        triggered(
            f"AnyOf([{ENTERS}, MainPhase(whose: You, nth: 1)])",
            [
                f"NextSpell(what: [{ARTIFACT}, {CREATURE}], does: [Gain([Keyword(Undaunted)])])",
                'NextSpell(what: [Subtype("Spacecraft")], does: [Gain([Keyword(Undaunted)])])',
            ],
        )
    ],
    # ---- Combat ----
    "When ~ dies, you may cast Dinosaur spells this turn as though they had flash, and whenever you cast a Dinosaur spell this turn, it "
    'gains "When ~ enters, you may have it fight another target creature."': [
        triggered(
            DIES,
            [
                "Rules(rules: [AsThoughFlash(of: Spells(cast_by: You, "
                'what: [Subtype("Dinosaur")]))])',
                'Delayed(this_turn: true, always: true, ability: (when: Casts(who: You, what: [Subtype("Dinosaur")]), '
                "body: (effects: ["
                + lasting(
                    "Triggering",
                    "Gain(["
                    + triggered(
                        ENTERS,
                        ["May(then: [Fight(This, Target(0))])"],
                        f"(what: [{CREATURE}, Other])",
                    )
                    + "])",
                    until="Forever",
                )
                + "])))",
            ],
        )
    ],
    "{T}: Non-Wall creatures the active player controls attack this turn if able. At the beginning of the next end step, destroy each of "
    "those creatures that didn't attack this turn. Activate only during an opponent's turn and only before combat.": [
        activated(
            "Tap",
            [
                f'Note(what: All([{CREATURE}, Not(Subtype("Wall")), '
                'ControlledBy(All([ActivePlayer]))]), slot: "all")',
                f"Rules(rules: [Must(what: Attack(what: [Among({ALL})]))])",
                next_end(f"Destroy(Those({ALL}, [Not(Attacked)]))"),
            ],
            more="only_if: AllOf([TurnOf(Opponents), Combat(before: Some(BeginCombat))]), ",
        )
    ],
    "Prevent all combat damage that would be dealt this turn. You may look at each face-down creature that's attacking or blocking.": [
        spell(
            [
                "Rules(rules: [Replace(would: Damage(combat: true), does: [Prevent(None)])])",
                "May(then: [Reveal(what: All([Type(Creature), FaceDown, OneOf([Attacking, Blocking])]), "
                "to: You)])",
            ]
        )
    ],
    "At the beginning of each player's end step, if no creatures attacked this turn, that player sacrifices a creature of their choice that "
    "they controlled since the beginning of the turn.": [
        triggered(
            "Step(step: End, whose: Players)",
            [f"Sacrifice(who: {HERS}, what: [{CREATURE}, Not(NewlyControlled)])"],
            more_="only_if: Not(Happened(when: Attacks(what: []))), ",
        )
    ],
    "Whenever you attack with a creature an opponent owns, you gain 2 life and that player loses 2 life.": [
        triggered(
            f"Attacks(what: [{CREATURE}, {MINE}, OwnedBy(Opponents)])",
            [
                "GainLife(who: You, amount: N(2))",
                "LoseLife(who: Owner(Triggering), amount: N(2))",
            ],
        )
    ],
    "When ~ enters, for each opponent, tap up to one untapped creature you control. When you do, gain control of target creature that player "
    "controls with power less than or equal to the tapped creature's power for as long as you control ~.": [
        triggered(
            ENTERS,
            [
                'ForEach(what: Opponents, slot: "p", do: ['
                f'Choose(from: [{CREATURE}, {MINE}, Untapped], min: N(0), slot: "one"), Tap({ONE}), '
                'ThisWay("tapped"), '
                + when(
                    'Compare(Count(Slot("tapped")), Ge, N(1))',
                    [
                        'Reflexive(body: (targets: [(what: [Type(Creature), ControlledBy(Slot("p")), '
                        f"Power(Le, Power({ONE}))])], effects: ["
                        + lasting(
                            "Target(0)",
                            "Control(You)",
                            until=f"While(Exists([This, {MINE}]))",
                        )
                        + "]))"
                    ],
                )
                + "])"
            ],
        )
    ],
    "Whenever another creature you control enters, target creature an opponent controls can't block this turn. If this is the second time "
    "this ability has resolved this turn, that creature attacks during its controller's next combat phase if able.": [
        triggered(
            f"Moves(what: [{CREATURE}, {MINE}, Other], to: Battlefield)",
            [
                "Rules(rules: [Cant(what: Block(what: [Among(Target(0))]))])",
                when(
                    "Compare(TimesResolved, Eq, N(2))",
                    [
                        "Rules(rules: [Must(what: Attack(what: [Among(Target(0))]))], "
                        "until: NextStepOf(EndCombat, Controller(Target(0))))"
                    ],
                ),
            ],
            f"(what: [{CREATURE}, ControlledBy(Opponents)])",
        )
    ],
    "Put X glyph counters on target creature that target Wall blocked this turn, where X is the power of that blocked creature. The creature "
    'gains "~ doesn\'t untap during your untap step if it has a glyph counter on it" and "At the beginning of your upkeep, remove '
    'a glyph counter from ~."': [
        spell(
            [
                put("glyph", "Target(1)", "Power(Target(1))"),
                lasting(
                    "Target(1)",
                    'Gain([Cant(what: UntapInStep([This]), only_if: Is(This, [HasCounter("glyph")])), '
                    + triggered(UPKEEP, ['RemoveCounters(kind: "glyph", count: N(1), from: This)'])
                    + "])",
                    until="Forever",
                ),
            ],
            f'(what: [Subtype("Wall")]), (what: [{CREATURE}, Happened(when: BecomesBlocked('
            "what: [], by: [Among(Target(0))], each: true))])",
        )
    ],
    "Choose X target attacking creatures. For each of those creatures, its controller may pay {1} or {2}. If that player doesn't, destroy "
    "that creature at end of combat. If that player pays only {1}, prevent all combat damage that would be dealt to and dealt by that "
    "creature this combat.": [
        spell(
            [
                f'ForEach(what: Target(0), slot: "one", do: [MayPay(who: Controller({ONE}), '
                f"cost: [{mana('{2}')}], or_else: [MayPay(who: Controller({ONE}), cost: [{mana('{1}')}], "
                f"then: [Rules(rules: [Replace(would: Damage(by: [Among({ONE})], combat: true), "
                f"does: [Prevent(None)]), Replace(would: Damage(to: [Among({ONE})], combat: true), "
                "does: [Prevent(None)])], until: EndOfCombat)], "
                "or_else: [Delayed(next: true, ability: (when: Step(step: EndCombat, whose: Players), "
                f"body: (effects: [Destroy({ONE})])))])])])"
            ],
            f"(what: [{CREATURE}, Attacking], min: X, max: X)",
        )
    ],
    "X can't be greater than the number of snow lands you control.": [
        f"AdditionalCost([XIs(Le, Count(All([{LAND}, Supertype(Snow), {MINE}])))])"
    ],
    # ---- Spells ----
    "Whenever you cast a noncreature spell that targets only ~, you may choose any number of other creatures that spell could target and pay "
    "{2} for each of those creatures. If you do, for each of those creatures, copy that spell. The copy targets that creature.": [
        triggered(
            f"Casts(who: You, what: [Not({CREATURE}), TargetsOnly([This])])",
            [
                f'Choose(from: [{CREATURE}, Other, CouldTarget(Triggering)], {MANY}, slot: "some")',
                when(
                    'Compare(Count(Slot("some")), Ge, N(1))',
                    [
                        f'MayPay(cost: [Repeat(Count(Slot("some")), [{mana("{2}")}])], '
                        'then: [Copy(what: Triggering, each: Slot("some"))])'
                    ],
                ),
            ],
        )
    ],
    "Whenever a player casts a spell, any other player may pay that spell's mana cost. If a player does, counter the spell.": [
        triggered(
            "Casts(who: Players)",
            [
                f'ForEach(what: All([Player, Not(Among({HERS}))]), slot: "p", do: ['
                + when(
                    'Compare(Count(Slot("did")), Eq, N(0))',
                    [
                        'MayPay(who: Slot("p"), cost: [ManaCostOf(of: Triggering)], '
                        'then: [Note(what: Slot("p"), slot: "did"), Counter(Triggering)])'
                    ],
                )
                + "])"
            ],
        )
    ],
    "When ~ enters, change the target of target spell that targets only a single creature to ~.": [
        triggered(
            ENTERS,
            ["ChangeTargets(what: Target(0), how: All, to: This)"],
            f"(what: [In(Stack), Spell, TargetCount(Eq, 1), TargetsOnly([{CREATURE}])])",
        )
    ],
    "{1}{B}, {T}: Rather than pay the mana cost of the next spell you cast this turn, you may pay life equal to that spell's mana value.": [
        activated(
            f"{mana('{1}{B}')}, Tap",
            [
                'Remember(slot: "many", value: HowOften(when: Casts(who: You)))',
                "Rules(rules: [MayPayFor(who: You, cost: [Life(ManaValue(This))])], "
                'until: While(Compare(HowOften(when: Casts(who: You)), Eq, Stored("many"))))',
            ],
        )
    ],
    "You may cast Aura spells with enchant creature as though they had flash.": [
        "AsThoughFlash(of: Spells(cast_by: You, what: "
        f'[Subtype("Aura"), HasExactly(Enchant([{CREATURE}]))]))'
    ],
    "All instances of color words in the text of spells and permanents are changed to the chosen color word.": [
        f'Static(what: [OneOf([In(Stack), In(Battlefield)])], only_if: Chose("color", "{to}"), does: ['
        + ", ".join(f"Reword(from: Color({c}), to: Color({to}))" for c in COLORS if c != to)
        + "])"
        for to in COLORS
    ],
    "~ deals X damage to target creature or planeswalker and you gain X life. [X is the number of creatures you control.]": [
        spell(
            [f"Damage(to: Target(0), amount: {FLARE})", f"GainLife(who: You, amount: {FLARE})"],
            f"(what: [{EITHER}])",
        )
    ],
    "As ~ enters, choose a color word.": [
        'Replace(would: Enter(), does: [First([ChooseWord(from: Any(Color), slot: "color"), '
        'Link("color")])])'
    ],
    "Overload {X}{X}{R}{R}": ['Named(word: Overload, cost: [Mana("{X}{X}{R}{R}")])'],
    "Cleave {X}{R}{W}": ['Named(word: Cleave, cost: [Mana("{X}{R}{W}")])'],
    "Flashback—{3}{R}, Remove X loyalty counters from among planeswalkers you control. If you cast this spell this way, X can't be 0.": [
        'Named(word: Flashback, cost: [Mana("{3}{R}"), XIs(Ge, N(1)), RemoveCounters(kinds: ["loyalty"], '
        f"count: X, from: [Type(Planeswalker), {MINE}], among: true)])"
    ],
    "~ deals X damage to any target. It deals X plus 1 damage instead if that target is a creature or planeswalker.": [
        spell(
            [f"Damage(to: Target(0), amount: If(Is(Target(0), [{EITHER}]), Sum([X, N(1)]), X))"],
            "(what: [AnyTarget])",
        )
    ],
    # ---- What enters ----
    "Creatures played by your opponents enter tapped.": [
        replaced(f"Enter(what: [{CREATURE}, WasCast(Opponents)])", "Tapped")
    ],
    "If an opponent who controls at least as many lands as you do would put a land onto the battlefield, that player instead puts that land "
    "onto the battlefield then sacrifices a land of their choice.": [
        replaced(
            f"Enter(what: [{LAND}, ControlledBy(All([Opponent, Controls([{LAND}], Ge, "
            f"Count(All([{LAND}, {MINE}])))]))])",
            f"Also([Sacrifice(who: Controller(Triggering), what: [{LAND}])])",
        )
    ],
    "The first time you would create one or more tokens during each of your turns, you may instead choose a creature other than ~ and create "
    "that many tokens that are copies of that creature.": [
        replaced(
            "CreateTokens(who: You)",
            f'First([Choose(from: [{CREATURE}, Other], slot: "one"), '
            f"Change([TokensLike(CopyOf(of: {ONE}))])])",
            "may: true, only_if: AllOf([TurnOf(You), Compare(HowOften(when: "
            f"Moves(what: [Token, {MINE}], to: Battlefield)), Eq, N(0))]), ",
        )
    ],
    "You may have ~ enter as a copy of any artifact or creature on the battlefield, except it isn't legendary. If you do, it enters with "
    "additional counters on it equal to the same number and kinds of counters the copied permanent has on it.": [
        replaced(
            "Enter()",
            f'First([Choose(from: [OneOf([{ARTIFACT}, {CREATURE}])], slot: "one"), '
            f"Change([CopyOf(of: {ONE}, except: [Is([Supertypes(lose: [Legendary])])], "
            f"then: [SameCounters(of: {ONE}, on: This)])])])",
            "may: true, ",
        )
    ],
    "{2}{U}: Tap another target creature and put a stun counter on it. ~ becomes a copy of that creature for as long as that creature remains "
    "tapped. Activate only as a sorcery.": [
        activated(
            mana("{2}{U}"),
            [
                "Tap(Target(0))",
                put("stun", "Target(0)"),
                "BecomeCopy(what: This, of: Target(0), until: While(Is(Target(0), [In(Battlefield), Tapped])))",
            ],
            f"(what: [{CREATURE}, Other])",
            "sorcery_speed: true, ",
        )
    ],
    "When ~ enters, create a 2/2 white Alien creature token. If ~'s emerge cost was paid, instead create X of those tokens, where X is the "
    "sacrificed creature's toughness.": [],
    # ---- Upkeeps and such ----
    "At the beginning of each player's upkeep, that player simultaneously untaps each tapped artifact, creature, and land they control and "
    "taps each untapped artifact, creature, and land they control.": [
        triggered(
            EACH_UPKEEP,
            [
                f'Note(what: All([{ANY_OF_THREE}, Untapped, ControlledBy({HERS})]), slot: "all")',
                f"Untap(All([{ANY_OF_THREE}, Tapped, ControlledBy({HERS})]))",
                f"Tap({ALL})",
            ],
        )
    ],
    "At the beginning of your upkeep, sacrifice two Swamps. If you can't, tap ~, and an opponent may gain control of a creature you control "
    "of their choice for as long as ~ remains on the battlefield.": [
        triggered(
            UPKEEP,
            [
                'Remember(slot: "many", value: Count(All([Subtype("Swamp"), ' + MINE + "])))",
                'Sacrifice(who: You, what: [Subtype("Swamp")], count: N(2))',
                when(
                    'Compare(Stored("many"), Lt, N(2))',
                    [
                        "Tap(This)",
                        AN_OPPONENT,
                        f'Choose(who: {THEY}, from: [{CREATURE}, {MINE}], min: N(0), slot: "one")',
                        lasting(ONE, f"Control({THEY})", until=WHILE_HERE),
                    ],
                ),
            ],
        )
    ],
    "Whenever you lose life, for each 1 life you lost, sacrifice a permanent other than ~ unless you discard a card.": [
        triggered(
            "LosesLife(who: You)",
            [
                'Remember(slot: "many", value: TriggeringAmount)',
                'ChooseNumber(max: Min([Stored("many"), HandSize(You)]), slot: "cards")',
                'Discard(who: You, count: Stored("cards"))',
                'Remember(slot: "rest", value: Sum([Stored("many"), Times(-1, Stored("cards"))]))',
                'Sacrifice(who: You, what: [Other], count: Stored("rest"))',
            ],
        )
    ],
    "Whenever you play a land, if it wasn't the first land you played this turn, ~ deals 1 damage to you.": [
        triggered(
            "PlaysLand(who: You)",
            ["Damage(to: You, amount: N(1))"],
            more_="only_if: Compare(HowOften(when: PlaysLand(who: You), during: Earlier), Ge, N(1)), ",
        )
    ],
    "You may play any number of lands on each of your turns.": ["MoreLands(1000)"],
    "Whenever a creature dies, tap all untapped creatures that share a creature type with it or untap all tapped creatures that share a "
    "creature type with it.": [
        triggered(
            f"Moves(what: [{CREATURE}], from: Battlefield, to: Graveyard)",
            [
                'ChooseWord(from: Named(["tap", "untap"]), slot: "way")',
                when(
                    'Chose("way", "tap")',
                    [f"Tap(All([{CREATURE}, SharesCreatureType(Triggering), Untapped]))"],
                    [f"Untap(All([{CREATURE}, SharesCreatureType(Triggering), Tapped]))"],
                ),
            ],
        )
    ],
    "Until end of turn, whenever a player gains life, that player loses 2 life for each 1 life they gained.": [
        spell(
            [
                "Delayed(this_turn: true, always: true, ability: (when: GainsLife(who: Players), body: (effects: ["
                f"LoseLife(who: {HERS}, amount: Times(2, TriggeringAmount))])))"
            ]
        )
    ],
    "At the beginning of your upkeep, ~'s base power and toughness become equal to the power and toughness of target creature other than ~ "
    "until the end of your next upkeep.": [
        triggered(
            UPKEEP,
            [
                'Remember(slot: "turn", value: TurnNumber)',
                'Remember(slot: "p", value: Power(Target(0)))',
                'Remember(slot: "t", value: Toughness(Target(0)))',
                lasting(
                    "This",
                    'Base(power: Stored("p"), toughness: Stored("t"))',
                    until="While(Not(AllOf([TurnOf(You), After(Upkeep), "
                    'Compare(TurnNumber, Gt, Stored("turn"))])))',
                ),
            ],
            f"(what: [{CREATURE}, Other])",
        )
    ],
    "{4}, Sacrifice another nontoken creature: Return that card to the battlefield under its owner's control at the beginning of the next end "
    "step.": [
        activated(
            f'{mana("{4}")}, Sacrifice(what: [{CREATURE}, Other, Not(Token)], slot: "gone")',
            [next_end('Move(what: Now(Slot("gone")), to: Battlefield)')],
        )
    ],
    "When equipped creature dies, you may have ~ become a 2/1 Construct artifact creature with flying and ward {1}. If you do, it isn't an "
    "Equipment.": [
        triggered(
            f"Moves(what: [{HOST}], from: Battlefield, to: Graveyard)",
            [
                "May(then: ["
                + lasting(
                    "This",
                    "CardTypes(types: [Artifact, Creature])",
                    "LoseSubtypes(Artifact)",
                    'Subtypes(types: ["Construct"])',
                    "Base(power: N(2), toughness: N(1))",
                    f"Gain([Keyword(Flying), Named(word: Ward, cost: [{mana('{1}')}])])",
                    until="Forever",
                )
                + "])"
            ],
        )
    ],
    "{1}{U}: Look at target face-down creature.": [
        activated(
            mana("{1}{U}"),
            ["Reveal(what: Target(0), to: You)"],
            f"(what: [{CREATURE}, FaceDown])",
        )
    ],
    "When ~ enters, attach all Auras enchanting target permanent to another permanent with the same controller.": [
        triggered(
            ENTERS,
            [
                'Choose(from: [ControlledBy(Controller(Target(0))), Not(Among(Target(0)))], slot: "one")',
                f'Attach(what: All([Subtype("Aura"), AttachedTo([Among(Target(0))])]), to: {ONE})',
            ],
            "(what: [])",
        )
    ],
    "When ~ enters, you may destroy target non-Elf creature whose power and toughness aren't equal.": [
        triggered(
            ENTERS,
            ["May(then: [Destroy(Target(0))])"],
            f'(what: [{CREATURE}, Not(Subtype("Elf")), OneOf([TougherThanStrong, '
            'Power(Gt, Toughness(Slot("candidate")))])])',
        )
    ],
    "When ~ enters, if you cast it, target opponent takes an extra turn after this one. Until your next turn, you and planeswalkers you "
    "control gain protection from that player.": [
        triggered(
            ENTERS,
            [
                "ExtraTurn(who: Target(0))",
                "Rules(rules: [PlayersHave(who: You, have: [@])], until: NextTurn(You))".replace(
                    "@", FROM_THEM
                ),
                lasting(
                    f"All([Type(Planeswalker), {MINE}])",
                    f"Gain([{FROM_THEM}])",
                    until="NextTurn(You)",
                ),
            ],
            "(what: [Opponent])",
            more_="only_if: WasCast(You), ",
        )
    ],
    'Equipped creature has "{T}: Put an aim counter on Hankyu" and "{T}, Remove all aim counters from Hankyu: ~ deals damage to any target '
    'equal to the number of aim counters removed this way."': [
        f"Static(what: [{HOST}], does: [Gain(["
        + activated("Tap", [put("aim", "Giver")])
        + ", "
        + activated(
            'Tap, RemoveCounters(kinds: ["aim"], count: X, from: [Among(Giver)])',
            ["Damage(to: Target(0), amount: X)"],
            "(what: [AnyTarget])",
            'x: Counters("aim", Giver), x_as_paid: true, ',
        )
        + "])])"
    ],
    "Starting with you, each player separates all permanents they control into three piles. Then each player chooses one of their piles at "
    "random and sacrifices those permanents.": [
        spell(
            [
                'ForEach(what: Players, slot: "p", do: ['
                f'Choose(who: Slot("p"), from: [ControlledBy(Slot("p"))], {MANY}, slot: "a"), '
                'Choose(who: Slot("p"), from: [ControlledBy(Slot("p")), Not(Among(Slot("a")))], '
                f'{MANY}, slot: "b"), '
                'Note(what: Each([Slot("first"), Slot("a")]), slot: "first"), '
                'Note(what: Each([Slot("second"), Slot("b")]), slot: "second")])',
                'ForEach(what: Players, slot: "p", do: [ChooseNumber(who: Slot("p"), min: 1, max: N(3), '
                'random: true, slot: "n"), '
                + when(
                    'Compare(Stored("n"), Eq, N(1))',
                    [ADDED.replace("@", 'Among(Slot("first"))')],
                )
                + ", "
                + when(
                    'Compare(Stored("n"), Eq, N(2))',
                    [ADDED.replace("@", 'Among(Slot("second"))')],
                )
                + ", "
                + when(
                    'Compare(Stored("n"), Eq, N(3))',
                    [ADDED.replace("@", 'Not(Among(Each([Slot("first"), Slot("second")])))')],
                )
                + "])",
                'Sacrifice(who: Players, what: [Among(Slot("lost"))], count: N(1000))',
            ]
        )
    ],
    # ---- Abilities of others ----
    "As ~ enters, you may choose a nonland permanent.": [
        f"Replace(would: Enter(), does: [First([Choose(from: [Not({LAND})], min: N(0), "
        'slot: "chosen"), Link("chosen")])])'
    ],
    "~ has all activated abilities of the chosen permanent except for loyalty abilities. You may spend mana as though it were mana of any "
    "color to activate those abilities.": [
        'Static(what: [This], does: [GainActivated(Linked("chosen"))])',
        "AnyMana(of: Abilities(of: [This]), colors_only: true)",
    ],
    "Activated abilities of the chosen permanent can't be activated.": [
        'Cant(what: Use(Abilities(of: [Among(Linked("chosen"))])))'
    ],
}


@line_rule("|".join(map(re.escape, LINES)))
def whole(p: Parser, m: re.Match[str]) -> list[str]:
    if re.search(r"\bX\b", m[0]):
        p.x_said = True
    return LINES[m[0]]


# ---- Clauses ----


@rule(
    r"you may have the base power and toughness of each other creature you control become equal to ~'s power until end of turn"
)
def as_strong(t: Text, m: re.Match[str]) -> list[str]:
    return [
        'Remember(slot: "p", value: Power(This))',
        "May(then: ["
        + lasting(
            f"All([{CREATURE}, {MINE}, Other])",
            'Base(power: Stored("p"), toughness: Stored("p"))',
        )
        + "])",
    ]


@rule(
    r"[Tt]he next time one or more enchantment creatures you control enter this turn, each enters with two additional \+1/\+1 counters on it"
)
def next_enchantments(t: Text, m: re.Match[str]) -> list[str]:
    return [
        f"Rules(rules: [Replace(would: Enter(what: [{CREATURE}, Type(Enchantment), {MINE}]), "
        'next: Time, does: [Counters(kind: "+1/+1", count: N(2))])])'
    ]


@more(
    "cost",
    r"Collect evidence X, where X is the total mana value of the permanents this spell targets",
)
def as_much_evidence(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    """The targets have been chosen before costs are determined. [CR 601.2c, 601.2f]"""
    t.cards.x_said = True
    return ["CollectEvidence(ManaValue(TargetsOf(This)))"], "Battlefield"
