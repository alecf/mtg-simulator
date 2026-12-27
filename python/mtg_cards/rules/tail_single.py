"""What single cards say, as whole lines: abilities that no other card has like this."""

from __future__ import annotations

import re

from ..parse import Parser, line_rule
from .choices_lone import when
from .choices_solo import token
from .library_leftovers import COLORS, next_end, triggered

CREATURE, LAND, ARTIFACT = "Type(Creature)", "Type(Land)", "Type(Artifact)"
MINE, THEIRS = "ControlledBy(You)", "ControlledBy(Opponents)"
HOST = "Among(Host(This))"
IT, ONE, ALL, MADE = 'Slot("it")', 'Slot("one")', 'Slot("all")', 'Slot("made")'
ENTERS = "Moves(what: [This], to: Battlefield)"
DIES = "Moves(what: [This], from: Battlefield, to: Graveyard)"
UPKEEP = "Step(step: Upkeep, whose: You)"
EACH_UPKEEP = "Step(step: Upkeep, whose: Players)"
MY_END = "Step(step: End, whose: You)"
COMBAT = "Step(step: BeginCombat, whose: You)"
HERS = "TriggeringPlayer"
FOREVER = "until: Forever"
MANY = "min: N(0), max: N(1000)"


def activated(cost: str, effects: list[str], targets: str = "", more: str = "") -> str:
    aims = f"targets: [{targets}], " if targets else ""
    return f"Activated(cost: [{cost}], {more}body: ({aims}effects: [{', '.join(effects)}]))"


def spell(effects: list[str], targets: str = "") -> str:
    aims = f"targets: [{targets}], " if targets else ""
    return f"Spell({aims}effects: [{', '.join(effects)}])"


def mana(cost: str) -> str:
    return f'Mana("{cost}")'


def lasting(what: str, *does: str, until: str = "") -> str:
    ends = f", until: {until}" if until else ""
    return f"Lasting(what: {what}, does: [{', '.join(does)}]{ends})"


def boost(power: str, toughness: str = "N(0)") -> str:
    return f"Boost(power: {power}, toughness: {toughness})"


def put(kind: str, on: str, count: str = "") -> str:
    return f'PutCounters(kind: "{kind}"{f", count: {count}" if count else ""}, on: {on})'


def shield(would: str, does: str, next_: str = "") -> str:
    """A prevention or redirection effect for this turn."""
    n = f"next: {next_}, " if next_ else ""
    return f"Rules(rules: [Replace(would: Damage({would}), {n}does: [{does}])])"


def controls(who: str, *what: str) -> str:
    return f"All([{', '.join(what)}, ControlledBy({who})])"


#: "Creature types", keywords and conditions for abilities that count them on each creature. [CR 702.1c]
ONE_EACH = (
    "Has(Flying)",
    "Has(FirstStrike)",
    "Has(DoubleStrike)",
    "Has(Deathtouch)",
    "Has(Haste)",
    "OneOf([Has(Hexproof), Has(HexproofFrom)])",
    "Has(Indestructible)",
    "Has(Lifelink)",
    "Has(Menace)",
    "Has(Protection)",
    "Has(Reach)",
    "Has(Trample)",
    "Has(Vigilance)",
    # "Partner with" and "partner—[text]" are partner abilities, too. [CR 702.124a]
    "OneOf([Has(Partner), Has(PartnerWith), Has(CharacterSelect), Has(FatherAndSon), "
    "Has(FriendsForever), Has(Survivors)])",
)
SO_MANY = f"Sum([{', '.join(f'If(Is({ONE}, [{k}]), N(1), N(0))' for k in ONE_EACH)}])"

#: A creature of an opponent's choice: the one that is chosen as the ability is activated, or for a
#: spell the only one that can be asked.
OF_THEIR_CHOICE = f'(what: [{CREATURE}, ControlledBy(Slot("they"))], by: Slot("they"))'
ARENA = [
    activated(
        f"{mana('{3}')}, Tap",
        ["Tap(Each([Target(0), Target(1)]))", "Fight(Target(0), Target(1))"],
        f"(what: [{CREATURE}, {MINE}]), {OF_THEIR_CHOICE}",
        'opponent: "they", ',
    )
]


def turned_down(kinds: str, *also: str) -> str:
    """Face down, and a 2/2 creature like this. [CR 708.2a]"""
    types = ", ".join([*also, "Creature"])
    return (
        f"TurnFaceDownAs(what: Target(0), being: [CardTypes(types: [{types}]), "
        f'Subtypes(types: ["{kinds}"]), Base(power: N(2), toughness: N(2))])'
    )


def back_as_aura(enchant: str, *abilities: str) -> str:
    """It enters as an Aura that is only this, attached to what its controller chooses. [CR 303.4f]"""
    return (
        "Move(what: Now(Triggering), to: Battlefield, being: [CardTypes(types: [Enchantment]), "
        'Subtypes(types: ["Aura"]), LoseAbilities, '
        f"Gain([Enchant([{enchant}]), {', '.join(abilities)}])])"
    )


#: Each kind of mana that a land could produce, for the lands that could produce it as well.
SAME_MANA = [
    when(
        f"Is(Triggering, [CouldProduce({c})])",
        [
            f"Note(what: Each([{ALL}, All([{LAND}, ControlledBy({HERS}), CouldProduce({c})])]), "
            'slot: "all")'
        ],
    )
    for c in (*COLORS, "Colorless")
]

#: Whom a creature may attack: "the nearest opponent in the chosen direction and planeswalkers controlled
#: by that opponent", so no battles.
ONE_WAY = [
    'Cant(what: Attack(), only_if: AllOf([AnyOf([Chose("way", "left"), Chose("way", "right")]), '
    'Not(Is(Defender, [Among(Toward("way", All([Player, ActivePlayer])))]))]))',
    'Cant(what: Attack(whom: All([Type(Battle)])), only_if: AnyOf([Chose("way", "left"), '
    'Chose("way", "right")]))',
]
CHOOSE_WAY = 'ChooseWord(from: Named(["left", "right"]), slot: "way")'

LINES: dict[str, list[str]] = {
    # ---- Counters ----
    "Whenever ~ attacks, for each creature you control with power greater than that creature's base power, put a "
    "number of +1/+1 counters on that creature equal to the difference.": [
        triggered(
            "Attacks(what: [This])",
            [
                f'ForEach(what: All([{CREATURE}, {MINE}, Pumped]), slot: "one", do: ['
                + put("+1/+1", ONE, f"Sum([Power({ONE}), Times(-1, BasePower({ONE}))])")
                + "])"
            ],
        )
    ],
    "If damage would be dealt to ~ while it has a +1/+1 counter on it, prevent that damage, remove that many +1/+1 "
    "counters from it, then give each player a rad counter for each +1/+1 counter removed this way.": [
        'Replace(would: Damage(to: [This], whole: true), only_if: Is(This, [HasCounter("+1/+1")]), '
        'does: [Prevent(None), Also([Remember(slot: "many", value: Min([Stored("prevented"), '
        'Counters("+1/+1", This)])), RemoveCounters(kind: "+1/+1", count: Stored("many"), from: This), '
        + put("rad", "Players", 'Stored("many")')
        + "])])"
    ],
    "When ~ dies, if it had two or more +1/+1 counters on it, create a token that's a copy of it at the beginning of "
    "the next end step. The token enters with half that many +1/+1 counters on it, rounded down.": [
        triggered(
            DIES,
            [
                'Note(what: Triggering, slot: "it")',
                'Remember(slot: "half", value: Half(of: Counters("+1/+1", Triggering)))',
                next_end(f'Create(token: CopyOf(of: {IT}), counters: [("+1/+1", Stored("half"))])'),
            ],
            more_='only_if: Compare(Counters("+1/+1", Triggering), Ge, N(2)), ',
        )
    ],
    "~ enters with two +1/+1 counters on it for each creature that convoked it.": [
        'Replace(would: Enter(), does: [Counters(kind: "+1/+1", '
        'count: Times(2, Count(PaidWith("Convoke"))))])'
    ],
    "Whenever you cast a creature spell, that creature enters with X additional +1/+1 counters on it, where X is the "
    "number of colors of mana spent to cast it.": [
        triggered(
            f"Casts(who: You, what: [{CREATURE}])",
            [
                "Rules(rules: [Replace(would: Enter(what: [Among(Triggering)]), "
                'does: [Counters(kind: "+1/+1", count: ColorsSpentOn(Triggering))])], '
                "until: Forever)"
            ],
        )
    ],
    "~ enters with a +1/+1 counter on it for each other spell cast this turn.": [
        'Replace(would: Enter(cast: true), does: [Counters(kind: "+1/+1", count: Sum(['
        "HowOften(when: Casts(who: Players)), N(-1)]))])",
        'Replace(would: Enter(cast: false), does: [Counters(kind: "+1/+1", '
        "count: HowOften(when: Casts(who: Players)))])",
    ],
    "At the beginning of your upkeep, put a +1/+1 counter on each creature each opponent controls.": [
        triggered(UPKEEP, [put("+1/+1", f"All([{CREATURE}, {THEIRS}])")])
    ],
    "When ~ enters, move all +1/+1 counters from all creatures onto it.": [
        triggered(
            ENTERS,
            [
                f'ForEach(what: All([{CREATURE}, Other, HasCounter("+1/+1")]), slot: "one", '
                f'do: [MoveCounters(kind: "+1/+1", from: {ONE}, onto: This)])'
            ],
        )
    ],
    "At the beginning of each player's upkeep, remove all hourglass counters from permanents that player controls.": [
        triggered(
            EACH_UPKEEP,
            [
                f'RemoveCounters(kind: "hourglass", from: All([HasCounter("hourglass"), ControlledBy({HERS})]))'
            ],
        )
    ],
    "{W}, {T}: Remove a -1/-1 counter from target creature. If you do, you gain 2 life.": [
        activated(
            f"{mana('{W}')}, Tap",
            [
                'RemoveCounters(kind: "-1/-1", count: N(1), from: Target(0))',
                'ThisWay("done")',
                when(
                    'Compare(Count(Slot("done")), Ge, N(1))', ["GainLife(who: You, amount: N(2))"]
                ),
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "At the beginning of each end step, if it's an opponent's turn, put a +1/+1 counter on ~ for each 1 damage dealt to "
    "you this turn.": [
        triggered(
            "Step(step: End, whose: Players)",
            [put("+1/+1", "This", "DamageTaken(You)")],
            more_="only_if: TurnOf(Opponents), ",
        )
    ],
    "At the beginning of your upkeep, put a fuse counter on each creature with a fuse counter on it.": [
        triggered(UPKEEP, [put("fuse", f'All([{CREATURE}, HasCounter("fuse")])')])
    ],
    # ---- Copies ----
    "You may have ~ enter as a copy of another creature you control, except it has ~'s other abilities.": [
        "Replace(would: Enter(), does: [First([Choose(from: [Type(Creature), ControlledBy(You), Other], min: N(0), "
        'slot: "it"), Change([CopyOf(of: Slot("it"), except: [Is([Gain(['
        "Cant(what: LegendRule([ControlledBy(You)])), Keyword(Partner)])])])])])])"
    ],
    "Whenever a nontoken Equipment you control enters, create a token that's a copy of it, except it has \"~'s equip "
    'abilities cost {2} less to activate." Sacrifice that token at the beginning of the next upkeep.': [
        triggered(
            'Moves(what: [Subtype("Equipment"), Not(Token), ControlledBy(You)], to: Battlefield)',
            [
                "Create(token: CopyOf(of: Triggering, except: [Is([Gain([CostChange("
                'of: Abilities(of: [This], word: Equip), by: Less(mana: "{2}"))])])]), slot: "made")',
                "Delayed(ability: (when: Step(step: Upkeep, whose: Players), body: (effects: ["
                f"Sacrifice(who: You, what: [Among({MADE})], count: N(1000))])))",
            ],
        )
    ],
    "When you cast this spell, for each opponent, choose a creature that player controls. Create a token that's a copy "
    "of one of those creatures, except its power is equal to the total power of those creatures, its toughness is equal "
    "to the total toughness of those creatures, and it's a colorless Eldrazi creature.": [
        triggered(
            "Casts(who: You, what: [This])",
            [
                f'ForEach(what: Opponents, slot: "p", do: [Choose(from: [{CREATURE}, ControlledBy(Slot("p"))], '
                f'slot: "one"), Note(what: Each([{ALL}, {ONE}]), slot: "all"), Note(what: Each([]), slot: "one")])',
                f'Choose(from: [Among({ALL})], slot: "which")',
                'Create(token: CopyOf(of: Slot("which"), except: [Is(['
                f"Base(power: Power({ALL}), toughness: Toughness({ALL})), Colors(colors: []), "
                'CardTypes(types: [Creature]), Subtypes(types: ["Eldrazi"])])]))',
            ],
            more_="zone: Stack, ",
        )
    ],
    "At the beginning of combat on your turn, you may pay {E}{E}. When you do, ~ becomes a copy of another target creature "
    'you control, except it has this ability and "Whenever ~ deals combat damage to a player, you get that many {E}."': [
        triggered(
            COMBAT,
            [
                "MayPay(cost: [Energy(N(2))], then: [Reflexive(body: ("
                f"targets: [(what: [{CREATURE}, {MINE}, Other])], effects: [BecomeCopy(of: Target(0), "
                "except: [ThisAbility, Is([Gain(["
                + triggered(
                    "Damage(source: [This], to: [Player], combat: true)",
                    [put("energy", "You", "TriggeringAmount")],
                )
                + "])])], until: Forever)]))])"
            ],
        )
    ],
    # ---- Face down ----
    "When ~ enters, turn any number of target tapped nontoken creatures face down. They're 2/2 Horror creatures.": [
        triggered(
            ENTERS, [turned_down("Horror")], f"(what: [{CREATURE}, Tapped, Not(Token)], {MANY})"
        )
    ],
    # ---- Damage ----
    '{T}: Until end of turn, target creature gains "If ~ would deal combat damage to a player, prevent that damage. '
    "~'s controller and that player each draw half that many cards, rounded down.\"": [
        activated(
            "Tap",
            [
                lasting(
                    "Target(0)",
                    "Gain([Replace(would: Damage(by: [This], to: [Player], combat: true), "
                    f"does: [Prevent(None), Also([Draw(who: Each([Controller(This), {HERS}]), "
                    'count: Half(of: Stored("prevented")))])])])',
                )
            ],
            f"(what: [{CREATURE}])",
        )
    ],
    "At the beginning of your end step, if ~ didn't attack or come under your control this turn, sacrifice it.": [
        triggered(
            MY_END,
            ["Sacrifice(who: You, what: [This])"],
            more_="only_if: Not(Is(This, [OneOf([Attacked, NewlyControlled])])), ",
        )
    ],
    "At the beginning of your end step, if ~ didn't attack this turn, it deals 2 damage to you unless it came under your "
    "control this turn.": [
        triggered(
            MY_END,
            [when("Not(Is(This, [NewlyControlled]))", ["Damage(to: You, amount: N(2))"])],
            more_="only_if: Not(Is(This, [Attacked])), ",
        )
    ],
    "{T}: Prevent the next 1 damage that would be dealt to any target this turn. If it's a green creature, prevent the "
    "next 2 damage instead.": [
        activated(
            "Tap",
            [
                'Remember(slot: "much", value: If(Is(Target(0), [Type(Creature), Color(Green)]), N(2), N(1)))',
                shield("to: [Among(Target(0))]", "Prevent(None)", 'Damage(Stored("much"))'),
            ],
            "(what: [AnyTarget])",
        )
    ],
    "{0}: The next 1 damage that would be dealt to ~ this turn is dealt to its owner instead. Only ~'s owner may "
    "activate this ability.": [
        activated(
            mana("{0}"),
            [shield("to: [This]", "Redirect(Owner(This))", "Damage(N(1))")],
            more="anybody: true, only_if: Exists([This, OwnedBy(You)]), ",
        )
    ],
    "{3}, {T}: The next time a source of your choice would deal damage to you this turn, that damage is dealt to target "
    "creature of an opponent's choice instead.": [
        activated(
            f"{mana('{3}')}, Tap",
            [
                'ChooseSource(slot: "source")',
                shield(
                    'by: [Among(Slot("source"))], to: [Among(You)]', "Redirect(Target(0))", "Time"
                ),
            ],
            f'(what: [{CREATURE}], by: Slot("they"))',
            'opponent: "they", ',
        )
    ],
    "~ deals 3 damage to each creature without flying and each player. Creatures dealt damage this way can't be "
    "regenerated this turn.": [
        spell(
            [
                f'Damage(to: Each([All([{CREATURE}, Not(Has(Flying))]), Players]), amount: N(3), dealt: "done")',
                f'Note(what: Those(Slot("done"), [{CREATURE}]), slot: "done")',
                'Rules(rules: [Cant(what: BeRegenerated([Among(Slot("done"))]))])',
            ]
        )
    ],
    "{X}{X}, {T}: ~ deals damage equal to the number of pin counters on it to any target. X is the number of pin counters "
    "on ~.": [
        activated(
            f"{mana('{X}{X}')}, Tap",
            ['Damage(to: Target(0), amount: Counters("pin", This))'],
            "(what: [AnyTarget])",
            'x: Counters("pin", This), ',
        )
    ],
    # ---- Combat ----
    "{3}, {T}: Tap target creature you control and target creature of an opponent's choice they control. Those creatures "
    "fight each other.": ARENA,
    "{2}{G}, {T}: Target creature you control fights another target creature. This ability costs {2} less to activate if "
    "it targets two creatures you control.": [
        activated(
            f"{mana('{2}{G}')}, Tap",
            ["Fight(Target(0), Target(1))"],
            f"(what: [{CREATURE}, {MINE}]), (what: [{CREATURE}, Not(Among(Target(0)))])",
            'costs: [(by: Less(mana: "{2}"), only_if: Is(Target(1), [ControlledBy(You)]))], ',
        )
    ],
    "When enchanted creature deals combat damage to a player, sacrifice it and attach ~ to a creature you control. If you "
    "do, untap all creatures you control and after this phase, there is an additional combat phase.": [
        triggered(
            f"Damage(source: [{HOST}], to: [Player], combat: true)",
            [
                f"MayPay(must: true, cost: [Sacrifice(what: [{HOST}])], then: ["
                f'Choose(from: [{CREATURE}, {MINE}, HostFor(This)], slot: "host"), '
                + when(
                    'Compare(Count(Slot("host")), Ge, N(1))',
                    [
                        'Attach(to: Slot("host"))',
                        f"Untap(All([{CREATURE}, {MINE}]))",
                        "Extra(what: [Combat])",
                    ],
                )
                + "])"
            ],
        )
    ],
    "~ can't attack unless at least two other creatures attack.": [
        f"Cant(what: AttackWithout(what: [This], others: [{CREATURE}], n: 2))"
    ],
    "~ can't block unless at least two other creatures block.": [
        f"Cant(what: BlockWithout(what: [This], others: [{CREATURE}], n: 2))"
    ],
    "Whenever ~ attacks and isn't blocked, you may destroy target artifact defending player controls. If you do, ~ assigns "
    "no combat damage this turn.": [
        triggered(
            "Unblocked(what: [This])",
            [
                "May(then: [Destroy(Target(0)), Rules(rules: [Cant(what: AssignCombatDamage([Among(This)]))])])"
            ],
            f"(what: [{ARTIFACT}, ControlledBy(Defender)])",
        )
    ],
    "Whenever ~ attacks, put a +1/+1 counter on target creature of defending player's choice.": [
        triggered(
            "Attacks(what: [This])",
            [put("+1/+1", "Target(0)")],
            f"(what: [{CREATURE}], by: Defender)",
        )
    ],
    "Whenever ~ blocks a creature, that creature can't attack during its controller's next turn.": [
        triggered(
            "Blocks(what: [This], each: true)",
            [
                "Rules(rules: [Cant(what: Attack(what: [Among(TriggeringOther)]))], "
                "until: DuringNextTurn(Controller(TriggeringOther)))"
            ],
        )
    ],
    "{B}: If ~'s power is 1 or more, it gets -1/-0 until end of turn and put a -0/-1 counter on target creature blocking "
    "or blocked by ~. Activate only during the declare blockers step.": [
        activated(
            mana("{B}"),
            [
                when(
                    "Compare(Power(This), Ge, N(1))",
                    [lasting("This", boost("N(-1)")), put("-0/-1", "Target(0)")],
                )
            ],
            f"(what: [{CREATURE}, OneOf([BlockingWhat(This), BlockedByWhat(This)])])",
            "only_if: During(DeclareBlockers), ",
        )
    ],
    "{R}{R}, {T}: Target creature you control can't be blocked this turn. Destroy it and ~ at end of combat.": [
        activated(
            f"{mana('{R}{R}')}, Tap",
            [
                "Rules(rules: [Cant(what: Block(whom: [Among(Target(0))]))])",
                'Note(what: Target(0), slot: "it")',
                "Delayed(ability: (when: Step(step: EndCombat, whose: Players), "
                f"body: (effects: [Destroy(Each([{IT}, This]))])))",
            ],
            f"(what: [{CREATURE}, {MINE}])",
        )
    ],
    "At end of combat, put a paralyzation counter on each creature blocking or blocked by ~ and tap those creatures. Each "
    "of those creatures doesn't untap during its controller's untap step for as long as it has a paralyzation counter on "
    'it. Each of those creatures gains "{4}: Remove a paralyzation counter from ~."': [
        triggered(
            "Step(step: EndCombat, whose: Players)",
            [
                f'Note(what: All([{CREATURE}, OneOf([BlockingWhat(This), BlockedByWhat(This)])]), slot: "all")',
                put("paralyzation", ALL),
                f"Tap({ALL})",
                f'ForEach(what: {ALL}, slot: "one", do: [Rules(rules: [Cant(what: UntapInStep([Among({ONE})]))], '
                f'until: While(Is({ONE}, [HasCounter("paralyzation")])))])',
                lasting(
                    ALL,
                    "Gain(["
                    + activated(
                        mana("{4}"),
                        ['RemoveCounters(kind: "paralyzation", count: N(1), from: This)'],
                    )
                    + "])",
                    until="Forever",
                ),
            ],
        )
    ],
    # ---- Pumps ----
    "At the beginning of each combat, until end of turn, each other creature you control gets +1/+1 if it has flying, +1/+1 "
    "if it has first strike, and so on for double strike, deathtouch, haste, hexproof, indestructible, lifelink, menace, "
    "protection, reach, trample, vigilance, and partner.": [
        triggered(
            "Step(step: BeginCombat, whose: Players)",
            [
                f'ForEach(what: All([{CREATURE}, {MINE}, Other]), slot: "one", do: ['
                + lasting(ONE, boost(SO_MANY, SO_MANY))
                + "])"
            ],
        )
    ],
    '{B}: Until end of turn, ~ gains "Creatures dealt damage by ~ this turn can\'t be regenerated this turn."': [
        activated(
            mana("{B}"),
            [
                lasting(
                    "This",
                    f"Gain([Cant(what: BeRegenerated([{CREATURE}, "
                    "Happened(when: Damage(source: [This]), to: Other)]))])",
                )
            ],
        )
    ],
    "{1}{R}: ~ gets +2/+0 and gains flying. Its controller sacrifices it at the beginning of the next end step. Activate "
    "only once and only if you control a snow Mountain.": [
        activated(
            mana("{1}{R}"),
            [
                lasting("This", boost("N(2)"), "Gain([Keyword(Flying)])", until="Forever"),
                next_end("Sacrifice(who: Controller(This), what: [This])"),
            ],
            more='once: true, only_if: Exists([Subtype("Mountain"), Supertype(Snow), ControlledBy(You)]), ',
        )
    ],
    # ---- Auras and Equipment ----
    "When ~ dies, if it was a creature, return it to the battlefield. It's an Aura enchantment with enchant Forest you "
    "control and \"Enchanted Forest has '{T}: Add three mana of any one color. You get two rad counters.'\" ~ loses all other "
    "abilities.": [
        triggered(
            DIES,
            [
                back_as_aura(
                    'Subtype("Forest"), ControlledBy(You)',
                    f"Static(what: [{HOST}], does: [Gain(["
                    + activated(
                        "Tap",
                        [
                            "AddManaOf(choices: AnyColor, count: N(3), same: true)",
                            put("rad", "You", "N(2)"),
                        ],
                    )
                    + "])])",
                )
            ],
            more_=f"only_if: Is(Triggering, [{CREATURE}]), ",
        )
    ],
    "When ~ dies, return it to the battlefield. It's an Aura enchantment with enchant creature you control and \"{G}{W}: "
    'Enchanted creature gains indestructible until end of turn," and it loses all other abilities.': [
        triggered(
            DIES,
            [
                back_as_aura(
                    f"{CREATURE}, {MINE}",
                    activated(
                        mana("{G}{W}"),
                        [lasting("Host(This)", "Gain([Keyword(Indestructible)])")],
                    ),
                )
            ],
        )
    ],
    "When ~ dies, if it was a creature, return it to the battlefield. It's an Aura enchantment with enchant Forest you "
    "control and \"Enchanted Forest has '{T}: Add {G}{G}' and '{1}, {T}, Sacrifice ~: Create a tapped 4/4 green Troll "
    "Warrior creature token with trample.'\"": [
        triggered(
            DIES,
            [
                back_as_aura(
                    'Subtype("Forest"), ControlledBy(You)',
                    f"Static(what: [{HOST}], does: [Gain(["
                    + activated("Tap", ["AddMana([Green, Green])"])
                    + ", "
                    + activated(
                        f"{mana('{1}')}, Tap, Sacrifice(what: [This])",
                        [
                            f"Create(token: {token(4, 4, 'Green', 'Troll Warrior', 'Keyword(Trample)')}, tapped: true)"
                        ],
                    )
                    + "])])",
                ).replace("LoseAbilities, ", "")
            ],
            more_=f"only_if: Is(Triggering, [{CREATURE}]), ",
        )
    ],
    "Enchanted creature gets +0/+2 and can block creatures with landwalk abilities as though they didn't have those "
    "abilities.": [
        f"Static(what: [{HOST}], does: [{boost('N(0)', 'N(2)')}])",
        f"BlockAsThough(what: [{HOST}], whom: [], attackers: true, keyword: Landwalk, has: false)",
    ],
    "Enchanted creature doesn't untap during your untap step if ~ has a pupa counter on it.": [
        f'Cant(what: UntapInStep([{HOST}]), only_if: AllOf([TurnOf(You), Is(This, [HasCounter("pupa")])]))'
    ],
    "At the beginning of your upkeep, remove a pupa counter from ~. If you can't, sacrifice it, put a +1/+1 counter on "
    "enchanted creature, and that creature gains flying.": [
        triggered(
            UPKEEP,
            [
                when(
                    'Is(This, [HasCounter("pupa")])',
                    ['RemoveCounters(kind: "pupa", count: N(1), from: This)'],
                    [
                        'Note(what: Host(This), slot: "it")',
                        "Sacrifice(who: You, what: [This])",
                        put("+1/+1", IT),
                        lasting(IT, "Gain([Keyword(Flying)])", until="Forever"),
                    ],
                )
            ],
        )
    ],
    "Enchanted creature gets +3/+3 unless it shares a color with the most common color among all permanents or a color tied "
    "for most common.": [
        f"Static(what: [{HOST}], only_if: Not(@common), does: [{boost('N(3)', 'N(3)')}])"
    ],
    'Whenever a land you control enters, create a colorless Equipment artifact token named Rock with "Equipped creature has '
    "'{1}, {T}, Sacrifice Rock: ~ deals 2 damage to any target'\" and equip {1}.": [
        triggered(
            f"Moves(what: [{LAND}, {MINE}], to: Battlefield)",
            [
                'Create(token: New(name: "Rock", types: [Artifact], subtypes: ["Equipment"], abilities: ['
                f"Static(what: [{HOST}], does: [Gain(["
                + activated(
                    f"{mana('{1}')}, Tap, Sacrifice(what: [Among(Giver)])",
                    ["Damage(to: Target(0), amount: N(2))"],
                    "(what: [AnyTarget])",
                )
                + '])]), Named(word: Equip, cost: [Mana("{1}")])]))'
            ],
        )
    ],
    "Whenever enchanted creature blocks or becomes blocked by a creature with toughness 3 or less, destroy the other "
    "creature at end of combat. At the beginning of the next end step, if that creature was destroyed this way, put a "
    "+1/+1 counter on the first creature.": [
        triggered(
            f"AnyOf([Blocks(what: [{HOST}], whom: [Toughness(Le, N(3))], each: true), "
            f"BecomesBlocked(what: [{HOST}], by: [Toughness(Le, N(3))], each: true)])",
            [
                'Note(what: TriggeringOther, slot: "it")',
                'Note(what: Triggering, slot: "one")',
                "Delayed(ability: (when: Step(step: EndCombat, whose: Players), body: (effects: ["
                f'Destroy({IT}), ThisWay("gone"), '
                + when('Compare(Count(Slot("gone")), Ge, N(1))', [next_end(put("+1/+1", ONE))])
                + "])))",
            ],
        )
    ],
    # ---- Phasing ----
    "When ~ enters, untap all creatures, then those creatures phase out until ~ leaves the battlefield. Put a time counter "
    "on ~ for each creature that phased out this way.": [
        triggered(
            ENTERS,
            [
                f'Note(what: All([{CREATURE}]), slot: "all")',
                f"Untap({ALL})",
                f'Remember(slot: "many", value: Count({ALL}))',
                f"PhaseOutUntilLeaves(what: {ALL})",
                put(
                    "time",
                    "This",
                    f'Sum([Stored("many"), Times(-1, Count(All([{CREATURE}, Among({ALL})])))])',
                ),
            ],
        )
    ],
    # ---- Lands and mana ----
    "Whenever a land an opponent controls is tapped for mana, tap all lands that player controls that could produce any "
    "type of mana that land could produce.": [
        triggered(
            f"TappedForMana(what: [{LAND}, {THEIRS}])",
            [*(x.replace(HERS, "Controller(Triggering)") for x in SAME_MANA), f"Tap({ALL})"],
        )
    ],
    "{T}: Target land becomes a Plains or an Island until end of turn.": [
        activated(
            "Tap",
            [
                'ChooseWord(from: These([Subtype("Plains"), Subtype("Island")]), slot: "type")',
                lasting("Target(0)", 'ChosenType(slot: "type")'),
            ],
            f"(what: [{LAND}])",
        )
    ],
    "Whenever ~ deals combat damage to a player, you may choose any number of target lands you control and put an "
    "awakening counter on each of them. Each of those lands is an 8/8 green Elemental creature for as long as it has an "
    "awakening counter on it. They're still lands.": [
        triggered(
            "Damage(source: [This], to: [Player], combat: true)",
            [
                put("awakening", "Target(0)"),
                'ForEach(what: Target(0), slot: "one", do: ['
                + lasting(
                    ONE,
                    "CardTypes(types: [Creature], keep: true)",
                    'Subtypes(types: ["Elemental"], keep: true)',
                    "Colors(colors: [Green])",
                    "Base(power: N(8), toughness: N(8))",
                    until=f'While(Is({ONE}, [HasCounter("awakening")]))',
                )
                + "])",
            ],
            f"(what: [{LAND}, {MINE}], {MANY})",
        )
    ],
    # ---- Players ----
    "{1}: Draw a card. Gain control of ~ and put a -1/-1 counter on it. Only your opponents may activate this ability and "
    "only as a sorcery.": [
        activated(
            mana("{1}"),
            [
                "Draw(who: You)",
                lasting("This", "Control(You)", until="Forever"),
                put("-1/-1", "This"),
            ],
            more="anybody: true, sorcery_speed: true, only_if: Exists([This, ControlledBy(Opponents)]), ",
        )
    ],
    "~ can't attack or block, and its activated abilities can't be activated.": [
        "Cant(what: Attack(what: [This]))",
        "Cant(what: Block(what: [This]))",
        "Cant(what: Use(Abilities(of: [This], mana: true)))",
    ],
    "As ~ enters, choose left or right.": [
        f'Replace(would: Enter(), does: [First([{CHOOSE_WAY}, Link("way")])])'
    ],
    "When ~ enters and at the beginning of your upkeep, choose left or right.": [
        triggered(f"AnyOf([{ENTERS}, {UPKEEP}])", [CHOOSE_WAY, 'LinkAnew("way")'])
    ],
    "Each player may attack only the nearest opponent in the chosen direction and planeswalkers controlled by that "
    "opponent.": ONE_WAY,
    "Each player may attack only the nearest opponent in the last chosen direction and planeswalkers controlled by that "
    "opponent.": ONE_WAY,
    "At the beginning of each player's upkeep, that player may sacrifice a creature of their choice. If that player "
    "doesn't, they lose 5 life and you sacrifice ~.": [
        triggered(
            EACH_UPKEEP,
            [
                f"MayPay(who: {HERS}, cost: [Sacrifice(what: [{CREATURE}])], or_else: ["
                f"LoseLife(who: {HERS}, amount: N(5)), Sacrifice(who: You, what: [This])])"
            ],
        )
    ],
    "If you would begin your draw step, you may skip that step instead. If you do, you gain 2 life.": [
        "Replace(would: Step(step: Draw, whose: You), may: true, does: [Do([GainLife(who: You, amount: N(2))])])"
    ],
    # ---- Triggers ----
    "Room abilities of dungeons you own trigger an additional time.": [
        "TriggersAgain(of: [In(Command), Type(Dungeon), OwnedBy(You)])"
    ],
    "{2}, {T}: Choose another target creature you control. For as long as ~ remains tapped, if a triggered ability of that "
    "creature triggers, that ability triggers an additional time.": [
        activated(
            f"{mana('{2}')}, Tap",
            [
                "Rules(rules: [TriggersAgain(of: [Among(Target(0))])], until: While(Is(This, [Tapped])))"
            ],
            f"(what: [{CREATURE}, {MINE}, Other])",
        )
    ],
    # No card of this game assembles Contraptions, so there is nothing to replace. [CR 701.45]
    "If a Rigger you control would assemble a Contraption, it assembles two Contraptions instead.": [],
    # ---- Costs ----
    "The first activated ability you activate during your turn that targets a creature you control costs {2} less to "
    "activate.": [
        "CostChange(of: Abilities(activated_by: You, targets: [Type(Creature), ControlledBy(You)]), "
        'by: Less(mana: "{2}"), only_if: AllOf([TurnOf(You), Not(Happened(when: Targeted('
        "what: [Type(Creature), ControlledBy(You)], by: [In(Stack), ActivatedAbility, ControlledBy(You)]), during: Earlier))]))"
    ],
    "This spell costs {1} less to cast for each creature type among creatures you control. This effect can't reduce the "
    "amount of mana this spell costs by more than {5}.": [
        'CostChange(of: This, by: Less(mana: "{1}"), times: Min([N(5), '
        "CreatureTypesAmong(All([Type(Creature), ControlledBy(You)]))]))"
    ],
    "The first kicked spell you cast each turn costs {1} less to cast.": [
        'CostChange(of: Spells(cast_by: You, paid: "Kicker"), by: Less(mana: "{1}"), '
        'only_if: Not(Happened(when: Casts(who: You, what: [PaidFor("Kicker")]))))'
    ],
    "Companion — Each permanent card in your starting deck has an activated ability.": [
        "Companion(each: [OneOf([Type(Artifact), Type(Battle), Type(Creature), Type(Enchantment), Type(Land), "
        "Type(Planeswalker)])], is: [HasActivatedAbility()])"
    ],
}
#: "The most common color among all permanents", or one tied for that, is a color of what is enchanted.
AMONG_ALL = [f"Count(All([In(Battlefield), Color({c})]))" for c in COLORS]
COMMON = "AnyOf([{}])".format(
    ", ".join(
        f"AllOf([Is(Host(This), [Color({c})]), Compare({n}, Ge, Max([{', '.join(AMONG_ALL)}]))])"
        for c, n in zip(COLORS, AMONG_ALL, strict=True)
    )
)


@line_rule("|".join(map(re.escape, LINES)))
def whole(p: Parser, m: re.Match[str]) -> list[str]:
    return [a.replace("@common", COMMON) for a in LINES[m[0]]]
