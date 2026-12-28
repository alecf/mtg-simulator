"""A third part of the whole lines that only one card has each."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, rule
from .choices_lone import when
from .library_leftovers import COLORS, COMMON, next_end, triggered
from .tail_single import (
    ALL,
    ARTIFACT,
    CREATURE,
    DIES,
    EACH_UPKEEP,
    ENTERS,
    HERS,
    HOST,
    IT,
    LAND,
    MANY,
    MINE,
    MY_END,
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
from .tail_single_two import ATTACKS, SPELLS, TREASURE

COMBAT_DAMAGE = "Damage(source: [Type(Creature)], to: [Player], combat: true)"
CONTESTED = f'{LAND}, HasCounter("contested"), ControlledBy({HERS})'
HASTE = "Gain([Keyword(Haste)])"
#: "Each ability only once."
FOUND = (
    "Has(Flying)",
    "Has(FirstStrike)",
    "Has(DoubleStrike)",
    "Has(Deathtouch)",
    "Has(Haste)",
    "OneOf([Has(Hexproof), Has(HexproofFrom)])",
    "Has(Indestructible)",
    "Has(Lifelink)",
    "Has(Menace)",
    "Has(Reach)",
    "Has(Trample)",
    "Has(Vigilance)",
)
LAND_COLORS = tuple(zip(COLORS, ("Plains", "Island", "Swamp", "Mountain", "Forest"), strict=True))
#: The only shield that both cats have.
SHIELD = "Replace(would: Damage(to: [This]), does: [Prevent(None)])"
#: A Musician's song, which a creature has only once.
SONG = triggered(
    UPKEEP,
    ['MayPay(cost: [Generic(Counters("music", This))], or_else: [Destroy(This)])'],
)
#: The spell's only target is this, and gets to be another creature.
MEDDLE = (
    "ChangeTargets(what: Target(0), how: All, "
    f"to: All([{CREATURE}, Not(Among(TargetsOf(Target(0))))]))"
)
SPELL_TARGET = "(what: [In(Stack), Spell])"


def color(c: str) -> str:
    return f"Color({c})"


def bandits(*what: str, gain: str) -> str:
    return lasting(
        f"All([{', '.join([CREATURE, *what, 'BandedWith(This)'])}])", f"Gain([Keyword({gain})])"
    )


#: The last one can be activated by anybody who has the turn.
LOSES = 'Until end of turn, ~ loses "Prevent all damage that would be dealt to ~." Any player may activate this ability.'

LINES: dict[str, list[str]] = {
    # ---- Mana and lands ----
    "Each land with an activated ability that isn't a mana ability doesn't untap during its controller's untap step.": [
        f"Cant(what: UntapInStep([{LAND}, HasActivatedAbility(but_mana: true)]))"
    ],
    "At the beginning of each upkeep, count the number of permanents. If the number is odd, until end of turn, red creatures "
    "get +1/+1 and whenever a player taps a Mountain for mana, that player adds an additional {R}. If the number is even, "
    "until end of turn, red creatures get -1/-1 and if a player taps a Mountain for mana, that Mountain produces colorless "
    "mana instead of any other type.": [
        triggered(
            EACH_UPKEEP,
            [
                'Remember(slot: "many", value: Count(All([])))',
                when(
                    'Compare(Times(2, Half(of: Stored("many"))), Lt, Stored("many"))',
                    [
                        lasting(f"All([{CREATURE}, Color(Red)])", boost("N(1)", "N(1)")),
                        'Delayed(this_turn: true, ability: (when: TappedForMana(what: [Subtype("Mountain"), '
                        f"ControlledBy(Players)]), body: (effects: [AddManaTo(who: {HERS}, mana: [Red])])))",
                    ],
                    [
                        lasting(f"All([{CREATURE}, Color(Red)])", boost("N(-1)", "N(-1)")),
                        'Rules(rules: [Replace(would: Mana(from: [Subtype("Mountain")]), '
                        "does: [ManaOf(of: These([Colorless]))])])",
                    ],
                ),
            ],
        )
    ],
    "~ deals 4 damage to target creature or planeswalker. Add {C} for each {S} spent to cast this spell. Until end of turn, "
    "you don't lose this mana as steps and phases end.": [
        spell(
            [
                "Damage(to: Target(0), amount: N(4))",
                "AddManaOf(choices: These([Colorless]), "
                "count: SpentFrom(of: This, from: [Supertype(Snow)]), keep: EndOfTurn)",
            ],
            f"(what: [OneOf([{CREATURE}, Type(Planeswalker)])])",
        )
    ],
    "Target player can't play lands this turn if {R} was spent to cast this spell and can't cast creature spells this turn "
    "if {W} was spent to cast this spell.": [
        spell(
            [
                when(
                    "Compare(ManaSpent(Red), Ge, N(1))",
                    ["Rules(rules: [Cant(what: PlayLands(Target(0)))])"],
                ),
                when(
                    "Compare(ManaSpent(White), Ge, N(1))",
                    [
                        "Rules(rules: [Cant(what: Use(Spells(cast_by: Target(0), "
                        f"what: [{CREATURE}])))])"
                    ],
                ),
            ],
            "(what: [Player])",
        )
    ],
    "When ~ enters, for each player, put a contested counter on target land that player controls.": [
        triggered(ENTERS, [put("contested", "Target(0)")], f"(what: [{LAND}], each: Players)")
    ],
    "Whenever a creature deals combat damage to a player, if that player controls one or more lands with contested counters on "
    "them, that creature's controller gains control of one of those lands of their choice and untaps it.": [
        triggered(
            COMBAT_DAMAGE,
            [
                f'Choose(who: Controller(Triggering), from: [{CONTESTED}], slot: "one")',
                lasting(ONE, "Control(Controller(Triggering))", until="Forever"),
                f"Untap({ONE})",
            ],
            more_=f"only_if: Exists([{CONTESTED}]), ",
        )
    ],
    # ---- Counters ----
    "~ enters with two +1/+1 counters and a trample counter on it and with haste.": [],
    "When ~ enters, destroy target artifact or land. Distribute three +1/+1 counters among up to three other target "
    "creatures. They gain trample until end of turn.": [
        triggered(
            ENTERS,
            [
                "Destroy(Target(0))",
                put("+1/+1", "Target(1)", "Divided"),
                lasting("Target(1)", "Gain([Keyword(Trample)])"),
            ],
            f"(what: [OneOf([{ARTIFACT}, {LAND}])]), "
            f"(what: [{CREATURE}, Not(Among(Target(0)))], min: N(0), max: N(3), divide: N(3))",
        )
    ],
    "If ~ was kicked, it enters with two +1/+1 counters and a trample counter on it and with haste.": [
        'Replace(would: Enter(), only_if: Paid("Kicker"), does: [Counters(kind: "+1/+1", count: N(2)), '
        'Counters(kind: "trample")])',
        'Static(what: [This], only_if: Paid("Kicker"), does: [Gain([Keyword(Haste)])])',
    ],
    "If damage would be dealt to ~ while it has a +1/+1 counter on it, prevent that damage and remove that many +1/+1 "
    "counters from it. When one or more counters are removed from ~ this way, it deals that much damage to any target.": [
        'Replace(would: Damage(to: [This], whole: true), only_if: Is(This, [HasCounter("+1/+1")]), '
        'does: [Prevent(None), Also([Remember(slot: "many", value: Min([Stored("prevented"), '
        'Counters("+1/+1", This)])), RemoveCounters(kind: "+1/+1", count: Stored("many"), from: This), '
        + when(
            'Compare(Stored("many"), Ge, N(1))',
            [
                "Reflexive(body: (targets: [(what: [AnyTarget])], "
                'effects: [Damage(to: Target(0), amount: X)]), x: Stored("many"))'
            ],
        )
        + "])])"
    ],
    "Whenever another nontoken creature you control dies, if its mana value was 1 or greater, you may remove that many "
    "reprieve counters from ~. If you do, return that card to the battlefield under its owner's control.": [
        triggered(
            f"Moves(what: [{CREATURE}, Not(Token), {MINE}, Other], from: Battlefield, to: Graveyard)",
            [
                'MayPay(cost: [RemoveCounters(kinds: ["reprieve"], count: ManaValue(Triggering))], '
                "then: [Move(what: Now(Triggering), to: Battlefield, under: Owner)])"
            ],
            more_="only_if: Is(Triggering, [ManaValue(Ge, N(1))]), ",
        )
    ],
    "{1}{G}: Move a +1/+1 counter from target creature onto another target creature with the same controller.": [
        activated(
            mana("{1}{G}"),
            ['MoveCounters(kind: "+1/+1", count: N(1), from: Target(0), onto: Target(1))'],
            f"(what: [{CREATURE}]), "
            f"(what: [{CREATURE}, Not(Among(Target(0))), ControlledBy(Controller(Target(0)))])",
        )
    ],
    "Whenever ~ blocks a creature, put four fungus counters on that creature. The creature gains \"~ doesn't untap during your "
    'untap step if it has a fungus counter on it" and "At the beginning of your upkeep, remove a fungus counter from ~."': [
        triggered(
            "Blocks(what: [This], each: true)",
            [
                put("fungus", "TriggeringOther", "N(4)"),
                lasting(
                    "TriggeringOther",
                    'Gain([Cant(what: UntapInStep([This]), only_if: Is(This, [HasCounter("fungus")])), '
                    + triggered(UPKEEP, ['RemoveCounters(kind: "fungus", count: N(1), from: This)'])
                    + "])",
                    until="Forever",
                ),
            ],
        )
    ],
    "Remove up to five counters from target artifact, creature, planeswalker, or opponent.": [
        spell(
            ["RemoveCounters(count: N(5), from: Target(0), up_to: true)"],
            f"(what: [OneOf([{ARTIFACT}, {CREATURE}, Type(Planeswalker), Opponent])])",
        )
    ],
    "Destroy target artifact. If that artifact had counters on it, put that many +1/+1 counters or charge counters on an "
    "artifact you control.": [
        spell(
            [
                'Remember(slot: "many", value: AllCounters(Target(0)))',
                "Destroy(Target(0))",
                when(
                    'Compare(Stored("many"), Ge, N(1))',
                    [
                        f'Choose(from: [{ARTIFACT}, {MINE}], slot: "one")',
                        'ChooseWord(from: Named(["+1/+1", "charge"]), slot: "which")',
                        *(
                            when(f'Chose("which", "{kind}")', [put(kind, ONE, 'Stored("many")')])
                            for kind in ("+1/+1", "charge")
                        ),
                    ],
                ),
            ],
            f"(what: [{ARTIFACT}])",
        )
    ],
    "{T}: Put a music counter on target creature. If it doesn't have \"At the beginning of your upkeep, destroy ~ unless you "
    'pay {1} for each music counter on it," it gains that ability.': [
        activated(
            "Tap",
            [
                put("music", "Target(0)"),
                when(
                    f"Not(Is(Target(0), [HasExactly({SONG})]))",
                    [lasting("Target(0)", f"Gain([{SONG}])", until="Forever")],
                ),
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "{T}: For each permanent you control that you've put a counter on this turn, create a 1/1 blue Faerie creature token with "
    "flying.": [
        activated(
            "Tap",
            [
                f"Create(count: Count(All([{MINE}, Happened(when: CountersPut(what: [], by: You))])), "
                'token: New(colors: [Blue], types: [Creature], subtypes: ["Faerie"], power: N(1), '
                "toughness: N(1), abilities: [Keyword(Flying)]))"
            ],
        )
    ],
    "Faeries you control enter with an additional +1/+1 counter on them for each creature type among non-Borg creatures you "
    "already control.": [
        f'Replace(would: Enter(what: [Subtype("Faerie"), {MINE}]), does: [Counters(kind: "+1/+1", '
        f'count: CreatureTypesAmong(All([{CREATURE}, Not(Subtype("Borg")), {MINE}])))])'
    ],
    # ---- Entering, dying ----
    "When ~ enters, create X Blood tokens, where X is the number of abilities from among flying, first strike, double "
    "strike, deathtouch, haste, hexproof, indestructible, lifelink, menace, reach, trample, and vigilance found among "
    "creatures you control.": [
        triggered(
            ENTERS,
            [
                "Create(count: Sum(["
                + ", ".join(f"If(Exists([{CREATURE}, {MINE}, {k}]), N(1), N(0))" for k in FOUND)
                + "]), token: Named(Blood))"
            ],
        )
    ],
    "Whenever a creature an opponent controls dies, you may pay {1}{B}. If you do, return that card to the battlefield under "
    "your control. If it's a creature, it's a Zombie in addition to its other creature types.": [
        triggered(
            f"Moves(what: [{CREATURE}, {THEIRS}], from: Battlefield, to: Graveyard)",
            [
                f"MayPay(cost: [{mana('{1}{B}')}], then: ["
                + when(
                    f"Is(Now(Triggering), [{CREATURE}])",
                    [
                        "Move(what: Now(Triggering), to: Battlefield, under: You, "
                        'being: [Subtypes(types: ["Zombie"], keep: true)])'
                    ],
                    ["Move(what: Now(Triggering), to: Battlefield, under: You)"],
                )
                + "])"
            ],
        )
    ],
    "When ~ dies, return ~ to the battlefield under its owner's control with a +1/+1 counter on ~. ~ loses all abilities and "
    "gains haste.": [
        triggered(
            DIES,
            [
                "Move(what: Now(Triggering), to: Battlefield, under: Owner, "
                'counters: [("+1/+1", N(1))], slot: "it")',
                lasting(IT, "LoseAbilities", HASTE, until="Forever"),
            ],
        )
    ],
    "When ~ enters, target opponent gains control of all other permanents you control.": [
        triggered(
            ENTERS,
            [lasting(f"All([{MINE}, Other])", "Control(Target(0))", until="Forever")],
            "(what: [Opponent])",
        )
    ],
    "Whenever a creature enters, that creature's controller may have target creature of their choice get -3/-3 until end of "
    "turn.": [
        triggered(
            f"Moves(what: [{CREATURE}], to: Battlefield)",
            [
                "May(who: Controller(Triggering), then: ["
                + lasting("Target(0)", boost("N(-3)", "N(-3)"))
                + "])"
            ],
            f"(what: [{CREATURE}], by: Controller(Triggering))",
        )
    ],
    # ---- The stack ----
    "Whenever an opponent casts a spell, if it has a single target, change the target to enchanted creature if able.": [
        triggered(
            "Casts(who: Opponents)",
            ["ChangeTargets(what: Triggering, how: All, to: Host(This))"],
            more_="only_if: Is(Triggering, [TargetCount(Eq, 1)]), ",
        )
    ],
    "Whenever an opponent casts a white or blue instant or sorcery spell, ~ deals 2 damage to that player.": [
        triggered(
            f"Casts(who: Opponents, what: [{SPELLS}, OneOf([Color(White), Color(Blue)])])",
            [f"Damage(to: {HERS}, amount: N(2))"],
        )
    ],
    "If target spell has only one target and that target is a creature, change that spell's target to another creature.": [
        spell(
            [when(f"Is(Target(0), [TargetCount(Eq, 1), Targets([{CREATURE}])])", [MEDDLE])],
            SPELL_TARGET,
        )
    ],
    "{U}: If target spell has only one target and that target is ~, change that spell's target to another creature.": [
        activated(
            mana("{U}"),
            [when("Is(Target(0), [TargetCount(Eq, 1), Targets([This])])", [MEDDLE])],
            SPELL_TARGET,
        )
    ],
    "{1}{B}: Counter target black spell unless that spell's controller pays {B} or {3}.": [
        activated(
            mana("{1}{B}"),
            [
                "MayPay(who: Controller(Target(0)), "
                f"cost: [OneOf([[{mana('{B}')}], [{mana('{3}')}]])], or_else: [Counter(Target(0))])"
            ],
            "(what: [In(Stack), Spell, Color(Black)])",
        )
    ],
    "Whenever you cast a Spirit or Arcane spell, you may gain control of target creature with that spell's mana value until "
    "end of turn.": [
        triggered(
            'Casts(who: You, what: [OneOf([Subtype("Spirit"), Subtype("Arcane")])])',
            [f"May(then: [{lasting('Target(0)', 'Control(You)')}])"],
            f"(what: [{CREATURE}, ManaValue(Eq, ManaValue(Triggering))])",
        )
    ],
    "{T}: Flip a coin. If you win the flip, draw a card. If you lose the flip, counter target artifact spell you control that "
    "isn't the target of an ability from another creature named ~.": [
        activated(
            "Tap",
            [
                'FlipCoin(slot: "won")',
                when(
                    'Compare(Stored("won"), Ge, N(1))',
                    ["Draw(who: You)"],
                    ["Counter(Target(0))"],
                ),
            ],
            f"(what: [In(Stack), Spell, {ARTIFACT}, {MINE}, Not(Among(TargetsOf(All([In(Stack), "
            f"Not(Spell), SourceIs([{CREATURE}, NameOf(This), Other])]))))])",
        )
    ],
    # ---- Auras and Equipment ----
    "{2}: Until end of turn, equipped creature gets +X/+0, where X is the number of times this ability has resolved this "
    "turn.": [activated(mana("{2}"), [lasting("Host(This)", boost("TimesResolved"))])],
    "{1}{U}: Attach target Aura attached to a permanent to another permanent with the same controller.": [
        activated(
            mana("{1}{U}"),
            [
                "Choose(from: [HostFor(Target(0)), Not(Among(Host(Target(0)))), "
                'ControlledBy(Controller(Host(Target(0))))], slot: "one")',
                f"Attach(what: Target(0), to: {ONE})",
            ],
            '(what: [Subtype("Aura"), AttachedTo([In(Battlefield)])])',
        )
    ],
    "Gain control of target Aura that's attached to a permanent. Attach it to another permanent it can enchant.": [
        spell(
            [
                lasting("Target(0)", "Control(You)", until="Forever"),
                'Choose(from: [HostFor(Target(0)), Not(Among(Host(Target(0))))], slot: "one")',
                f"Attach(what: Target(0), to: {ONE})",
            ],
            '(what: [Subtype("Aura"), AttachedTo([In(Battlefield)])])',
        )
    ],
    "At the beginning of your upkeep, if enchanted Equipment is attached to a creature, destroy that creature.": [
        triggered(
            UPKEEP,
            ["Destroy(Host(Host(This)))"],
            more_=f"only_if: Exists([{CREATURE}, Among(Host(Host(This)))]), ",
        )
    ],
    "When ~ enters, if enchanted creature has toxic, that creature gains hexproof until end of turn.": [
        triggered(
            ENTERS,
            [lasting("Host(This)", "Gain([Keyword(Hexproof)])")],
            more_="only_if: Is(Host(This), [Has(Toxic)]), ",
        )
    ],
    "{0}: Until end of turn, ~ becomes a 4/4 Spirit artifact creature that's no longer an Equipment. Activate only if you "
    "control no creatures.": [
        activated(
            mana("{0}"),
            [
                lasting(
                    "This",
                    "CardTypes(types: [Artifact, Creature])",
                    "LoseSubtypes(Artifact)",
                    'Subtypes(types: ["Spirit"])',
                    "Base(power: N(4), toughness: N(4))",
                )
            ],
            more=f"only_if: Not(Exists([{CREATURE}, {MINE}])), ",
        )
    ],
    "Whenever enchanted creature becomes blocked, you may have it deal damage equal to its power to target creature. If you "
    "do, the first creature assigns no combat damage this turn.": [
        triggered(
            f"BecomesBlocked(what: [{HOST}])",
            [
                "May(then: [Damage(source: Triggering, to: Target(0), amount: Power(Triggering)), "
                "Rules(rules: [Cant(what: AssignCombatDamage([Among(Triggering)]))])])"
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "Equip {3}. This ability costs {1} less to activate for each +1/+1 counter on the creature it targets.": [
        f"Named(word: Equip, cost: [{mana('{3}')}], "
        'costs: [(by: Less(mana: "{1}"), times: Counters("+1/+1", Target(0)))])'
    ],
    'Enchanted creature has "If ~ would untap during your untap step, remove a +1/+1 counter from it instead. If you do, '
    'untap it."': [
        f"Static(what: [{HOST}], does: [Gain([Replace(would: Untap(what: [This]), "
        "only_if: AllOf([During(Untap), TurnOf(You)]), does: [Do(["
        + when(
            'Is(This, [HasCounter("+1/+1")])',
            ['RemoveCounters(kind: "+1/+1", count: N(1), from: This)', "Untap(This)"],
        )
        + "])])])])"
    ],
    "Equipped creature has \"{T}, Unattach Shuriken: Shuriken deals 2 damage to target creature. That creature's controller "
    'gains control of Shuriken unless it was unattached from a Ninja."': [
        f"Static(what: [{HOST}], does: [Gain(["
        + activated(
            "Tap, Unattach(Giver)",
            [
                "Damage(source: Giver, to: Target(0), amount: N(2))",
                when(
                    'Not(Is(This, [Subtype("Ninja")]))',
                    [lasting("Giver", "Control(Controller(Target(0)))", until="Forever")],
                ),
            ],
            f"(what: [{CREATURE}])",
        )
        + "])])"
    ],
    "{R}: ~ gets +1/+0 until end of turn. If it's an Aura, enchanted creature gets +1/+0 until end of turn instead.": [
        activated(
            mana("{R}"),
            [
                when(
                    'Is(This, [Subtype("Aura")])',
                    [lasting("Host(This)", boost("N(1)"))],
                    [lasting("This", boost("N(1)"))],
                )
            ],
        )
    ],
    # ---- Control ----
    "Gain control of target creature until end of turn. If you control a Villain with greater mana value than that creature, "
    "gain control of that creature until the end of your next turn instead. Untap that creature. It gains haste until end "
    "of turn.": [
        spell(
            [
                when(
                    f'Exists([Subtype("Villain"), {MINE}, ManaValue(Gt, ManaValue(Target(0)))])',
                    [lasting("Target(0)", "Control(You)", until="EndOfNextTurn(You)")],
                    [lasting("Target(0)", "Control(You)")],
                ),
                "Untap(Target(0))",
                lasting("Target(0)", HASTE),
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "{T}: For as long as ~ remains tapped, gain control of target creature of an opponent's choice they control.": [
        activated(
            "Tap",
            [lasting("Target(0)", "Control(You)", until="While(Is(This, [Tapped]))")],
            f'(what: [{CREATURE}, ControlledBy(Slot("they"))], by: Slot("they"))',
            'opponent: "they", ',
        )
    ],
    # ---- Players ----
    "At the beginning of your end step, if you control an Employee, a Performer, or a Robot, you may get {TK} or create a "
    "Treasure token. If you control all three, you may put a sticker on a nonland permanent you own.": [
        triggered(
            MY_END,
            [
                'ChooseWord(from: Named(["ticket", "Treasure", "neither"]), slot: "which")',
                when('Chose("which", "ticket")', ['PutCounters(kind: "ticket", on: You)']),
                when('Chose("which", "Treasure")', [f"Create(token: {TREASURE})"]),
                when(
                    "AllOf(["
                    + ", ".join(
                        f'Exists([Subtype("{k}"), {MINE}])'
                        for k in ("Employee", "Performer", "Robot")
                    )
                    + "])",
                    [f"PutSticker(on: All([Not({LAND}), OwnedBy(You)]), optional: true)"],
                ),
            ],
            more_='only_if: Exists([OneOf([Subtype("Employee"), Subtype("Performer"), '
            f'Subtype("Robot")]), {MINE}]), ',
        )
    ],
    "Each player creates a 1/1 green Cat creature token for each untapped Forest they control.": [
        spell(
            [
                'ForEach(what: Players, slot: "p", do: [Create(who: Slot("p"), '
                'count: Count(All([Subtype("Forest"), Untapped, ControlledBy(Slot("p"))])), '
                'token: New(colors: [Green], types: [Creature], subtypes: ["Cat"], power: N(1), '
                "toughness: N(1)))])"
            ]
        )
    ],
    "Target opponent sacrifices a creature of their choice that attacked or blocked this turn. If you control a Gideon "
    "planeswalker, that player sacrifices two of those creatures of their choice instead.": [
        spell(
            [
                f"Sacrifice(who: Target(0), what: [{CREATURE}, Happened(when: AnyOf([Attacks(what: []), "
                'Blocks(what: [])]))], count: If(Exists([Type(Planeswalker), Subtype("Gideon"), '
                f"{MINE}]), N(2), N(1)))"
            ],
            "(what: [Opponent])",
        )
    ],
    "~ stations Spacecraft and crews Vehicles as though ~'s power were tripled.": [
        "StrongerFor(what: [This], to: [Station, Crew], by: Times(2, Power(This)))"
    ],
    # ---- Combat ----
    "Creatures target opponent controls attack this turn if able. During that player's next untap step, creatures they control "
    "don't untap.": [
        spell(
            [
                f"Rules(rules: [Must(what: Attack(what: [{CREATURE}, ControlledBy(Target(0))]))])",
                f"Rules(rules: [Cant(what: UntapInStep([{CREATURE}, ControlledBy(Target(0))]), "
                "only_if: TurnOf(Target(0)))], until: AfterUntap(Target(0)))",
            ],
            "(what: [Opponent])",
        )
    ],
    "Whenever ~ attacks, all creatures banded with it gain first strike until end of turn.": [
        triggered(ATTACKS, [bandits(gain="FirstStrike")])
    ],
    "{3}: Attacking creatures banded with ~ gain trample until end of turn.": [
        activated(mana("{3}"), [bandits("Attacking", gain="Trample")])
    ],
    "Whenever ~ attacks, ~ and up to one other target creature you control both gain your choice of first strike or lifelink "
    "until end of turn.": [
        triggered(
            ATTACKS,
            [
                'ChooseWord(from: Named(["first strike", "lifelink"]), slot: "which")',
                *(
                    when(
                        f'Chose("which", "{said}")',
                        [lasting("Each([This, Target(0)])", f"Gain([Keyword({word})])")],
                    )
                    for said, word in (("first strike", "FirstStrike"), ("lifelink", "Lifelink"))
                ),
            ],
            f"(what: [{CREATURE}, {MINE}, Other], min: N(0))",
        )
    ],
    'Whenever ~ attacks, it gains "~ can\'t be blocked" until end of turn unless defending player sacrifices a creature of '
    "their choice.": [
        triggered(
            ATTACKS,
            [
                f"MayPay(who: {HERS}, cost: [Sacrifice(what: [{CREATURE}])], or_else: ["
                + lasting("This", "Gain([Cant(what: Block(whom: [This]))])")
                + "])"
            ],
        )
    ],
    "{1}{W}: Until end of turn, target creature gains \"~ can't attack or block unless its controller pays {1} for each "
    'Cleric on the battlefield."': [
        activated(
            mana("{1}{W}"),
            [
                lasting(
                    "Target(0)",
                    'Gain([AttackCost(what: [This], cost: [Mana("{1}")], '
                    'times: Count(All([Subtype("Cleric")]))), BlockCost(what: [This], '
                    'cost: [Mana("{1}")], times: Count(All([Subtype("Cleric")])))])',
                )
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "Any number of target enchanted creatures you control and up to one other target creature you control each deal damage "
    "equal to their power to target creature you don't control.": [
        spell(
            [
                "Damage(source: Each([Target(0), Target(1)]), to: Target(2), "
                'amount: Power(Slot("source")))'
            ],
            f'(what: [{CREATURE}, {MINE}, Among(Host(All([Subtype("Aura")])))], {MANY}), '
            f"(what: [{CREATURE}, {MINE}, Not(Among(Target(0)))], min: N(0)), "
            f"(what: [{CREATURE}, Not({MINE})])",
        )
    ],
    # ---- Pumps and what creatures become ----
    "If target creature has toughness 5 or greater, it gets +4/-4 until end of turn. Otherwise, it gets +4/-X until end of "
    "turn, where X is its toughness minus 1.": [
        spell(
            [
                when(
                    "Compare(Toughness(Target(0)), Ge, N(5))",
                    [lasting("Target(0)", boost("N(4)", "N(-4)"))],
                    [
                        lasting(
                            "Target(0)",
                            boost("N(4)", "Times(-1, Sum([Toughness(Target(0)), N(-1)]))"),
                        )
                    ],
                )
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "Until end of turn, target creature gets +3/+3, up to one other target creature gets +2/+2, and up to one other target "
    "creature gets +1/+1. Those creatures gain vigilance until end of turn.": [
        spell(
            [
                *(lasting(f"Target({i})", boost(f"N({3 - i})", f"N({3 - i})")) for i in range(3)),
                lasting("Each([Target(0), Target(1), Target(2)])", "Gain([Keyword(Vigilance)])"),
            ],
            f"(what: [{CREATURE}]), (what: [{CREATURE}, Not(Among(Target(0)))], min: N(0)), "
            f"(what: [{CREATURE}, Not(Among(Target(0))), Not(Among(Target(1)))], min: N(0))",
        )
    ],
    "Target creature you control gets +1/+0 and gains deathtouch until end of turn. Whenever a creature dealt damage by that "
    "creature dies this turn, its controller loses 2 life.": [
        spell(
            [
                lasting("Target(0)", boost("N(1)"), "Gain([Keyword(Deathtouch)])"),
                'Note(what: Target(0), slot: "it")',
                f"Delayed(this_turn: true, ability: (when: Moves(what: [{CREATURE}, "
                f"Happened(when: Damage(source: [Among({IT})]), to: Other)], from: Battlefield, "
                "to: Graveyard), body: (effects: [LoseLife(who: Controller(Triggering), "
                "amount: N(2))])))",
            ],
            f"(what: [{CREATURE}, {MINE}])",
        )
    ],
    "Each planeswalker with one or more loyalty counters on it loses all abilities and is a creature with power and toughness "
    "each equal to the number of loyalty counters on it.": [
        'Static(what: [Type(Planeswalker), HasCounter("loyalty")], does: [LoseAbilities, '
        'CardTypes(types: [Creature]), Base(power: Counters("loyalty", Slot("it")), '
        'toughness: Counters("loyalty", Slot("it")))])'
    ],
    "Until end of turn, creatures you control gain protection from white if you control a Plains, from blue if you control an "
    "Island, from black if you control a Swamp, from red if you control a Mountain, and from green if you control a Forest.": [
        spell(
            [
                when(
                    f'Exists([Subtype("{land}"), {MINE}])',
                    [
                        lasting(
                            f"All([{CREATURE}, {MINE}])",
                            f"Gain([Named(word: Protection, what: [{color(c)}])])",
                        )
                    ],
                )
                for c, land in LAND_COLORS
            ]
        )
    ],
    "During your turn, ~'s power and toughness are each equal to 2 plus the number of Swamps your opponents control. During "
    "turns other than yours, ~'s power and toughness are each 2.": [
        "Defines([Base(power: @mob, toughness: @mob)])".replace(
            "@mob",
            f'If(TurnOf(You), Sum([N(2), Count(All([Subtype("Swamp"), {THEIRS}]))]), N(2))',
        )
    ],
    "Target creature gets +2/+2 and gains horsemanship.": [
        spell(
            [
                lasting(
                    "Target(0)",
                    boost("N(2)", "N(2)"),
                    "Gain([Keyword(Horsemanship)])",
                    until="Forever",
                )
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    # ---- The rest ----
    "Investigate. Creatures your opponents control get -2/-0 until end of turn. If any of them are suspected, they're no "
    "longer suspected.": [
        spell(
            [
                "Act(act: Investigate)",
                f'Note(what: All([{CREATURE}, {THEIRS}]), slot: "all")',
                lasting(ALL, boost("N(-2)")),
                f"NoLonger(what: {ALL}, is: Suspected)",
            ]
        )
    ],
    "{2}: ~ deals 1 damage to any target. Destroy ~ at the beginning of the next end step. Activate only if you've controlled "
    "~ continuously since the beginning of your most recent turn.": [
        activated(
            mana("{2}"),
            ["Damage(to: Target(0), amount: N(1))", next_end("Destroy(This)")],
            "(what: [AnyTarget])",
            "only_if: Not(Is(This, [NewlyControlled])), ",
        )
    ],
    "Pay 1 life: Until your next upkeep, target permanent can't phase out.": [
        activated(
            "Life(N(1))",
            [
                "Rules(rules: [Cant(what: PhaseOut([Among(Target(0))]))], "
                "until: NextStepOf(Upkeep, You))"
            ],
            "(what: [In(Battlefield)])",
        )
    ],
    "{B}: ~ deals 1 damage to each creature and each player. Activate no more times each turn than the number of snow Swamps "
    "you control.": [
        activated(
            mana("{B}"),
            [f"Damage(to: Each([All([{CREATURE}]), Players]), amount: N(1))"],
            more="only_if: Compare(HowOften(when: Activates(what: [This])), Lt, "
            f'Count(All([Subtype("Swamp"), Supertype(Snow), {MINE}]))), ',
        )
    ],
    "{2}: " + LOSES: [
        activated(mana("{2}"), [lasting("This", f"LoseThese([{SHIELD}])")], more="anybody: true, ")
    ],
    "{3}: " + LOSES: [
        activated(mana("{3}"), [lasting("This", f"LoseThese([{SHIELD}])")], more="anybody: true, ")
    ],
    "{T}: Destroy target creature if it shares a color with the most common color among all permanents or a color tied for most "
    "common. A creature destroyed this way can't be regenerated.": [
        activated("Tap", [when(COMMON, ["DestroyForGood(Target(0))"])], f"(what: [{CREATURE}])")
    ],
    "You may cast this spell as though it had flash if it's cast using teamwork.": [
        'AsThoughFlash(of: This, only_if: Paid("Teamwork"))'
    ],
}
del LINES["~ enters with two +1/+1 counters and a trample counter on it and with haste."]


@line_rule("|".join(map(re.escape, LINES)))
def whole(p: Parser, m: re.Match[str]) -> list[str]:
    return LINES[m[0]]


@rule(
    r"[Cc]reatures controlled by that player or by that planeswalker's controller can't block this turn"
)
def of_whom_it_hit(t: Text, m: re.Match[str]) -> list[str]:
    if "damage to target player or planeswalker." not in t.cards.about:
        raise Refused(m[0])
    return [
        f"Rules(rules: [Cant(what: Block(what: [{CREATURE}, "
        "ControlledBy(Each([Target(0), Controller(Target(0))]))]))])"
    ]
