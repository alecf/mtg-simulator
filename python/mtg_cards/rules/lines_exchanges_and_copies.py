"""Single cards once more, each from the whole of its line: exchanges, copies, what a player may cast from
among some cards, and what counts what was just done."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, line_rule, rule
from ..tucking import shuffled_in, tuck
from ..words import DIES, HITS
from .lines_counters_and_attached import (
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
)
from .single_returned_and_counters import token
from .single_revealed_and_exiled import Table, any_of, as_said, when

THEIRS = "ControlledBy(Opponents)"
STEP = "Step(step: {0}, whose: {1})"
MY_UPKEEP, MY_END, MY_COMBAT = (STEP.format(s, "You") for s in ("Upkeep", "End", "BeginCombat"))
ATTACKS = "Attacks(what: [This])"
YOU_ATTACK = "AttacksWith(who: You)"
STAY = ", until: Forever"
SECOND = "Compare(HowOften(when: Casts(who: You)), Eq, N(2))"
AURA_LIKE = "OneOf([Type(Enchantment), Type(Instant), Type(Sorcery)])"
ANY_NUMBER = "min: N(0), max: N(1000)"
HIS = 'ControlledBy(Slot("hit"))'
FREE = "paying: Some([])"
ANY_COLOR = (
    "AnyMana(of: Some(Spells(cast_by: Some(You), what: [Among(Now({0}))])), colors_only: true)"
)
TIME = 'HasCounter("time")'
THINGS = f"OneOf([Type(Artifact), {CREATURE}])"
SUSPENDED = f"Lasting(what: Those({IT}, [In(Exile), Not(Has(Suspend))]){STAY}, does: [Gain([Keyword(SuspendOnly)])])"
OWN = 'Those(Slot("own"), [In(Exile)])'
EXILE_BOTH = (
    'PutCounters(kind: "time", count: N(3), on: Slot("own")), Move(what: Target(0), to: Exile, slot: "other"), '
    'PutCounters(kind: "time", count: N(3), on: Those(Slot("other"), [In(Exile)])), '
    f'Note(what: Each([Slot("own"), Slot("other")]), slot: "it"), {SUSPENDED}'
)
FROM_FIELD = "Happened(when: Moves(from: Battlefield, to: Graveyard))"
FELL = f"All([{YARD}, {CREATURE}, {FROM_FIELD}])"


def times_x(do: str, slot: str) -> str:
    """One after the other, X times, with all that came of it in `slot`."""
    again = 'Compare(Stored("left"), Ge, N(1))'
    return (
        f'Note(what: Each([]), slot: "{slot}"), Remember(slot: "left", value: X), If(cond: {again}, then: ['
        f'Process(does: [{do}, Note(what: Each([Slot("{slot}"), Slot("one")]), slot: "{slot}"), '
        f'Remember(slot: "left", value: Sum([Stored("left"), N(-1)]))], again: {again})])'
    )


LINES: dict[str, list[str]] = {
    # Role Reversal
    "Exchange control of two target permanents that share a permanent type.": [
        "Spell(targets: [(what: []), (what: [Not(Among(Target(0))), SharesPermanentType(Target(0))])], "
        "effects: [ExchangeControl(what: Each([Target(0), Target(1)]))])"
    ],
    # Incinerator of the Guilty
    "Whenever ~ deals combat damage to a player, you may collect evidence X. When you do, ~ deals X damage to each creature and "
    "planeswalker that player controls.": [
        triggered(
            HITS,
            'Note(what: TriggeringOther, slot: "hit")',
            "MayPay(cost: [CollectEvidence(X)], choose_x: true, then: [Reflexive(x: X, body: (effects: ["
            f"Damage(to: All([OneOf([{CREATURE}, Type(Planeswalker)]), {HIS}]), amount: X)]))])",
        )
    ],
    # Eumidian Wastewaker
    "Whenever ~ attacks, you and defending player each discard a card or sacrifice a permanent. You draw a card for each land card put "
    "into a graveyard this way.": [
        triggered(
            ATTACKS,
            'Note(what: All([In(Graveyard), Type(Land)]), slot: "before")',
            # Both choose, in turn order, before anything goes. [CR 101.4]
            'Note(what: Each([]), slot: "all")',
            'ForEach(what: Each([You, Defender]), slot: "one", do: [Choose(who: Slot("one"), from: [OneOf(['
            'AllOf([In(Hand), OwnedBy(Slot("one"))]), AllOf([In(Battlefield), ControlledBy(Slot("one"))])])], slot: "it"), '
            'Note(what: Each([Slot("all"), Slot("it")]), slot: "all")])',
            # What is sacrificed doesn't see the other discard, as if it went at the same time.
            'Sacrifice(who: Each([You, Defender]), what: [Among(Slot("all"))], count: N(2))',
            'Discard(who: Each([You, Defender]), these: Slot("all"))',
            'Draw(who: You, count: Count(All([In(Graveyard), Type(Land), Not(Token), Not(Among(Slot("before")))])))',
        )
    ],
    # Obeka, Brute Chronologist
    "{T}: The player whose turn it is may end the turn.": [
        activated("Tap", f'Choose(from: [ActivePlayer], slot: "it"), May(who: {IT}, then: [EndTurn])')
    ],
    # Altaïr Ibn-La'Ahad
    "Whenever ~ attacks, exile up to one target Assassin creature card from your graveyard with a memory counter on it. Then for each "
    "creature card you own in exile with a memory counter on it, create a tapped and attacking token that's a copy of it. Exile those "
    "tokens at end of combat.": [
        triggered(
            ATTACKS,
            'Move(what: Target(0), to: Exile, slot: "it")',
            f'PutCounters(kind: "memory", on: Those({IT}, [In(Exile)]))',
            'Note(what: Each([]), slot: "all")',
            f'ForEach(what: All([In(Exile), OwnedBy(You), {CREATURE}, HasCounter("memory")]), slot: "card", do: ['
            'Create(token: CopyOf(of: Slot("card")), tapped: true, combat: Attacking(), slot: "made"), '
            'Note(what: Each([Slot("all"), Slot("made")]), slot: "all")])',
            'Delayed(next: true, ability: (when: Step(step: EndCombat, whose: Players), body: (effects: [Move(what: Slot("all"), to: Exile)])))',
            targets=f'(what: [{YARD}, {CREATURE}, Subtype("Assassin")], min: N(0))',
        )
    ],
    # Blood on the Snow
    "Then return a creature or planeswalker card with mana value X or less from your graveyard to the battlefield, where X is the amount "
    "of {S} spent to cast this spell.": [
        "Spell(effects: [Remember(slot: \"snow\", value: SpentFrom(of: This, from: [Supertype(Snow)])), "
        f"Choose(from: [{YARD}, OneOf([{CREATURE}, Type(Planeswalker)]), ManaValue(Le, Stored(\"snow\"))], slot: \"it\"), "
        f"Move(what: {IT}, to: Battlefield)])"
    ],
    # Chiss-Goria, Forge Tyrant
    "Whenever ~ attacks, exile the top five cards of your library. You may cast an artifact spell from among them this turn. If you do, "
    "it has affinity for artifacts.": [
        triggered(
            ATTACKS,
            'Move(what: Top(count: N(5)), to: Exile, slot: "it")',
            rules(
                f"MayPlay(what: Those({IT}, [Type(Artifact), Not(Type(Land))]), once: true)",
                f"AsCast(of: Spells(cast_by: Some(You), what: [Among(Now({IT})), Type(Artifact)], from: [Exile]), "
                "gain: [Gain([Named(word: Affinity, what: [Type(Artifact)])])])",
            ),
        )
    ],
    # Curse of Hospitality
    "Whenever a creature deals combat damage to enchanted player, that player exiles the top card of their library. Until end of turn, "
    "that creature's controller may play that card and they may spend mana as though it were mana of any color to cast that spell.": [
        triggered(
            f"Damage(source: [{CREATURE}], to: [Player, Among(Host(This))], combat: true)",
            'Move(what: Top(of: TriggeringOther), to: Exile, slot: "it")',
            f"Rules(who: Controller(Triggering), rules: [MayPlay(what: {IT}), {ANY_COLOR.format(IT)}])",
        )
    ],
    # Runadi, Behemoth Caller
    "Whenever you cast a creature spell with mana value 5 or greater, that creature enters with X additional +1/+1 counters on it, "
    "where X is its mana value minus 4.": [
        triggered(
            f"Casts(who: You, what: [{CREATURE}, ManaValue(Ge, N(5))])",
            'Remember(slot: "more", value: Sum([ManaValue(Triggering), N(-4)]))',
            'Rules(rules: [Replace(would: Enter(what: [Among(Now(Triggering))]), does: [Counters(kind: "+1/+1", '
            f'count: Stored("more"))])]{STAY})',
        )
    ],
    # Yidaro, Wandering Monster
    "When you cycle this card, shuffle it into your library from your graveyard. If you've cycled a card named ~ four or more times "
    "this game, put it onto the battlefield from your graveyard instead.": [
        triggered(
            "Does(act: Cycle, what: [This])",
            when(
                'Compare(SoFar(You, Cycled("Yidaro, Wandering Monster")), Ge, N(4))',
                ["Move(what: Those(Now(This), [In(Graveyard)]), to: Battlefield)"],
                [tuck("Those(Now(This), [In(Graveyard)])", "into your library"), "Shuffle()"],
            ),
        )
    ],
    # Deep-Cavern Bat
    "When ~ enters, look at target opponent's hand. You may exile a nonland card from it until ~ leaves the battlefield.": [
        triggered(
            ENTERS,
            "Reveal(what: All([In(Hand), OwnedBy(Target(0))]), to: You)",
            'Choose(from: [In(Hand), OwnedBy(Target(0)), Not(Type(Land))], min: N(0), slot: "it")',
            f"ExileUntilLeaves(what: {IT}, host: This)",
            targets="(what: [Opponent])",
        )
    ],
    # Jenson Carthalion, Druid Exile
    "Whenever you cast a multicolored spell, scry 1. If that spell was all colors, create a 4/4 white Angel creature token with flying "
    "and vigilance.": [
        triggered(
            "Casts(who: You, what: [Multicolored])",
            "Act(act: Scry)",
            when(
                "Is(Triggering, [ColorCount(Eq, N(5))])",
                [f"Create(token: {token(4, 4, 'White', 'Angel', 'Keyword(Flying)', 'Keyword(Vigilance)')})"],
            ),
        )
    ],
    # Amzu, Swarm's Hunger
    "Whenever one or more cards leave your graveyard, you may create a 1/1 black and green Insect creature token, then put a number of "
    "+1/+1 counters on it equal to the greatest mana value among those cards. Do this only once each turn.": [
        triggered(
            "Moves(what: [OwnedBy(You), Not(Token)], from: Graveyard)",
            'Remember(slot: "most", value: Highest(ManaValue, Triggering))',
            f"May(then: [Create(token: {token(1, 1, 'Black, Green', 'Insect')}, slot: \"made\"), "
            'PutCounters(kind: "+1/+1", count: Stored("most"), on: Slot("made"))])',
            more="together: true, do_once: true, ",
        )
    ],
    # Shiko and Narset, Unified
    "Whenever you cast your second spell each turn, copy that spell if it targets a permanent or player, and you may choose new targets "
    "for the copy. If you don't copy a spell this way, draw a card.": [
        triggered(
            "Casts(who: You)",
            when(
                "Is(Triggering, [Targets([OneOf([Player, In(Battlefield)])])])",
                ['Copy(what: Triggering, new_targets: true, slot: "copies")'],
                ["Draw(who: You)"],
            ),
            more=f"provided: {SECOND}, ",
        )
    ],
    # Parker Luck
    "At the beginning of your end step, two target players each reveal the top card of their library. They each lose life equal to the "
    "mana value of the card revealed by the other player. Then they each put the card they revealed into their hand.": [
        triggered(
            MY_END,
            'Note(what: Top(of: Target(0)), slot: "it")',
            f"Reveal(what: {IT})",
            f'LoseLife(who: Target(0), amount: ManaValue(Those({IT}, [Not(OwnedBy(Slot("them")))])))',
            f"Move(what: {IT}, to: Hand)",
            targets="(what: [Player], min: N(2), max: N(2))",
        )
    ],
    # Tasigur, the Golden Fang
    "{2}{G/U}{G/U}: Mill two cards, then return a nonland card of an opponent's choice from your graveyard to your hand.": [
        activated(
            'Mana("{2}{G/U}{G/U}")',
            "Mill(who: You, count: N(2))",
            'Choose(from: [Opponent], slot: "they")',
            f'Choose(who: Slot("they"), from: [{YARD}, Not(Type(Land))], slot: "it")',
            f"Move(what: {IT}, to: Hand)",
        )
    ],
    # Wedding Invitation
    "{T}, Sacrifice ~: Target creature can't be blocked this turn. If it's a Vampire, it also gains lifelink until end of turn.": [
        activated(
            "Tap, Sacrifice(what: [This])",
            rules("Cant(what: Block(whom: [Among(Target(0))]))"),
            when(
                'Is(Target(0), [Subtype("Vampire")])',
                ["Lasting(what: Target(0), does: [Gain([Keyword(Lifelink)])])"],
            ),
            targets=f"(what: [{CREATURE}])",
        )
    ],
    # Hidetsugu and Kairi
    "When ~ dies, exile the top card of your library. Target opponent loses life equal to its mana value. If it's an instant or sorcery "
    "card, you may cast it without paying its mana cost.": [
        triggered(
            DIES,
            'Move(what: Top(), to: Exile, slot: "it")',
            f"LoseLife(who: Target(0), amount: ManaValue({IT}))",
            when(some(f"Those({IT}, [In(Exile), {CARDS}])"), [f"CastFree(what: {IT}, only: [{CARDS}])"]),
            targets="(what: [Opponent])",
        )
    ],
    # Jaya's Phoenix
    "Whenever ~ deals combat damage to a player or planeswalker, copy the next loyalty ability you activate this turn when you activate "
    "it. You may choose new targets for the copy.": [
        triggered(
            "Damage(source: [This], to: [OneOf([Player, Type(Planeswalker)])], combat: true)",
            "Delayed(this_turn: true, next: true, ability: (when: Activates(who: You, loyalty: true), "
            "body: (effects: [Copy(what: TriggeringOther, new_targets: true)])))",
        )
    ],
    # Mirko, Obsessive Theorist
    "At the beginning of your end step, you may return target creature card with power less than ~'s from your graveyard to the "
    "battlefield with a finality counter on it.": [
        triggered(
            MY_END,
            'May(then: [Move(what: Target(0), to: Battlefield, counters: [("finality", N(1))])])',
            targets=f"(what: [{YARD}, {CREATURE}, Power(Lt, Power(This))])",
        )
    ],
    # Ebony Fly
    "{4}: Roll a d6. Until end of turn, you may have ~ become an X/X Insect artifact creature with flying, where X is the result.": [
        activated(
            'Mana("{4}")',
            'RollDice(sides: 6, slot: "roll")',
            "May(then: [Lasting(what: This, does: [CardTypes(types: [Artifact, Creature]), Subtypes(types: [\"Insect\"]), "
            'Base(power: Stored("roll"), toughness: Stored("roll")), Gain([Keyword(Flying)])])])',
        )
    ],
    # Nettling Nuisance
    'Whenever one or more Faeries you control deal combat damage to a player, that player creates a 4/2 red Pirate creature token with '
    '"This token can\'t block." The token is goaded for the rest of the game.': [
        triggered(
            f'Damage(source: [Subtype("Faerie"), {MINE}], to: [Player], combat: true)',
            f"Create(who: TriggeringOther, token: {token(4, 2, 'Red', 'Pirate', 'Cant(what: Block(what: [This]))')}, slot: \"made\")",
            f'Lasting(what: Slot("made"), does: [Goaded]{STAY})',
            more="together: true, ",
        )
    ],
    # Thorin, Mountain-king
    "When ~ enters, attach any number of target Equipment you control to target creature you control. When one or more Equipment become "
    "attached to that creature this way, that creature deals damage equal to its power to up to one target creature.": [
        triggered(
            ENTERS,
            'Note(what: Those(Target(0), [AttachedTo([Among(Target(1))])]), slot: "before")',
            "Attach(what: Target(0), to: Target(1))",
            when(
                some('Those(Target(0), [AttachedTo([Among(Target(1))]), Not(Among(Slot("before")))])'),
                [
                    'Note(what: Target(1), slot: "it")',
                    f"Reflexive(body: (targets: [(what: [{CREATURE}], min: N(0))], effects: ["
                    f"Damage(source: {IT}, to: Target(0), amount: Power({IT}))]))",
                ],
            ),
            targets=f'(what: [Subtype("Equipment"), {MINE}], {ANY_NUMBER}), (what: [{CREATURE}, {MINE}])',
        )
    ],
    # Opportunistic Dragon
    "When ~ enters, choose target Human or artifact an opponent controls. For as long as ~ remains on the battlefield, gain control of "
    "that permanent, it loses all abilities, and it can't attack or block.": [
        triggered(
            ENTERS,
            "Lasting(what: Target(0), does: [Control(You), LoseAbilities], until: While(Exists([This])))",
            "Rules(rules: [Cant(what: Attack(what: [Among(Target(0))])), Cant(what: Block(what: [Among(Target(0))]))], "
            "until: While(Exists([This])))",
            targets=f'(what: [OneOf([Subtype("Human"), Type(Artifact)]), {THEIRS}])',
        )
    ],
    # The Ruinous Powers
    "At the beginning of your upkeep, choose an opponent at random. Exile the top card of that player's library. Until end of turn, you "
    "may play that card and you may spend mana as though it were mana of any color to cast it. When you cast a spell this way, its owner "
    "loses life equal to its mana value.": [
        triggered(
            MY_UPKEEP,
            'Choose(from: [Opponent], random: true, slot: "they")',
            'Move(what: Top(of: Slot("they")), to: Exile, slot: "it")',
            rules(f"MayPlay(what: {IT})", ANY_COLOR.format(IT)),
            f"Delayed(this_turn: true, next: true, ability: (when: Casts(who: You, what: [CastFrom(Exile), Among(Now({IT}))]), "
            "body: (effects: [LoseLife(who: Owner(Triggering), amount: ManaValue(Triggering))])))",
        )
    ],
    # Tellah, Great Sage
    "Whenever you cast a noncreature spell, create a 1/1 colorless Hero creature token. If four or more mana was spent to cast that "
    "spell, draw two cards. If eight or more mana was spent to cast that spell, sacrifice ~ and it deals that much damage to each "
    "opponent.": [
        triggered(
            f"Casts(who: You, what: [Not({CREATURE})])",
            f"Create(token: {token(1, 1, '', 'Hero')})",
            when("Compare(SpentOn(Triggering), Ge, N(4))", ["Draw(who: You, count: N(2))"]),
            when(
                "Compare(SpentOn(Triggering), Ge, N(8))",
                ["Sacrifice(who: You, what: [This])", "Damage(to: Opponents, amount: SpentOn(Triggering))"],
            ),
        )
    ],
    # Cryptic Gateway
    "Tap two untapped creatures you control: You may put a creature card from your hand that shares a creature type with each creature "
    "tapped this way onto the battlefield.": [
        activated(
            f'TapUntapped(what: [{CREATURE}], slot: "a"), TapUntapped(what: [{CREATURE}], slot: "b")',
            f'Choose(from: [{HAND}, {CREATURE}, SharesCreatureType(PaidWith("a")), SharesCreatureType(PaidWith("b"))], min: N(0), slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
        )
    ],
    # Solitary Sanctuary
    "Whenever you tap an untapped creature an opponent controls, put a +1/+1 counter on target creature you control.": [
        triggered(
            f"Tapped(what: [{CREATURE}, {THEIRS}], by: Some(You))",
            'PutCounters(kind: "+1/+1", on: Target(0))',
            targets=f"(what: [{CREATURE}, {MINE}])",
        )
    ],
    # Angelic Aberration
    "When ~ enters, sacrifice any number of creatures each with base power or toughness 1 or less. Create that many 4/4 colorless "
    "Eldrazi Angel creature tokens with flying and vigilance.": [
        triggered(
            ENTERS,
            f"Choose(from: [{CREATURE}, {MINE}, OneOf([BasePower(Le, N(1)), BaseToughness(Le, N(1))])], {ANY_NUMBER}, slot: \"it\")",
            f'Sacrifice(who: You, what: [Among({IT})], count: N(1000), slot: "gone")',
            f"Create(count: Count(Slot(\"gone\")), token: {token(4, 4, '', 'Eldrazi Angel', 'Keyword(Flying)', 'Keyword(Vigilance)')})",
        )
    ],
    # Dyadrine, Synthesis Amalgam
    "~ enters with a number of +1/+1 counters on it equal to the amount of mana spent to cast it.": [
        'Replace(would: Enter(), does: [Counters(kind: "+1/+1", count: SpentOn(This))])'
    ],
    "Whenever you attack, you may remove a +1/+1 counter from each of two creatures you control. If you do, draw a card and create a "
    "2/2 colorless Robot artifact creature token.": [
        triggered(
            YOU_ATTACK,
            when(
                some(f'All([{CREATURE}, {MINE}, HasCounter("+1/+1")])', "N(2)"),
                [
                    f'May(then: [Choose(from: [{CREATURE}, {MINE}, HasCounter("+1/+1")], min: N(2), max: N(2), slot: "it"), '
                    f'RemoveCounters(kind: "+1/+1", count: N(1), from: {IT}), Draw(who: You), Create(token: '
                    'New(types: [Artifact, Creature], subtypes: ["Robot"], power: N(2), toughness: N(2)))])'
                ],
            ),
        )
    ],
    # Quintorius, Loremaster
    "{1}{R}{W}, {T}, Sacrifice a Spirit: Choose target card exiled with ~. You may cast that card this turn without paying its mana "
    "cost. If that spell would be put into a graveyard, put it on the bottom of its owner's library instead.": [
        activated(
            'Mana("{1}{R}{W}"), Tap, Sacrifice(what: [Subtype("Spirit")])',
            rules(f"MayPlay(what: Those(Target(0), [Not(Type(Land))]), {FREE})"),
            'Rules(rules: [Replace(would: Move(what: [Among(Now(Target(0)))], from: Stack, to: Graveyard), '
            f"does: [To(zone: Library, bottom: true)])]{STAY})",
            targets='(what: [In(Exile), Among(Linked("exiled"))])',
        )
    ],
    # Tangle Wire
    "At the beginning of each player's upkeep, that player taps an untapped artifact, creature, or land they control for each fade "
    "counter on ~.": [
        triggered(
            STEP.format("Upkeep", "Players"),
            f'Choose(who: TriggeringPlayer, from: [OneOf([Type(Artifact), {CREATURE}, Type(Land)]), ControlledBy(TriggeringPlayer), '
            'Untapped], min: Counters("fade", This), max: Counters("fade", This), slot: "it")',
            f"Tap({IT})",
        )
    ],
    # Ratonhnhaké꞉ton
    "As long as ~ hasn't dealt damage yet, it has hexproof and can't be blocked.": [
        "Static(what: [This], only_if: Is(This, [Not(HasDealtDamage)]), does: [Gain([Keyword(Hexproof), Cant(what: Block(whom: [This]))])])"
    ],
    "Whenever ~ deals combat damage to a player, create a 1/1 black Assassin creature token with menace. When you do, return target "
    "Equipment card from your graveyard to the battlefield, then attach it to that token.": [
        triggered(
            HITS,
            f"Create(token: {token(1, 1, 'Black', 'Assassin', 'Keyword(Menace)')}, slot: \"made\")",
            when(
                some('Slot("made")'),
                [
                    f'Reflexive(body: (targets: [(what: [{YARD}, Subtype("Equipment")])], effects: ['
                    f'Move(what: Target(0), to: Battlefield, slot: "it"), Attach(what: {IT}, to: Slot("made"))]))'
                ],
            ),
        )
    ],
    # Strago and Relm
    "{2}{R}, {T}: Target opponent exiles cards from the top of their library until they exile an instant, sorcery, or creature card. You "
    "may cast that card without paying its mana cost. If you cast a creature spell this way, it gains haste and \"At the beginning of the "
    'end step, sacrifice ~." Activate only as a sorcery.': [
        activated(
            'Mana("{2}{R}"), Tap',
            f'ExileUntil(who: Target(0), until: [OneOf([{CARDS}, {CREATURE}])], slot: "it", all: "rest")',
            f'CastFree(what: {IT}, slot: "cast")',
            f'Lasting(what: Those(Slot("cast"), [In(Stack), {CREATURE}]){STAY}, does: [Gain([Keyword(Haste), Triggered(when: '
            "Step(step: End, whose: Players), body: (effects: [Sacrifice(who: You, what: [This])]))])])",
            targets="(what: [Opponent])",
            more="sorcery_speed: true, ",
        )
    ],
    # Campsite Cuisine
    "Whenever you attack, you may sacrifice X Foods. When you do, up to X target attacking creatures each get +3/+3 and gain trample and "
    "indestructible until end of turn.": [
        triggered(
            YOU_ATTACK,
            'MayPay(cost: [Sacrifice(what: [Subtype("Food")], count: X)], choose_x: true, then: [Reflexive(x: X, body: ('
            f"targets: [(what: [{CREATURE}, Attacking], min: N(0), max: X)], effects: [Lasting(what: Target(0), does: ["
            "Boost(power: N(3), toughness: N(3)), Gain([Keyword(Trample), Keyword(Indestructible)])])]))])",
        )
    ],
    # Tom, Bert, and William
    "When ~ die, if they were a creature, return them to the battlefield. They're an artifact.": [
        triggered(
            DIES,
            'Move(what: Now(This), to: Battlefield, being: [CardTypes(types: [Artifact])])',
            more=f"only_if: Is(This, [{CREATURE}]), ",
        )
    ],
    # Jhoira's Timebug
    "{T}: Choose target permanent you control or suspended card you own. If that permanent or card has a time counter on it, you may "
    "remove a time counter from it or put another time counter on it.": [
        activated(
            "Tap",
            when(
                f"Is(Target(0), [{TIME}])",
                [
                    'May(then: [ChooseWord(from: Named(["remove", "put"]), slot: "way"), If(cond: Chose("way", "remove"), '
                    'then: [RemoveCounters(kind: "time", count: N(1), from: Target(0))], or_else: [PutCounters(kind: "time", on: Target(0))])])'
                ],
            ),
            targets=f"(what: [OneOf([AllOf([In(Battlefield), {MINE}]), AllOf([In(Exile), Has(Suspend), {TIME}, OwnedBy(You)])])])",
        )
    ],
    # Progenitor Exarch
    "When ~ enters, incubate 3 X times.": [
        triggered(ENTERS, times_x('Act(act: Incubate, count: N(3), slot: "one")', "all"))
    ],
    "{T}: Transform target Incubator token you control.": [
        activated("Tap", "Transform(Target(0))", targets=f'(what: [Token, Subtype("Incubator"), {MINE}])')
    ],
    # Narset, Enlightened Master
    "Whenever ~ attacks, exile the top four cards of your library. Until end of turn, you may cast noncreature spells from among those "
    "cards without paying their mana costs.": [
        triggered(
            ATTACKS,
            'Move(what: Top(count: N(4)), to: Exile, slot: "it")',
            rules(f"MayPlay(what: Those({IT}, [Not({CREATURE}), Not(Type(Land))]), {FREE})"),
        )
    ],
    # Bill the Pony
    "Sacrifice a Food: Until end of turn, target creature you control assigns combat damage equal to its toughness rather than its "
    "power.": [
        activated(
            'Sacrifice(what: [Subtype("Food")])',
            rules("UsesToughness(what: [Among(Target(0))], to: [AssignDamage])"),
            targets=f"(what: [{CREATURE}, {MINE}])",
        )
    ],
    # Gatewatch Beacon
    "Whenever a planeswalker you control enters, if ~ has loyalty counters on it, you may move a loyalty counter from ~ onto that "
    "planeswalker.": [
        triggered(
            f"Moves(what: [Type(Planeswalker), {MINE}], to: Battlefield)",
            'May(then: [MoveCounters(kind: "loyalty", count: N(1), from: This, onto: Triggering)])',
            more='only_if: Is(This, [HasCounter("loyalty")]), ',
        )
    ],
    # Myth Unbound
    "Your commander costs {1} less to cast for each time it's been cast from the command zone this game.": [
        'CostChange(of: Spells(what: [Commander, OwnedBy(You)]), by: Less(mana: "{1}"), times: TimesLed(Triggering))'
    ],
    "Whenever your commander is put into the command zone from anywhere, draw a card.": [
        triggered("Moves(what: [Commander, OwnedBy(You)], to: Command)", "Draw(who: You)")
    ],
    # The Ur-Sphinx
    "Whenever one or more Sphinxes you control attack, each player mills that many cards. For each player, you may cast a card that "
    "player milled this way without paying its mana cost.": [
        triggered(
            'AttacksWith(who: You, what: [Subtype("Sphinx")])',
            'Mill(who: Players, count: Count(Triggering), slot: "gone")',
            'ForEach(what: Players, slot: "one", do: [CastFree(what: Those(Slot("gone"), [OneOf([In(Graveyard), In(Exile)]), OwnedBy(Slot("one"))]))])',
        )
    ],
    # Ria Ivor, Bane of Bladehold
    "At the beginning of combat on your turn, the next time target creature would deal combat damage to one or more players this combat, "
    "prevent that damage. If damage is prevented this way, create that many 1/1 colorless Phyrexian Mite artifact creature tokens with "
    'toxic 1 and "This token can\'t block."': [
        triggered(
            MY_COMBAT,
            "Rules(until: EndOfCombat, rules: [Replace(would: Damage(by: [Among(Target(0))], to: [Player], combat: true), next: Time, "
            'does: [Prevent(None), Also([Create(count: Stored("prevented"), token: New(types: [Artifact, Creature], '
            'subtypes: ["Phyrexian", "Mite"], power: N(1), toughness: N(1), abilities: [Named(word: Toxic, n: N(1)), '
            "Cant(what: Block(what: [This]))]))])])])",
            targets=f"(what: [{CREATURE}])",
        )
    ],
    # Thran Turbine
    "At the beginning of your upkeep, you may add {C}{C}. This mana can't be spent to cast spells.": [
        triggered(
            MY_UPKEEP,
            "May(then: [AddManaOf(choices: These([Colorless]), count: N(2), only: [Except(Cast([]))])])",
        )
    ],
    # Sinister Concierge
    "When ~ dies, you may exile it and put three time counters on it. If you do, exile up to one target creature and put three time "
    "counters on it. Each card exiled this way that doesn't have suspend gains suspend.": [
        triggered(
            DIES,
            f'May(then: [Move(what: Now(This), to: Exile, slot: "own"), {when(some(OWN), [EXILE_BOTH])}])',
            targets=f"(what: [{CREATURE}], min: N(0))",
        )
    ],
    # Eye of the Storm
    "Whenever a player casts an instant or sorcery card, exile it. Then that player copies each instant or sorcery card exiled with ~. "
    "For each copy, the player may cast the copy without paying its mana cost.": [
        triggered(
            f"Casts(who: Players, what: [{CARDS}, Not(SpellCopy)])",
            'Move(what: Each([Triggering]), to: Exile, slot: "exiled")',
            'Link("exiled")',
            f'CopyCard(what: All([In(Exile), Among(Linked("exiled")), {CARDS}]), slot: "copies")',
            'CastFree(who: TriggeringPlayer, what: Slot("copies"), any_number: true)',
        )
    ],
    # Saruman of Many Colors
    "Ward—Discard an enchantment, instant, or sorcery card.": [
        f"Named(word: Ward, cost: [Discard(what: [In(Hand), {AURA_LIKE}])])"
    ],
    "Whenever you cast your second spell each turn, each opponent mills two cards. When one or more cards are milled this way, exile "
    "target enchantment, instant, or sorcery card with equal or lesser mana value than that spell from an opponent's graveyard. Copy the "
    "exiled card. You may cast the copy without paying its mana cost.": [
        triggered(
            "Casts(who: You)",
            'Remember(slot: "most", value: ManaValue(Triggering))',
            'Mill(who: Opponents, count: N(2), slot: "gone")',
            when(
                some('Slot("gone")'),
                [
                    f"Reflexive(body: (targets: [(what: [In(Graveyard), OwnedBy(Opponents), {AURA_LIKE}, "
                    'ManaValue(Le, Stored("most"))])], effects: [Move(what: Target(0), to: Exile, slot: "it"), '
                    f'CopyCard(what: Those({IT}, [In(Exile)]), slot: "copy"), CastFree(what: Slot("copy"))]))'
                ],
            ),
            more=f"provided: {SECOND}, ",
        )
    ],
    # Spawnsire of Ulamog
    "{20}: Cast any number of Eldrazi spells from among cards you own outside the game without paying their mana costs.": [
        activated(
            'Mana("{20}")',
            'CastFree(what: All([In(Outside), OwnedBy(You), Subtype("Eldrazi")]), any_number: true, only: [Subtype("Eldrazi")])',
        )
    ],
    # Gluttonous Hellkite
    "When you cast this spell, each player sacrifices X creatures. ~ enters with two +1/+1 counters on it for each creature sacrificed "
    "this way.": [
        triggered(
            "Casts(who: You, what: [This])",
            f'Sacrifice(who: Players, what: [{CREATURE}], count: XOf(Triggering), slot: "gone")',
            'Remember(slot: "more", value: Times(2, Count(Slot("gone"))))',
            'Rules(rules: [Replace(would: Enter(what: [Among(Now(Triggering))]), does: [Counters(kind: "+1/+1", '
            f'count: Stored("more"))])]{STAY})',
            more="zone: Stack, ",
        )
    ],
    # Intet, the Dreamer
    "Whenever ~ deals combat damage to a player, you may pay {2}{U}. If you do, exile the top card of your library face down. You may "
    "look at that card for as long as it remains exiled. You may play that card without paying its mana cost for as long as ~ remains on "
    "the battlefield.": [
        triggered(
            HITS,
            'MayPay(cost: [Mana("{2}{U}")], then: [Move(what: Top(), to: Exile, face_down: (), slot: "it"), '
            f"Rules(rules: [Shows(what: {IT}, to: You)]{STAY}), "
            f"Rules(rules: [MayPlay(what: {IT}, {FREE})], until: While(Exists([This])))])",
        )
    ],
    # Cloudspire Coordinator
    "{T}: Create X 1/1 colorless Pilot creature tokens, where X is the number of Mounts and/or Vehicles that entered the battlefield "
    'under your control this turn. The tokens have "This token saddles Mounts and crews Vehicles as though its power were 2 greater."': [
        activated(
            "Tap",
            'Create(count: HowOften(when: Moves(what: [OneOf([Subtype("Mount"), Subtype("Vehicle")]), '
            f"{MINE}], to: Battlefield)), token: {token(1, 1, '', 'Pilot', 'StrongerFor(to: [Crew, Saddle], by: N(2))')})",
        )
    ],
    # Lodestone Bauble
    "{1}, {T}, Sacrifice ~: Put up to four target basic land cards from a player's graveyard on top of their library in any order. That "
    "player draws a card at the beginning of the next turn's upkeep.": [
        activated(
            'Mana("{1}"), Tap, Sacrifice(what: [This])',
            'Note(what: Owner(Target(0)), slot: "they")',
            tuck("Target(0)", "on top of their library in any order"),
            'Delayed(next: true, ability: (when: Step(step: Upkeep, whose: Players), body: (effects: [Draw(who: Slot("they"))])))',
            targets="(what: [In(Graveyard), Type(Land), Supertype(Basic)], min: N(0), max: N(4), together: [SamePlayer])",
        )
    ],
    # Rosheen, Roaring Prophet
    "{T}: Reveal any number of cards with {X} in their mana cost in your hand. Add {C}{C} for each card revealed this way. Spend this "
    "mana only on costs that contain {X}.": [
        activated(
            "Tap",
            f'Choose(from: [{HAND}, HasX], {ANY_NUMBER}, slot: "it")',
            f"Reveal(what: {IT})",
            f"AddManaOf(choices: These([Colorless]), count: Times(2, Count({IT})), only: [ForX])",
        )
    ],
    # Gideon the Oathless
    "Whenever a creature an opponent controls enters, Gideon deals 1 damage to that player.": [
        triggered(
            f"Moves(what: [{CREATURE}, {THEIRS}], to: Battlefield)", "Damage(to: Controller(Triggering), amount: N(1))"
        )
    ],
    "Whenever an opponent activates a loyalty ability, Gideon deals 1 damage to that player.": [
        triggered("Activates(who: Opponents, loyalty: true)", "Damage(to: TriggeringPlayer, amount: N(1))")
    ],
    # Assimilation Aegis
    "Whenever ~ becomes attached to a creature, for as long as ~ remains attached to it, that creature becomes a copy of a creature card "
    "exiled with ~.": [
        triggered(
            f"Attached(what: [This], to: [{CREATURE}])",
            f'Choose(from: [In(Exile), {CREATURE}, Among(Linked("exiled"))], slot: "it")',
            f"BecomeCopy(what: TriggeringOther, of: {IT}, until: While(Exists([This, AttachedTo([Among(TriggeringOther)])])))",
        )
    ],
    # Blade of Shared Souls
    "Whenever ~ becomes attached to a creature, for as long as ~ remains attached to it, you may have that creature become a copy of "
    "another target creature you control.": [
        triggered(
            f"Attached(what: [This], to: [{CREATURE}])",
            "May(then: [BecomeCopy(what: TriggeringOther, of: Target(0), until: While(Exists([This, AttachedTo([Among(TriggeringOther)])])))])",
            targets=f"(what: [{CREATURE}, {MINE}, Not(Among(TriggeringOther))])",
        )
    ],
    # Faceless Haven
    "{S}{S}{S}: ~ becomes a 4/3 creature with vigilance and all creature types until end of turn. It's still a land.": [
        activated(
            'Mana("{S}{S}{S}")',
            "Lasting(what: This, does: [CardTypes(types: [Creature], keep: true), EverySubtype(Creature), "
            "Base(power: N(4), toughness: N(3)), Gain([Keyword(Vigilance)])])",
        )
    ],
    # Dargo, the Shipwrecker
    "As an additional cost to cast this spell, you may sacrifice any number of artifacts and/or creatures. This spell costs {2} less to "
    "cast for each permanent sacrificed this way and {2} less to cast for each other artifact or creature you've sacrificed this turn.": [
        f'AdditionalCost([Sacrifice(what: [{THINGS}], count: OrMore(N(0)), early: true, slot: "gone")])',
        'CostChange(of: This, by: Less(mana: "{2}"), times: Count(PaidWith("gone")))',
        f'CostChange(of: This, by: Less(mana: "{{2}}"), times: HowOften(when: Sacrifices(who: You, what: [{THINGS}])))',
    ],
    # Hunting Wilds
    "Search your library for up to two Forest cards, put them onto the battlefield tapped, then shuffle.": [
        'Spell(effects: [Search(what: [Subtype("Forest")], max: N(2), slot: "found"), '
        'Move(what: Slot("found"), to: Battlefield, tapped: true, slot: "forests"), Shuffle()])'
    ],
    "If this spell was kicked, untap all Forests put onto the battlefield this way. They become 3/3 green creatures with haste that are "
    "still lands.": [
        'Spell(effects: [If(cond: Paid("Kicker"), then: [Untap(Slot("forests")), Lasting(what: Slot("forests"), does: ['
        "CardTypes(types: [Creature], keep: true), Colors(colors: [Green]), Base(power: N(3), toughness: N(3)), "
        "Gain([Keyword(Haste)])], until: Forever)])])"
    ],
    # Soulfire Grand Master
    "{2}{U/R}{U/R}: The next time you cast an instant or sorcery spell from your hand this turn, put that card into your hand instead of "
    "into your graveyard as it resolves.": [
        activated(
            'Mana("{2}{U/R}{U/R}")',
            f"NextSpell(what: [{CARDS}, CastFrom(Hand)], rules: [Replace(would: Move(what: [Among({IT})], from: Stack, to: Graveyard, "
            "resolving: true), does: [To(zone: Hand)])])",
        )
    ],
    # Revivify
    "Roll a d20 and add the number of creature cards in your graveyard that were put there from the battlefield this turn.\n1—14 | Return "
    "all creature cards in your graveyard that were put there from the battlefield this turn to your hand.\n15+ | Return those cards from "
    "your graveyard to the battlefield.": [
        f"Spell(effects: [RollDice(sides: 20, plus: Some(Count({FELL})), slot: \"roll\"), "
        f'Table(of: Stored("roll"), rows: [(from: 1, to: 14, does: [Move(what: {FELL}, to: Hand)]), '
        f"(from: 15, does: [Move(what: {FELL}, to: Battlefield)])])])"
    ],
    # Savage Summoning
    "The next creature spell you cast this turn can be cast as though it had flash. That spell can't be countered. That creature enters "
    "with an additional +1/+1 counter on it.": [
        f"Spell(effects: [NextSpell(what: [{CREATURE}], does: [Gain([Replace(would: Enter(), does: [Counters(kind: \"+1/+1\")])])], "
        f'rules: [AsThoughFlash(of: Next(like: [{CREATURE}])), Cant(what: BeCountered([Among({IT})]))])])'
    ],
}  # fmt: skip


@line_rule(r"((?:.|\n)+)")
def whole_line(p: Parser, m: re.Match[str]) -> list[str]:
    if not (does := LINES.get(m[1])):
        raise Refused(m[1])
    p.x_said |= bool(re.search(r"\bX\b|amount of mana spent to cast it", m[1]))
    return does


PARTS: Table = {
    # Recommission
    "return target artifact or creature card with mana value 3 or less from your graveyard to the battlefield. If a creature enters this "
    "way, it enters with an additional +1/+1 counter on it": (
        "",
        [f"(what: [{YARD}, OneOf([Type(Artifact), {CREATURE}]), ManaValue(Le, N(3))])"],
        [
            f'Rules(rules: [Replace(would: Enter(what: [Among(Target(0)), {CREATURE}]), does: [Counters(kind: "+1/+1")])])',
            "Move(what: Target(0), to: Battlefield)",
        ],
    ),
    # What Must Be Done
    "return target historic permanent card from your graveyard to the battlefield. It enters with two additional +1/+1 counters on it if "
    "it's a creature": (
        "",
        [f"(what: [{YARD}, Historic, Not({CARDS})])"],
        [
            f'Rules(rules: [Replace(would: Enter(what: [Among(Target(0)), {CREATURE}]), does: [Counters(kind: "+1/+1", count: N(2))])])',
            "Move(what: Target(0), to: Battlefield)",
        ],
    ),
    # Spelltwine
    "exile target instant or sorcery card from your graveyard and target instant or sorcery card from an opponent's graveyard. Copy those "
    "cards. Cast the copies if able without paying their mana costs. Exile ~": (
        "",
        [f"(what: [{YARD}, {CARDS}])", f"(what: [In(Graveyard), OwnedBy(Opponents), {CARDS}])"],
        [
            'Move(what: Each([Target(0), Target(1)]), to: Exile, slot: "it")',
            f'CopyCard(what: Those({IT}, [In(Exile)]), slot: "copies")',
            'CastFree(what: Slot("copies"), any_number: true, must: true)',
            "Move(what: This, to: Exile)",
        ],
    ),
    # Back for Seconds
    "return up to two target creature cards from your graveyard to your hand. If this spell was bargained, you may put one of those cards "
    "with mana value 4 or less onto the battlefield instead of putting it into your hand": (
        "",
        [f"(what: [{YARD}, {CREATURE}], min: N(0), max: N(2))"],
        [
            'Note(what: Each([]), slot: "one")',
            when(
                'Paid("Bargain")',
                [
                    'Choose(from: [In(Graveyard), Among(Target(0)), ManaValue(Le, N(4))], min: N(0), slot: "one")',
                    'Move(what: Slot("one"), to: Battlefield)',
                ],
            ),
            'Move(what: Those(Target(0), [Not(Among(Slot("one")))]), to: Hand)',
        ],
    ),
    # Valgavoth's Onslaught
    "manifest dread X times, then put X +1/+1 counters on each of those creatures": (
        "",
        [],
        [
            times_x('Act(act: ManifestDread, slot: "one")', "all"),
            'PutCounters(kind: "+1/+1", count: X, on: Slot("all"))',
        ],
    ),
    # Domineering Will
    "target player gains control of up to three target nonattacking creatures until end of turn. Untap those creatures. They block this "
    "turn if able": (
        "",
        ["(what: [Player])", f"(what: [{CREATURE}, Not(Attacking)], min: N(0), max: N(3))"],
        [
            "Lasting(what: Target(1), does: [Control(Target(0))])",
            "Untap(Target(1))",
            rules("Must(what: Block(what: [Among(Target(1))]))"),
        ],
    ),
    # You Look Upon the Tarrasque
    "prevent all combat damage that would be dealt to you and creatures you control this turn": (
        "",
        [],
        [
            rules(
                f"Replace(would: Damage(to: [OneOf([AllOf([Player, Among(You)]), AllOf([Not(Player), {CREATURE}, {MINE}])])], combat: true), "
                "does: [Prevent(None)])"
            )
        ],
    ),
    "target creature gets +5/+5 and gains indestructible until end of turn. All creatures your opponents control able to block that "
    "creature this turn do so": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            "Lasting(what: Target(0), does: [Boost(power: N(5), toughness: N(5)), Gain([Keyword(Indestructible)])])",
            rules(f"Must(what: Block(what: [{CREATURE}, {THEIRS}], whom: [Among(Target(0))]))"),
        ],
    ),
    # Burning Curiosity
    "exile the top two cards of your library. If this spell's additional cost was paid, exile the top three cards instead. Until the end "
    "of your next turn, you may play those cards": (
        "",
        [],
        [
            'Move(what: Top(count: If(Paid("extra"), N(3), N(2))), to: Exile, slot: "it")',
            rules(f"MayPlay(what: {IT})", more=", until: EndOfNextTurn(You)"),
        ],
    ),
    # The Eagles Are Coming!
    "choose target creature you own. If this spell was kicked, instead choose any number of target creatures you own. Return each chosen "
    "creature to your hand. At the beginning of the next upkeep, create a 4/4 white Bird Soldier creature token with flying for each "
    "creature returned to your hand this way": (
        "",
        [f'(what: [{CREATURE}, OwnedBy(You)], min: If(Paid("Kicker"), N(0), N(1)), max: If(Paid("Kicker"), N(1000), N(1)))'],
        [
            'Move(what: Target(0), to: Hand, slot: "back")',
            'Remember(slot: "n", value: Count(Those(Slot("back"), [In(Hand)])))',
            "Delayed(next: true, ability: (when: Step(step: Upkeep, whose: Players), body: (effects: ["
            f"Create(count: Stored(\"n\"), token: {token(4, 4, 'White', 'Bird Soldier', 'Keyword(Flying)')})])))",
        ],
    ),
    # This Is How It Ends
    "target creature's owner shuffles it into their library, then faces a villainous choice — They lose 5 life, or they shuffle another "
    "creature they own into their library": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            'Note(what: Owner(Target(0)), slot: "owner")',
            *shuffled_in("Target(0)", 'Slot("owner")'),
            'VillainousChoice(who: Slot("owner"), slot: "they", options: [[LoseLife(who: Slot("they"), amount: N(5))], ['
            f'Choose(who: Slot("they"), from: [{CREATURE}, OwnedBy(Slot("they"))], slot: "it"), '
            + tuck(IT, "into their library") + ', Shuffle(who: Slot("they"))]])',
        ],
    ),
    # Anchor to Reality
    "search your library for an Equipment or Vehicle card, put that card onto the battlefield, then shuffle. If it has mana value less "
    "than the sacrificed permanent's mana value, scry 2": (
        "",
        [],
        [
            'Search(what: [OneOf([Subtype("Equipment"), Subtype("Vehicle")])], slot: "it")',
            f"Move(what: {IT}, to: Battlefield)",
            "Shuffle()",
            when(
                f'AllOf([{some(IT)}, Compare(ManaValue({IT}), Lt, ManaValue(Slot("sacrificed")))])',
                ["Act(act: Scry, count: N(2))"],
            ),
        ],
    ),
    # The Wedding of River Song
    "draw two cards, then you may exile a nonland card from your hand with a number of time counters on it equal to its mana value. Then "
    "target opponent does the same. Cards exiled this way that don't have suspend gain suspend": (
        "",
        ["(what: [Opponent])"],
        [
            "Draw(who: You, count: N(2))",
            f'Choose(from: [{HAND}, Not(Type(Land))], min: N(0), slot: "own")',
            'Move(what: Slot("own"), to: Exile, slot: "own there")',
            'PutCounters(kind: "time", count: ManaValue(Slot("own there")), on: Slot("own there"))',
            "Draw(who: Target(0), count: N(2))",
            'Choose(who: Target(0), from: [In(Hand), OwnedBy(Target(0)), Not(Type(Land))], min: N(0), slot: "other")',
            'Move(what: Slot("other"), to: Exile, slot: "other there")',
            'PutCounters(kind: "time", count: ManaValue(Slot("other there")), on: Slot("other there"))',
            'Note(what: Each([Slot("own there"), Slot("other there")]), slot: "it")',
            SUSPENDED,
        ],
    ),
    # Surgical Extraction
    "choose target card in a graveyard other than a basic land card. Search its owner's graveyard, hand, and library for any number of "
    "cards with the same name as that card and exile them. Then that player shuffles": (
        "",
        ["(what: [In(Graveyard), Not(AllOf([Type(Land), Supertype(Basic)]))])"],
        [
            "Search(of: Owner(Target(0)), zones: [Library, Graveyard, Hand], what: [NameOf(Target(0))], max: N(999), up_to: true, slot: \"it\")",
            f"Move(what: {IT}, to: Exile)",
            "Shuffle(who: Owner(Target(0)))",
        ],
    ),
}  # fmt: skip


@rule(any_of(PARTS))
def part(t: Text, m: re.Match[str]) -> list[str]:
    if re.search(r"\bX\b", m[1]):
        t.cards.x_said = True
    if sacrificed := re.search(r"the sacrificed permanent's mana value", m[1]):
        t.value(sacrificed[0])  # So that the cost says which one that was.
    return as_said(PARTS, t, m)
