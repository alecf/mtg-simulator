"""Whole lines of the most played cards that no other rule reads, word for word, with what they are.

`LINES` has a line as it is written on the card (`~` is its name) with its abilities; `CLAUSES` a part
of an effect, without its last full stop, with the targets that it announces and what it does.
Everything here fits exactly one text, so nothing is ever read into it that isn't there.
"""

from __future__ import annotations

import re

from mtg_cards.parse import Parser, Refused, Text, line_rule, rule

ALL = "N(1000)"
TURN = "until: EndOfTurn"
YOUR_HAND = "In(Hand), OwnedBy(You)"
YOUR_YARD = "In(Graveyard), OwnedBy(You)"
INSTANT = "OneOf([Type(Instant), Type(Sorcery)])"
MORE_LANDS = (
    "Exists([Opponent, Controls([Type(Land)], Gt, Count(All([Type(Land), ControlledBy(You)])))])"
)
FIVE = "Type(Artifact), Type(Creature), Type(Enchantment), Type(Land), Type(Planeswalker)"


def empty(slot: str) -> str:
    return f'Note(what: Each([]), slot: "{slot}")'


def also(slot: str, what: str) -> str:
    """One more in this slot."""
    return f'Note(what: Each([Slot("{slot}"), {what}]), slot: "{slot}")'


def some(slot: str) -> str:
    return f'Compare(Count(Slot("{slot}")), Ge, N(1))'


def triggered(when: str, *does: str, targets: str = "", more: str = "") -> str:
    aims = f"targets: [{targets}], " if targets else ""
    return f"Triggered(when: {when}, {more}body: ({aims}effects: [{', '.join(does)}]))"


def activated(cost: str, *does: str, targets: str = "", more: str = "") -> str:
    aims = f"targets: [{targets}], " if targets else ""
    return f"Activated(cost: [{cost}], {more}body: ({aims}effects: [{', '.join(does)}]))"


ENTERS = "Moves(what: [This], to: Battlefield)"
SLOW = "sorcery_speed: true, "
UPKEEP = "Step(step: Upkeep, whose: You)"
CAST = f"Casts(who: You, what: [{INSTANT}])"

# Buying the same land again: for Claim Jumper.
_PLAINS = (
    'Search(what: [Subtype("Plains")], reveal: false, slot: "it"), '
    'Move(what: Slot("it"), to: Battlefield, tapped: true), Remember(slot: "searched", value: N(1))'
)

LINES: dict[str, list[str]] = {
    # Syr Konrad, the Grim
    "Whenever another creature dies, or a creature card is put into a graveyard from anywhere other than the "
    "battlefield, or a creature card leaves your graveyard, ~ deals 1 damage to each opponent.": [
        triggered(
            "AnyOf([Moves(what: [Type(Creature), Other], from: Battlefield, to: Graveyard), "
            + ", ".join(
                # The copy of a spell isn't a card. [CR 111.7]
                f"Moves(what: [Type(Creature), Not(SpellCopy)], from: {z}, to: Graveyard)"
                for z in ("Library", "Hand", "Stack", "Exile", "Command")
            )
            + ", Moves(what: [Type(Creature), OwnedBy(You)], from: Graveyard)])",
            "Damage(to: Opponents, amount: N(1))",
        )
    ],
    # Braids, Arisen Nightmare
    "At the beginning of your end step, you may sacrifice an artifact, creature, enchantment, land, or "
    "planeswalker. If you do, each opponent may sacrifice a permanent of their choice that shares a card type "
    "with it. For each opponent who doesn't, that player loses 2 life and you draw a card.": [
        triggered(
            "Step(step: End, whose: You)",
            f'MayPay(cost: [Sacrifice(what: [OneOf([{FIVE}])], slot: "it")], then: ['
            + ", ".join(
                [
                    empty("given"),
                    empty("not"),
                    'ForEach(what: Opponents, slot: "p", do: [Choose(who: Slot("p"), from: '
                    '[ControlledBy(Slot("p")), SharesCardType(Slot("it"))], min: N(0), slot: "one"), '
                    f"If(cond: {some('one')}, then: [{also('given', 'Slot("one")')}], "
                    f"or_else: [{also('not', 'Slot("p")')}])])",
                    f'Sacrifice(who: Opponents, what: [Among(Slot("given"))], count: {ALL})',
                    # All of them lose it at the same time. [CR 608.2f]
                    'LoseLife(who: Slot("not"), amount: N(2))',
                    'Draw(who: You, count: Count(Slot("not")))',
                ]
            )
            + "])",
        )
    ],
    # Dauthi Voidwalker
    "{T}, Sacrifice ~: Choose an exiled card an opponent owns with a void counter on it. You may play it this "
    "turn without paying its mana cost.": [
        activated(
            "Tap, Sacrifice(what: [This])",
            'Choose(from: [In(Exile), OwnedBy(Opponents), HasCounter("void")], slot: "it")',
            'Rules(rules: [MayPlay(what: Slot("it"), paying: [])])',
        )
    ],
    # Thassa's Oracle
    "When ~ enters, look at the top X cards of your library, where X is your devotion to blue. Put up to one of "
    "them on top of your library and the rest on the bottom of your library in a random order. If X is greater "
    "than or equal to the number of cards in your library, you win the game.": [
        triggered(
            ENTERS,
            'Remember(slot: "x", value: Devotion(to: [Blue]))',
            'Note(what: Top(count: Stored("x")), slot: "seen")',
            'Reveal(what: Slot("seen"), to: You)',
            'Choose(from: [In(Library), Among(Slot("seen"))], min: N(0), slot: "kept")',
            'Move(what: Those(Slot("seen"), [Not(Among(Slot("kept")))]), to: Library, bottom: true, random: true)',
            'If(cond: Compare(Stored("x"), Ge, CardsIn(Library, You)), then: [WinGame(You)])',
        )
    ],
    # Commander's Plate
    "Equipped creature gets +3/+3 and has protection from each color that's not in your commander's color identity.": [
        "Static(what: [Among(Host(This))], does: [Boost(power: N(3), toughness: N(3)), "
        "Gain([Named(word: Protection, what: [OutsideIdentity])])])"
    ],
    # Nesting Grounds
    "{1}, {T}: Move a counter from target permanent you control onto a second target permanent. Activate only as "
    "a sorcery.": [
        activated(
            'Mana("{1}"), Tap',
            "MoveCounters(count: N(1), from: Target(0), onto: Target(1))",
            targets="(what: [ControlledBy(You)]), (what: [Not(Among(Target(0)))])",
            more=SLOW,
        )
    ],
    # Conduit of Worlds
    "{T}: Choose target nonland permanent card in your graveyard. If you haven't cast a spell this turn, you may "
    "cast that card. If you do, you can't cast additional spells this turn. Activate only as a sorcery.": [
        activated(
            "Tap",
            "If(cond: Compare(HowOften(when: Casts(who: You)), Eq, N(0)), then: ["
            'CastPaying(what: Target(0), slot: "cast"), '
            f"If(cond: {some('cast')}, then: [Rules(rules: [Cant(what: Use(Spells(cast_by: You)))])])])",
            targets=f"(what: [OneOf([Type(Artifact), Type(Battle), Type(Creature), Type(Enchantment), "
            f"Type(Planeswalker)]), Not(Type(Land)), {YOUR_YARD}])",
            more=SLOW,
        )
    ],
    # Opal Palace
    "{1}, {T}: Add one mana of any color in your commander's color identity. If you spend this mana to cast your "
    "commander, it enters with a number of additional +1/+1 counters on it equal to the number of times it's been "
    "cast from the command zone this game.": [
        activated(
            'Mana("{1}"), Tap',
            "AddManaOf(choices: CommanderIdentity, when_spent: (at_once: true, on: Cast([Commander, OwnedBy(You)]), "
            # One after another, as what the spell gets knows no numbers from here.
            'body: (effects: [Remember(slot: "left", value: TimesLed(Triggering)), '
            'If(cond: Compare(Stored("left"), Ge, N(1)), then: [Process(does: [Lasting(until: Forever, '
            'what: Triggering, does: [Gain([Replace(would: Enter(), does: [Counters(kind: "+1/+1")])])]), '
            'Remember(slot: "left", value: Sum([Stored("left"), N(-1)]))], '
            'again: Compare(Stored("left"), Ge, N(1)))])])))',
        )
    ],
    # Spelunking
    "When ~ enters, draw a card, then you may put a land card from your hand onto the battlefield. If you put a "
    "Cave onto the battlefield this way, you gain 4 life.": [
        triggered(
            ENTERS,
            "Draw(who: You)",
            f'Choose(from: [Type(Land), {YOUR_HAND}], min: N(0), slot: "it")',
            'Move(what: Slot("it"), to: Battlefield, slot: "put")',
            'If(cond: Is(Slot("put"), [Subtype("Cave")]), then: [GainLife(who: You, amount: N(4))])',
        )
    ],
    # Myr Battlesphere
    "Whenever ~ attacks, you may tap X untapped Myr you control. If you do, ~ gets +X/+0 until end of turn and "
    "deals X damage to the player or planeswalker it's attacking.": [
        triggered(
            "Attacks(what: [This])",
            f'Choose(from: [Subtype("Myr"), Untapped, ControlledBy(You)], min: N(0), max: {ALL}, slot: "tapped")',
            'Tap(Slot("tapped"))',
            f'If(cond: {some("tapped")}, then: [Lasting(what: This, does: [Boost(power: Count(Slot("tapped")))]), '
            'Damage(to: Those(WhomAttacked(This), [OneOf([Player, Type(Planeswalker)])]), amount: Count(Slot("tapped")))])',
        )
    ],
    # Moraug, Fury of Akoum
    "Whenever a land you control enters, if it's your main phase, there's an additional combat phase after this "
    "phase. At the beginning of that combat, untap all creatures you control.": [
        triggered(
            "Moves(what: [Type(Land), ControlledBy(You)], to: Battlefield)",
            "Extra(what: [Combat], with: [(when: Step(step: BeginCombat, whose: You), "
            "body: (effects: [Untap(All([Type(Creature), ControlledBy(You)]))]))])",
            more="only_if: AllOf([TurnOf(You), AnyOf([During(PrecombatMain), During(PostcombatMain)])]), ",
        )
    ],
    # Combat Celebrant
    "If ~ hasn't been exerted this turn, you may exert it as it attacks. When you do, untap all other creatures you "
    "control and after this phase, there is an additional combat phase.": [
        "MayAsAttacks(cost: [Exert], only_if: Not(Happened(when: Does(act: Exert, what: [This]))), body: (effects: ["
        "Untap(All([Type(Creature), Other, ControlledBy(You)])), Extra(what: [Combat])]))"
    ],
    # Kodama of the East Tree
    "Whenever another permanent you control enters, if it wasn't put onto the battlefield with this ability, you may "
    "put a permanent card with equal or lesser mana value from your hand onto the battlefield.": [
        triggered(
            "Moves(what: [Other, ControlledBy(You)], to: Battlefield)",
            "Choose(from: [OneOf([Type(Battle), " + FIVE + f"]), {YOUR_HAND}, "
            'ManaValue(Le, ManaValue(Triggering))], min: N(0), slot: "put")',
            'Link("put")',
            'Move(what: Slot("put"), to: Battlefield)',
            more='only_if: Not(Is(Triggering, [Among(Now(Linked("put")))])), ',
        )
    ],
    # Alexios, Deimos of Kosmos
    "At the beginning of each player's upkeep, that player gains control of ~, untaps it, and puts a +1/+1 counter on "
    "it. It gains haste until end of turn.": [
        triggered(
            "Step(step: Upkeep, whose: Players)",
            'Note(what: TriggeringPlayer, slot: "p")',
            'Lasting(what: This, does: [Control(Slot("p"))], until: Forever)',
            "Untap(This)",
            'PutCounters(kind: "+1/+1", on: This)',
            "Lasting(what: This, does: [Gain([Keyword(Haste)])])",
        )
    ],
    # Baral, Chief of Compliance
    "Whenever a spell or ability you control counters a spell, you may draw a card. If you do, discard a card.": [
        triggered(
            "Countered(what: [Spell], by: You)",
            "May(then: [Draw(who: You), Discard(who: You)])",
        )
    ],
    # Carpet of Flowers
    "At the beginning of each of your main phases, if you haven't added mana with this ability this turn, you may add X "
    "mana of any one color, where X is the number of Islands target opponent controls.": [
        triggered(
            "AnyOf([Step(step: PrecombatMain, whose: You), Step(step: PostcombatMain, whose: You)])",
            "May(then: [AddManaOf(choices: AnyColor, same: true, "
            'count: Count(All([Subtype("Island"), ControlledBy(Target(0))])))])',
            targets="(what: [Opponent])",
            more="only_if: Compare(HowOften(when: AddsMana(who: You, what: [This])), Eq, N(0)), ",
        )
    ],
    # Thousand-Year Storm
    "Whenever you cast an instant or sorcery spell, copy it for each other instant and sorcery spell you've cast before "
    "it this turn. You may choose new targets for the copies.": [
        triggered(
            CAST,
            f"Copy(what: Triggering, count: EarlierCasts(of: Triggering, who: You, what: [{INSTANT}]), "
            "new_targets: true)",
        )
    ],
    # Brass's Tunnel-Grinder
    "When ~ enters, discard any number of cards, then draw that many cards plus one.": [
        triggered(
            ENTERS,
            f'Choose(from: [{YOUR_HAND}], min: N(0), max: {ALL}, slot: "it")',
            'Remember(slot: "many", value: Count(Slot("it")))',
            'Discard(who: You, these: Slot("it"))',
            'Draw(who: You, count: Sum([Stored("many"), N(1)]))',
        )
    ],
    "Whenever you cast a permanent spell using mana produced by ~, discover X, where X is that spell's mana value.": [
        triggered(
            f"Casts(who: You, what: [Not({INSTANT})])",
            "Act(act: Discover, count: ManaValue(Triggering))",
            more="provided: Compare(SpentFrom(of: Triggering, from: [This]), Ge, N(1)), ",
        )
    ],
    # Chainer, Nightmare Adept
    "Discard a card: You may cast a creature spell from your graveyard this turn. Activate only once each turn.": [
        activated(
            "Discard(what: [])",
            "Rules(rules: [MayPlayFrom(from: Graveyard, what: [Type(Creature), Not(Type(Land))], once: true)])",
            more="per_turn: 1, ",
        )
    ],
    "Whenever a nontoken creature you control enters, if you didn't cast it from your hand, it gains haste until your "
    "next turn.": [
        triggered(
            "Moves(what: [Type(Creature), Not(Token), ControlledBy(You)], to: Battlefield)",
            "Lasting(what: Triggering, does: [Gain([Keyword(Haste)])], until: NextTurn(You))",
            more="only_if: Not(Is(Triggering, [WasCast(You), WasCastFrom(Hand)])), ",
        )
    ],
    # Jaxis, the Troublemaker
    "{R}, {T}, Discard a card: Create a token that's a copy of another target creature you control. It gains haste and "
    '"When this token dies, draw a card." Sacrifice it at the beginning of the next end step. Activate only as a '
    "sorcery.": [
        activated(
            'Mana("{R}"), Tap, Discard(what: [])',
            'Create(token: CopyOf(of: Target(0)), slot: "made")',
            'Lasting(what: Slot("made"), does: [Gain([Keyword(Haste), Triggered(when: Moves(what: [This], '
            "from: Battlefield, to: Graveyard), body: (effects: [Draw(who: You)]))])], until: Forever)",
            "Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: ["
            # All of them, if something made more than one. [CR 614.1a]
            'Sacrifice(who: You, what: [Among(Slot("made"))], count: N(1000))])))',
            targets="(what: [Type(Creature), Other, ControlledBy(You)])",
            more=SLOW,
        )
    ],
    # The Eternal Wanderer
    "+1: Exile up to one target artifact or creature. Return that card to the battlefield under its owner's control at the "
    "beginning of that player's next end step.": [
        activated(
            "Loyalty(N(1))",
            'Move(what: Target(0), to: Exile, slot: "it")',
            'Delayed(ability: (when: Step(step: End, whose: Owner(Slot("it"))), body: (effects: ['
            'Move(what: Slot("it"), to: Battlefield, under: Owner)])))',
            targets="(what: [OneOf([Type(Artifact), Type(Creature)])], min: N(0), max: N(1))",
        )
    ],
    "−4: For each player, choose a creature that player controls. Each player sacrifices all creatures they control not "
    "chosen this way.": [
        activated(
            "Loyalty(N(-4))",
            empty("chosen"),
            'ForEach(what: Players, slot: "p", do: ['
            'Choose(from: [Type(Creature), ControlledBy(Slot("p"))], slot: "one"), '
            f"{also('chosen', 'Slot("one")')}])",
            f'Sacrifice(who: Players, what: [Type(Creature), Not(Among(Slot("chosen")))], count: {ALL})',
        )
    ],
    # Claim Jumper
    "When ~ enters, if an opponent controls more lands than you, you may search your library for a Plains card and put it "
    "onto the battlefield tapped. Then if an opponent controls more lands than you, repeat this process once. If you "
    "search your library this way, shuffle.": [
        triggered(
            ENTERS,
            'Remember(slot: "searched", value: N(0))',
            f"May(then: [{_PLAINS}])",
            f"If(cond: {MORE_LANDS}, then: [May(then: [{_PLAINS}])])",
            'If(cond: Compare(Stored("searched"), Eq, N(1)), then: [Shuffle()])',
            more=f"only_if: {MORE_LANDS}, ",
        )
    ],
    # Ainok Strike Leader
    "Whenever you attack with ~ and/or your commander, for each opponent, create a 1/1 red Goblin creature token that's "
    "tapped and attacking that player.": [
        triggered(
            "AttacksWith(who: You, what: [OneOf([This, AllOf([Commander, OwnedBy(You)])])])",
            'Create(token: New(colors: [Red], types: [Creature], subtypes: ["Goblin"], power: N(1), toughness: N(1)), '
            "tapped: true, combat: AttackingPlayers(Opponents))",
        )
    ],
    # Shark Typhoon
    "When you cycle this card, create an X/X blue Shark creature token with flying.": [
        triggered(
            "Does(act: Cycle, what: [This])",
            'Create(token: New(colors: [Blue], types: [Creature], subtypes: ["Shark"], power: TriggeringAmount, '
            "toughness: TriggeringAmount, abilities: [Keyword(Flying)]))",
        )
    ],
    # Others whose cycling cost has an X
    "When you cycle this card, destroy up to X target artifacts.": [
        triggered(
            "Does(act: Cycle, what: [This])",
            "Destroy(Target(0))",
            targets="(what: [Type(Artifact)], min: N(0), max: TriggeringAmount)",
        )
    ],
    "When you cycle this card, destroy up to one target artifact or enchantment with mana value X.": [
        triggered(
            "Does(act: Cycle, what: [This])",
            "Destroy(Target(0))",
            targets="(what: [OneOf([Type(Artifact), Type(Enchantment)]), ManaValue(Eq, TriggeringAmount)], "
            "min: N(0), max: N(1))",
        )
    ],
    # Trouble in Pairs
    "Whenever an opponent attacks you with two or more creatures, draws their second card each turn, or casts their second "
    "spell each turn, you draw a card.": [
        triggered("AttacksWith(who: Opponents, whom: [Among(You)], least: 2)", "Draw(who: You)"),
        triggered(
            "Draws(who: Opponents)",
            "Draw(who: You)",
            more="provided: Compare(HowOften(when: Draws(who: TriggeringPlayer)), Eq, N(2)), ",
        ),
        triggered(
            "Casts(who: Opponents)",
            "Draw(who: You)",
            more="provided: Compare(HowOften(when: Casts(who: TriggeringPlayer)), Eq, N(2)), ",
        ),
    ],
    # Agatha's Soul Cauldron
    "{T}: Exile target card from a graveyard. When a creature card is exiled this way, put a +1/+1 counter on target "
    "creature you control.": [
        activated(
            "Tap",
            'Move(what: Target(0), to: Exile, slot: "it")',
            'If(cond: Is(Slot("it"), [Type(Creature)]), then: [Reflexive(body: (targets: [(what: [Type(Creature), '
            'ControlledBy(You)])], effects: [PutCounters(kind: "+1/+1", on: Target(0))]))])',
            targets="(what: [In(Graveyard)])",
        )
    ],
    # Open the Way
    "X can't be greater than the number of players in the game.": [
        "AdditionalCost([XIs(Le, Count(Players))])"
    ],
}


@line_rule(r"(.+)")
def written_out(p: Parser, m: re.Match[str]) -> list[str]:
    if m[0] not in LINES:
        raise Refused(m[0])
    # As it enters, X is that of the spell it was. [CR 107.3m]
    start = f"Triggered(when: {ENTERS}, "
    p.x_said |= any(
        "XOf(" in a or (a.startswith(start) and re.search(r"min: X\b", a)) for a in LINES[m[0]]
    )
    return LINES[m[0]]


@line_rule(r"∞ — (.+)")
def infinity(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.186]"""
    return [f"Named(word: Infinity, ability: {a})" for a in p.inner(m[1])]


@line_rule(r"Equip commander (\S+)")
def equip_commander(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 702.6c]"""
    return [f'Named(word: Equip, what: [Commander], cost: [Mana("{m[1]}")])']


@line_rule(r"Cycling (\S*\{X\}\S*)")
def cycling_for_x(p: Parser, m: re.Match[str]) -> list[str]:
    """X is what the event of cycling is about as a number, for the ability that triggers on it."""
    if not re.search(r"^When you cycle this card, .*\bX\b", p.about, re.M):
        raise Refused(m[0])
    return [f'Named(word: Cycling, cost: [Mana("{m[1]}")])']


# ---- Parts of effects ----


def aim(*filters: str, more: str = "") -> str:
    return f"(what: [{', '.join(filters)}]{more})"


BACK = 'Slot("it")'
CLAUSES: dict[str, tuple[list[str], list[str]]] = {
    # Beseech the Mirror
    "search your library for a card, exile it face down, then shuffle. If this spell was bargained, you may cast the "
    "exiled card without paying its mana cost if that spell's mana value is 4 or less. Put the exiled card into your hand "
    "if it wasn't cast this way": (
        [],
        [
            'Search(slot: "it")',
            f'Move(what: {BACK}, to: Exile, face_down: (), slot: "it")',
            "Shuffle()",
            f'If(cond: Paid("Bargain"), then: [CastFree(what: {BACK}, only: [ManaValue(Le, N(4))])])',
            f"Move(what: Those({BACK}, [In(Exile)]), to: Hand)",
        ],
    ),
    # Promise of Loyalty
    "each player puts a vow counter on a creature they control and sacrifices the rest. Each of those creatures can't "
    "attack you or planeswalkers you control for as long as it has a vow counter on it": (
        [],
        [
            empty("kept"),
            'ForEach(what: Players, slot: "p", do: [Choose(who: Slot("p"), '
            'from: [Type(Creature), ControlledBy(Slot("p"))], slot: "one"), '
            f"{also('kept', 'Slot("one")')}])",
            'PutCounters(kind: "vow", on: Slot("kept"))',
            f'Sacrifice(who: Players, what: [Type(Creature), Not(Among(Slot("kept")))], count: {ALL})',
            'ForEach(what: Slot("kept"), slot: "one", do: [Rules(rules: [Cant(what: Attack(what: [Among(Slot("one"))], '
            "whom: Each([You, All([Type(Planeswalker), ControlledBy(You)])])))], "
            'until: While(Is(Slot("one"), [HasCounter("vow")])))])',
        ],
    ),
    # Tainted Pact
    "exile the top card of your library. You may put that card into your hand unless it has the same name as another card "
    "exiled this way. Repeat this process until you put a card into your hand or you exile two cards with the same name, "
    "whichever comes first": (
        [],
        [
            empty("gone"),
            'Process(does: [Remember(slot: "more", value: N(0)), Move(what: Top(), to: Exile, slot: "it"), '
            f'If(cond: AllOf([{some("it")}, Not(Is({BACK}, [NameOf(Slot("gone"))]))]), then: ['
            f"{also('gone', BACK)}, "
            f"May(then: [Move(what: {BACK}, to: Hand)], "
            'or_else: [Remember(slot: "more", value: N(1))])])], again: Compare(Stored("more"), Eq, N(1)))',
        ],
    ),
    # The Last Agni Kai
    "target creature you control fights target creature an opponent controls. If the creature the opponent controls is "
    "dealt excess damage this way, add that much {R}": (
        [
            aim("Type(Creature)", "ControlledBy(You)"),
            aim("Type(Creature)", "ControlledBy(Opponents)"),
        ],
        [
            'Remember(slot: "before", value: HowMuch(when: Excess(what: [Among(Target(1))])))',
            "Fight(Target(0), Target(1))",
            "AddManaOf(choices: These([Red]), count: Sum([HowMuch(when: Excess(what: [Among(Target(1))])), "
            'Times(-1, Stored("before"))]))',
        ],
    ),
    # Open the Way
    "reveal cards from the top of your library until you reveal X land cards. Put those land cards onto the battlefield "
    "tapped and the rest on the bottom of your library in a random order": (
        [],
        [
            'Note(what: TopUntil(what: [Type(Land)], count: X), slot: "shown")',
            'Reveal(what: Slot("shown"))',
            'Note(what: Those(Slot("shown"), [Type(Land)]), slot: "lands")',
            'Move(what: Slot("lands"), to: Battlefield, tapped: true)',
            'Move(what: Those(Slot("shown"), [Not(Among(Slot("lands")))]), to: Library, bottom: true, random: true)',
        ],
    ),
    # Mutational Advantage
    "permanents you control with counters on them gain hexproof and indestructible until end of turn. Prevent all damage "
    "that would be dealt to those permanents this turn": (
        [],
        [
            'Note(what: All([ControlledBy(You), HasCounter(None)]), slot: "those")',
            'Lasting(what: Slot("those"), does: [Gain([Keyword(Hexproof), Keyword(Indestructible)])])',
            'Rules(rules: [Replace(would: Damage(to: [Among(Slot("those"))]), does: [Prevent(None)])])',
        ],
    ),
    # The Soul Stone, The Mind Stone, and the others
    "harness ~": ([], ["Act(act: Harness, what: This)"]),
    # Resourceful Defense
    "move any number of counters from target permanent you control onto a second target permanent you control": (
        [aim("ControlledBy(You)"), aim("ControlledBy(You)", "Not(Among(Target(0)))")],
        [
            "MoveCounters(count: AllCounters(Target(0)), from: Target(0), onto: Target(1), up_to: true)"
        ],
    ),
    # Ashling, Flame Dancer
    "if this is the second time this ability has resolved this turn, ~ deals 2 damage to each opponent and each creature "
    "they control. If it's the third time, add {R}{R}{R}{R}": (
        [],
        [
            "If(cond: Compare(TimesResolved, Eq, N(2)), then: [Damage(to: Each([Opponents, All([Type(Creature), "
            "ControlledBy(Opponents)])]), amount: N(2))])",
            "If(cond: Compare(TimesResolved, Eq, N(3)), then: [AddMana([Red, Red, Red, Red])])",
        ],
    ),
}


@rule(r"(.+)")
def part_written_out(t: Text, m: re.Match[str]) -> list[str]:
    if m[0] not in CLAUSES:
        raise Refused(m[0])
    targets, does = CLAUSES[m[0]]
    if targets and t.targets:
        raise Refused(m[0])
    if any(re.search(r"\bX\b", s) for s in does):
        t.x()
    for s in targets:
        t.targets.append(s)
        t.players.append(s.startswith("(what: [Player") or s.startswith("(what: [Opponent"))
    return does
