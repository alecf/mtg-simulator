"""Whole lines of cards, word for word, where already the event, the cost, or what something is has no
rule of its own; and more effects that one card has."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, destroyed, line_rule, rule
from .choices_lone import Table, any_of, as_said, when
from .choices_single import look
from .choices_solo import token

CREATURE, LAND, MINE = "Type(Creature)", "Type(Land)", "ControlledBy(You)"
YARD, HAND = "In(Graveyard), OwnedBy(You)", "In(Hand), OwnedBy(You)"
CARDS = "OneOf([Type(Instant), Type(Sorcery)])"
HERS, IT, ALL, TOP = "TriggeringPlayer", 'Slot("it")', 'Slot("all")', 'Slot("top")'
EXILED = 'Linked("exiled")'
DIES = "Moves(what: [This], from: Battlefield, to: Graveyard)"
ENTERS = "Moves(what: [This], to: Battlefield)"
#: From wherever: a copy that is put onto the stack wasn't cast.
CAST = ", ".join(
    f"CastFrom({z})" for z in ("Hand", "Graveyard", "Exile", "Library", "Command", "Outside")
)
AT_END = "Step(step: End, whose: Players)"
ANY = "min: N(0), max: N(1000)"


def some(what: str, least: str = "N(1)") -> str:
    return f"Compare(Count({what}), Ge, {least})"


def one_more(slot: str, what: str) -> str:
    return f'Note(what: Each([Slot("{slot}"), {what}]), slot: "{slot}")'


def triggered(when: str, *does: str, targets: str = "", more: str = "") -> str:
    return (
        f"Triggered(when: {when}, {more}body: (targets: [{targets}], effects: [{', '.join(does)}]))"
    )


def activated(cost: str, *does: str, targets: str = "", more: str = "") -> str:
    return f"Activated(cost: [{cost}], {more}body: (targets: [{targets}], effects: [{', '.join(does)}]))"


def rules(*what: str, more: str = "") -> str:
    return f"Rules(rules: [{', '.join(what)}]{more})"


GOBLINESQUE = 'OneOf([Subtype("Zombie"), Subtype("Mutant")])'
ELEMENTAL = (
    'New(colors: [Red], types: [Creature], subtypes: ["Elemental"], power: N(0), toughness: N(0), '
    "abilities: [Keyword(Trample), Defines([Base(power: {0}, toughness: {0})])])"
)


def dressed(how: str, size: int, *more: str) -> str:
    """Timber Paladin with so many Auras on it."""
    gains = f", Gain([{', '.join(f'Keyword({k})' for k in more)}])" if more else ""
    return (
        f'Static(what: [This], only_if: Compare(Count(All([Subtype("Aura"), AttachedTo([This])])), {how}), '
        f"does: [Base(power: N({size}), toughness: N({size})){gains}])"
    )


LINES: dict[str, list[str]] = {
    # Firespout: one event if both were spent
    "~ deals 3 damage to each creature without flying if {R} was spent to cast this spell and 3 damage to each creature with flying if "
    "{G} was spent to cast this spell.": [
        "Spell(effects: [If(cond: Compare(ManaSpent(Red), Ge, N(1)), then: [Note(what: All([Type(Creature), Not(Has(Flying))]), "
        'slot: "hit")]), If(cond: Compare(ManaSpent(Green), Ge, N(1)), then: [Note(what: Each([Slot("hit"), '
        'All([Type(Creature), Has(Flying)])]), slot: "hit")]), Damage(to: Slot("hit"), amount: N(3))])'
    ],
    # Outpace Oblivion
    "{2}, Sacrifice ~: It deals 2 damage to each player who doesn't have max speed.": [
        'Activated(cost: [Mana("{2}"), Sacrifice(what: [This])], body: (effects: ['
        'ForEach(what: Players, slot: "p", do: [If(cond: Compare(Speed(Slot("p")), Lt, N(4)), then: ['
        'Note(what: Each([Slot("slow"), Slot("p")]), slot: "slow")])]), Damage(to: Slot("slow"), amount: N(2))]))'
    ],
    # Gul Dukat, Colonial Prefect
    "At the beginning of each end step, each opponent loses life equal to the life that player lost this turn. You gain life equal to the "
    "life lost this way.": [
        "Triggered(when: Step(step: End, whose: Players), body: (effects: ["
        'LoseLife(who: Opponents, amount: LifeLost(Slot("them")), slot: "all"), GainLife(who: You, amount: Stored("all"))]))'
    ],
    # The Ghoul, Gunslinger
    "Whenever ~ or another nontoken Zombie or Mutant you control dies, target player gets two rad counters. If that player is you, "
    "create a Treasure token.": [
        triggered(
            f"Moves(what: [OneOf([This, AllOf([Not(Token), {GOBLINESQUE}, {MINE}])])], from: Battlefield, to: Graveyard)",
            'PutCounters(kind: "rad", count: N(2), on: Target(0))',
            when("Is(Target(0), [Player, Among(You)])", ["Create(token: Named(Treasure))"]),
            targets="(what: [Player])",
        )
    ],
    # The Destined Thief
    "Whenever one or more creatures you control deal combat damage to one or more players, draw a card, then discard a card. If you "
    "have a full party, instead draw three cards.": [
        triggered(
            f"Damage(source: [{CREATURE}, {MINE}], to: [Player], combat_only: true)",
            when(
                "Compare(Party(You), Ge, N(4))",
                ["Draw(who: You, count: N(3))"],
                ["Draw(who: You)", "Discard(who: You, count: N(1))"],
            ),
            more="together: true, to_all: true, ",
        )
    ],
    # Ambitious Augmenter
    "When ~ dies, if it had one or more counters on it, create a 0/0 green and blue Fractal creature token, then put ~'s counters on "
    "that token.": [
        triggered(
            DIES,
            f'Create(token: {token(0, 0, "Green, Blue", "Fractal")}, slot: "made")',
            'SameCounters(of: This, on: Slot("made"))',
            more="only_if: Is(This, [HasCounter(None)]), ",
        )
    ],
    # Hand of Vecna
    "Equip—Pay 1 life for each card in your hand.": [
        "Named(word: Equip, cost: [Life(HandSize(You))])"
    ],
    # Undercellar Sweep
    "Whenever you attack, if you or a player you're attacking has the initiative, you create two 1/1 white Soldier creature tokens "
    "that are tapped and attacking.": [
        triggered(
            "AttacksWith(who: You)",
            f"Create(count: N(2), token: {token(1, 1, 'White', 'Soldier')}, tapped: true, combat: Attacking())",
            more="only_if: AnyOf([Is(You, [Player, Holds(Initiative)]), Exists([Player, Holds(Initiative), "
            "AttackedBy(You)])]), ",
        )
    ],
    # Mirror of Life Trapping
    "Whenever a creature enters, if it was cast, exile it, then return all other permanent cards exiled with ~ to the battlefield "
    "under their owners' control.": [
        triggered(
            f"Moves(what: [{CREATURE}], to: Battlefield)",
            f'Note(what: Those({EXILED}, [In(Exile), Not({CARDS})]), slot: "all")',
            'Move(what: Triggering, to: Exile, slot: "exiled")',
            'Link("exiled")',
            f"Move(what: {ALL}, to: Battlefield, under: Owner)",
            more=f"only_if: Is(Triggering, [OneOf([{CAST}])]), ",
        )
    ],
    # Creeping Inn
    "Whenever ~ attacks, you may exile a creature card from your graveyard. If you do, each opponent loses X life and you gain X "
    "life, where X is the number of creature cards exiled with ~.": [
        triggered(
            "Attacks(what: [This])",
            f'MayPay(cost: [Exile(what: [{YARD}, {CREATURE}], slot: "gone")], then: [Note(what: Now(Slot("gone")), slot: "exiled"), Link("exiled"), '
            f'Remember(slot: "many", value: Count(Those({EXILED}, [In(Exile), {CREATURE}]))), '
            'LoseLife(who: Opponents, amount: Stored("many")), GainLife(who: You, amount: Stored("many"))])',
        )
    ],
    # Lynde, Cheerful Tormentor
    "Whenever a Curse is put into your graveyard from the battlefield, return it to the battlefield attached to you at the beginning "
    "of the next end step.": [
        triggered(
            'Moves(what: [Subtype("Curse"), OwnedBy(You)], from: Battlefield, to: Graveyard)',
            'Note(what: Now(Triggering), slot: "it")',
            f"Delayed(ability: (when: {AT_END}, body: (effects: [Move(what: Those({IT}, [In(Graveyard)]), to: Battlefield, "
            "attached: You)])))",
        )
    ],
    "At the beginning of your upkeep, you may attach a Curse attached to you to one of your opponents. If you do, draw two cards.": [
        triggered(
            "Step(step: Upkeep, whose: You)",
            'Choose(from: [Subtype("Curse"), AttachedTo([Player, Among(You)])], min: N(0), slot: "it")',
            when(
                some(IT),
                [
                    'Choose(from: [Opponent], slot: "player")',
                    f'Attach(what: {IT}, to: Slot("player"))',
                    when(
                        f'Is({IT}, [AttachedTo([Player, Among(Slot("player"))])])',
                        ["Draw(who: You, count: N(2))"],
                    ),
                ],
            ),
        )
    ],
    # Princess Yue
    "When ~ dies, if ~ was a nonland creature, return this card to the battlefield tapped under your control. ~ is a land named "
    'Moon. ~ gains "{T}: Add {C}."': [
        triggered(
            DIES,
            'Move(what: Now(This), to: Battlefield, under: You, tapped: true, being: [CardTypes(types: [Land]), Name("Moon"), '
            "Gain([Activated(cost: [Tap], body: (effects: [AddMana([Colorless])]))])])",
            more=f"only_if: Is(This, [{CREATURE}, Not({LAND})]), ",
        )
    ],
    # Zurgo and Ojutai
    "Whenever one or more Dragons you control deal combat damage to a player or battle, look at the top three cards of your library. "
    "Put one of them into your hand and the rest on the bottom of your library in any order. You may return one of those Dragons to "
    "its owner's hand.": [
        triggered(
            f'Damage(source: [Subtype("Dragon"), {MINE}], to: [OneOf([Player, Type(Battle)])], combat_only: true)',
            look("N(3)"),
            f'Choose(from: [In(Library), Among({TOP})], slot: "one")',
            'Move(what: Slot("one"), to: Hand)',
            f"Move(what: Those({TOP}, [In(Library)]), to: Library, bottom: true)",
            'Choose(from: [Among(Triggering)], min: N(0), slot: "back")',
            'Move(what: Slot("back"), to: Hand)',
            more="together: true, ",
        )
    ],
    # Witch-king, Sky Scourge
    "Whenever you attack with one or more Wraiths, exile the top X cards of your library, where X is their total power. You may play "
    "those cards this turn.": [
        triggered(
            'AttacksWith(who: You, what: [Subtype("Wraith")])',
            'Move(what: Top(count: Power(All([Subtype("Wraith"), Attacking, ControlledBy(You)]))), to: Exile, slot: "it")',
            rules(f"MayPlay(what: {IT})"),
        )
    ],
    # Timber Paladin
    "As long as ~ is enchanted by exactly one Aura, it has base power and toughness 3/3.": [
        dressed("Eq, N(1)", 3)
    ],
    "As long as ~ is enchanted by exactly two Auras, it has base power and toughness 5/5 and vigilance.": [
        dressed("Eq, N(2)", 5, "Vigilance")
    ],
    "As long as ~ is enchanted by three or more Auras, it has base power and toughness 10/10, vigilance, and trample.": [
        dressed("Ge, N(3)", 10, "Vigilance", "Trample")
    ],
    # Skull Storm
    "When you cast this spell, copy it for each time you've cast your commander from the command zone this game.": [
        "Triggered(when: Casts(who: You, what: [This]), zone: Stack, body: (effects: [Copy(what: This, count: CommanderCasts)]))"
    ],
}


@line_rule(r"(.+)")
def whole_line(p: Parser, m: re.Match[str]) -> list[str]:
    if m[0] not in LINES:
        raise Refused(m[0])
    return LINES[m[0]]


PARTS: Table = {
    # Convert to Slime, in two parts
    "destroy up to one target artifact, up to one target creature, and up to one target enchantment": (
        "",
        [f"(what: [Type({x})], min: N(0))" for x in ("Artifact", "Creature", "Enchantment")],
        [
            *destroyed("Each([Target(0), Target(1), Target(2)])", "all"),
        ],
    ),
    "if there are four or more card types among cards in your graveyard, create an X/X green Ooze creature token, where X is the total "
    "mana value of permanents destroyed this way": (
        "also",
        [],
        [
            when(
                f"Compare(TypesAmong(All([{YARD}])), Ge, N(4))",
                [
                    f'Remember(slot: "many", value: ManaValue({ALL}))',
                    'Create(token: New(colors: [Green], types: [Creature], subtypes: ["Ooze"], power: Stored("many"), '
                    'toughness: Stored("many")))',
                ],
            )
        ],
    ),
    # Valduk, Keeper of the Flame
    "for each Aura and Equipment attached to ~, create a 3/1 red Elemental creature token with trample and haste. Exile those tokens "
    "at the beginning of the next end step": (
        "",
        [],
        [
            'Create(count: Count(All([OneOf([Subtype("Aura"), Subtype("Equipment")]), AttachedTo([This])])), '
            f'token: {token(3, 1, "Red", "Elemental", "Keyword(Trample), Keyword(Haste)")}, slot: "it")',
            f"Delayed(ability: (when: {AT_END}, body: (effects: [Move(what: {IT}, to: Exile)])))",
        ],
    ),
    # Krothuss, Lord of the Deep
    "create a tapped and attacking token that's a copy of another target attacking creature. If that creature is a Kraken, Leviathan, "
    "Octopus, or Serpent, create two of those tokens instead": (
        "",
        [f"(what: [{CREATURE}, Attacking, Other])"],
        [
            when(
                'Is(Target(0), [OneOf([Subtype("Kraken"), Subtype("Leviathan"), Subtype("Octopus"), Subtype("Serpent")])])',
                [
                    "Create(count: N(2), token: CopyOf(of: Target(0)), tapped: true, combat: Attacking())"
                ],
                ["Create(token: CopyOf(of: Target(0)), tapped: true, combat: Attacking())"],
            )
        ],
    ),
    # Experimental Lab // Staff Room
    "manifest dread, then put two +1/+1 counters and a trample counter on that creature": (
        "",
        [],
        [
            'Act(act: ManifestDread, slot: "it")',
            f'PutCounters(kind: "+1/+1", count: N(2), on: {IT})',
            f'PutCounters(kind: "trample", on: {IT})',
        ],
    ),
    "turn that creature face up or put a +1/+1 counter on it": (
        "Damage(",
        [],
        [
            when(
                "Is(Triggering, [FaceDown])",
                [
                    'ChooseWord(from: Named(["turn it face up", "put a counter on it"]), slot: "way")',
                    when(
                        'Chose("way", "turn it face up")',
                        ["TurnFaceUp(Triggering)"],
                        ['PutCounters(kind: "+1/+1", on: Triggering)'],
                    ),
                ],
                ['PutCounters(kind: "+1/+1", on: Triggering)'],
            )
        ],
    ),
    # Wheel of Potential, in two parts
    "you get {E}{E}{E}, then you may pay any amount of {E}": (
        "",
        [],
        [
            'PutCounters(kind: "energy", count: N(3), on: You)',
            'ChooseNumber(min: 0, max: Counters("energy", You), slot: "paid")',
            'MayPay(must: true, cost: [Energy(Stored("paid"))])',
        ],
    ),
    "each player may exile their hand and draw a number of cards equal to the amount of {E} paid this way. If seven or more {E} was "
    "paid this way, you may play cards you own exiled this way until the end of your next turn": (
        "also",
        [],
        [
            # Whoever can't draw can't choose to, and only what can be chosen is offered. All of them draw
            # later, so this draws nothing now. [CR 121.3]
            f'ForEach(what: Players, slot: "p", do: [May(who: Slot("p"), then: [{one_more("who", 'Slot("p")')}, '
            'Draw(who: Slot("p"), count: If(Is(Slot("p"), [Among(Slot("who"))]), N(0), Stored("paid")))])])',
            'Move(what: All([In(Hand), OwnedBy(Slot("who"))]), to: Exile, slot: "gone")',
            'Draw(who: Slot("who"), count: Stored("paid"))',
            when(
                'Compare(Stored("paid"), Ge, N(7))',
                [
                    rules(
                        'MayPlay(what: Those(Slot("gone"), [OwnedBy(You)]))',
                        more=", until: EndOfNextTurn(You)",
                    )
                ],
            ),
        ],
    ),
    # Willie Lumpkin, Postman
    "you draw a card and that player may draw a card. If they do, that player can't attack you or permanents you control during their "
    "next turn": (
        "Damage(",
        [],
        [
            "Draw(who: You)",
            f"May(who: {HERS}, then: [Draw(who: {HERS}), "
            + rules(
                f"Cant(what: Attack(what: [ControlledBy({HERS})], whom: Some(Each([You, All([{MINE}])]))))",
                more=f", until: EndOfNextTurn({HERS})",
            )
            + "])",
        ],
    ),
    # Thermal Flux
    "target nonsnow permanent becomes snow until end of turn": (
        "",
        ["(what: [Not(Supertype(Snow))])"],
        ["Lasting(what: Target(@0), does: [Supertypes(add: [Snow])])"],
    ),
    "target snow permanent isn't snow until end of turn": (
        "",
        ["(what: [Supertype(Snow)])"],
        ["Lasting(what: Target(@0), does: [Supertypes(lose: [Snow])])"],
    ),
    # Suspend Aggression
    "exile target nonland permanent and the top card of your library. For each of those cards, its owner may play it until the end of "
    "their next turn": (
        "",
        [f"(what: [Not({LAND})])"],
        [
            'Move(what: Each([Target(0), Top()]), to: Exile, slot: "it")',
            f'ForEach(what: {IT}, slot: "card", do: [Rules(who: Owner(Slot("card")), rules: [MayPlay(what: Slot("card"))], '
            'until: EndOfNextTurn(Owner(Slot("card"))))])',
        ],
    ),
    # Heavenly Blademaster
    "you may attach any number of Auras and Equipment you control to it": (
        "Moves(",
        [],
        [
            f'Choose(from: [OneOf([Subtype("Aura"), Subtype("Equipment")]), {MINE}], {ANY}, slot: "it")',
            f"Attach(what: {IT}, to: This)",
        ],
    ),
    # Cultural Exchange
    "choose any number of creatures target player controls. Choose the same number of creatures another target player controls. Those "
    "players exchange control of those creatures": (
        "",
        ["(what: [Player])", "(what: [Player, Not(Among(Target(0)))])"],
        [
            f"Choose(from: [{CREATURE}, ControlledBy(Target(0))], min: N(0), max: Count(All([{CREATURE}, ControlledBy(Target(1))])), "
            'slot: "one")',
            f'Choose(from: [{CREATURE}, ControlledBy(Target(1))], min: Count(Slot("one")), max: Count(Slot("one")), slot: "two")',
            'Lasting(what: Slot("one"), does: [Control(Target(1))], until: Forever)',
            'Lasting(what: Slot("two"), does: [Control(Target(0))], until: Forever)',
        ],
    ),
    # Vislor Turlough
    "you may have an opponent gain control of it. If you do, it's goaded for as long as they control it": (
        "Moves(",
        [],
        [
            'May(then: [Choose(from: [Opponent], slot: "player"), Lasting(what: This, does: [Control(Slot("player"))], until: '
            'Forever), Lasting(what: This, does: [Goaded], until: While(Is(This, [ControlledBy(Slot("player"))])))])'
        ],
    ),
    # Helm of Obedience
    "target opponent mills a card, then repeats this process until a creature card or X cards have been put into their graveyard this "
    "way, whichever comes first. If one or more creature cards were put into that graveyard this way, sacrifice ~ and put one of them "
    "onto the battlefield under your control": (
        "",
        ["(what: [Opponent])"],
        [
            f'Process(does: [Mill(who: Target(0), count: N(1), slot: "it"), {one_more("all", IT)}], again: AllOf(['
            f"Not({some(f'Those({ALL}, [In(Graveyard), {CREATURE}])')}), Compare(Count(Those({ALL}, [In(Graveyard)])), Lt, X), "
            "Compare(CardsIn(Library, Target(0)), Ge, N(1))]))",
            when(
                some(f"Those({ALL}, [In(Graveyard), {CREATURE}])"),
                [
                    "Sacrifice(who: You, what: [This])",
                    f'Choose(from: [In(Graveyard), Among({ALL}), {CREATURE}], slot: "one")',
                    'Move(what: Slot("one"), to: Battlefield, under: You)',
                ],
            ),
        ],
    ),
    # Cait, Cage Brawler
    "you and defending player each draw a card, then discard a card. Put two +1/+1 counters on ~ if you discarded the card with the "
    "greatest mana value among those cards or tied for greatest": (
        "Attacks(",
        [],
        [
            "Draw(who: Each([You, Defender]))",
            'Discard(who: Each([You, Defender]), count: N(1), slot: "gone")',
            when(
                f'AllOf([{some('Those(Slot("gone"), [OwnedBy(You)])')}, Compare(Highest(ManaValue, Those(Slot("gone"), '
                '[OwnedBy(You)])), Ge, Highest(ManaValue, Slot("gone")))])',
                ['PutCounters(kind: "+1/+1", count: N(2), on: This)'],
            ),
        ],
    ),
    # Abeyance
    "until end of turn, target player can't cast instant or sorcery spells, and that player can't activate abilities that aren't mana "
    "abilities": (
        "",
        ["(what: [Player])"],
        [
            rules(
                f"Cant(what: Use(Spells(cast_by: Target(0), what: [{CARDS}])))",
                "Cant(what: Use(Abilities(activated_by: Target(0), mana: false)))",
            )
        ],
    ),
    # The Elderspell, in two parts
    "destroy any number of target planeswalkers": (
        "",
        ["(what: [Type(Planeswalker)], min: N(0), max: N(99))"],
        destroyed("Target(0)", "all"),
    ),
    "choose a planeswalker you control. Put two loyalty counters on it for each planeswalker destroyed this way": (
        "also",
        [],
        [
            f'Remember(slot: "many", value: Count({ALL}))',
            f'Choose(from: [Type(Planeswalker), {MINE}], slot: "one")',
            'PutCounters(kind: "loyalty", count: Times(2, Stored("many")), on: Slot("one"))',
        ],
    ),
    # Profaner of the Dead
    "return to their owners' hands all creatures your opponents control with toughness less than the exploited creature's toughness": (
        "Does(act: Exploit",
        [],
        [
            f"Move(what: All([{CREATURE}, ControlledBy(Opponents), Toughness(Lt, Toughness(TriggeringOther))]), to: Hand)"
        ],
    ),
    # Seize the Storm
    "create a red Elemental creature token with trample and \"This token's power and toughness are each equal to the number of "
    'instant and sorcery cards in your graveyard plus the number of cards with flashback you own in exile."': (
        "",
        [],
        [
            "Create(token: "
            + ELEMENTAL.format(
                f"Sum([Count(All([{YARD}, {CARDS}])), Count(All([In(Exile), OwnedBy(You), Has(Flashback)]))])"
            )
            + ")"
        ],
    ),
    # Rooms
    "unlock a locked door of up to one target Room you control": (
        "",
        [f'(what: [Subtype("Room"), {MINE}], min: N(0))'],
        ["Door(what: Target(0), unlock: true)"],
    ),
    "lock or unlock a door of target Room you control": (
        "",
        [f'(what: [Subtype("Room"), {MINE}])'],
        ["Door(what: Target(0), unlock: true, lock: true)"],
    ),
    # Frenetic Sliver
    "if ~ is on the battlefield, flip a coin. If you win the flip, exile ~ and return it to the battlefield "
    "under its owner's control at the beginning of the next end step. If you lose the flip, sacrifice it": (
        "",
        [],
        [
            when(
                "Is(This, [In(Battlefield)])",
                [
                    'FlipCoin(slot: "flip")',
                    when(
                        'Compare(Stored("flip"), Ge, N(1))',
                        [
                            'Move(what: This, to: Exile, slot: "it")',
                            f"Delayed(ability: (when: {AT_END}, body: (effects: [Move(what: {IT}, to: Battlefield, under: Owner)])))",
                        ],
                        ["Sacrifice(who: You, what: [This])"],
                    ),
                ],
            )
        ],
    ),
    # The First Tyrannic War
    "you may put a creature card from your hand onto the battlefield. If its mana cost contains {X}, it enters with a number of +1/+1 "
    "counters on it equal to the number of lands you control": (
        "",
        [],
        [
            f'Choose(from: [{HAND}, {CREATURE}], min: N(0), slot: "it")',
            when(
                some(f"Those({IT}, [HasX])"),
                [
                    f'Move(what: {IT}, to: Battlefield, counters: [("+1/+1", Count(All([{LAND}, {MINE}])))])'
                ],
                [f"Move(what: {IT}, to: Battlefield)"],
            ),
        ],
    ),
    # Lockjaw, Slobbering Teleporter
    "put a +1/+1 counter on ~. When you do, ~ and up to one other target creature you control can't be blocked this turn": (
        "",
        [],
        [
            'PutCounters(kind: "+1/+1", on: This, slot: "it")',
            when(
                'Compare(Stored("it"), Ge, N(1))',
                [
                    f"Reflexive(body: (targets: [(what: [{CREATURE}, Other, {MINE}], min: N(0))], effects: ["
                    + rules("Cant(what: Block(whom: [OneOf([This, Among(Target(0))])]))")
                    + "]))"
                ],
            ),
        ],
    ),
    # Tatsunari, Toad Rider
    "~ and target Frog you control can't be blocked this turn except by creatures with flying or reach": (
        "",
        [f'(what: [Subtype("Frog"), {MINE}])'],
        [
            rules(
                "Cant(what: Block(what: [Not(OneOf([Has(Flying), Has(Reach)]))], whom: [OneOf([This, Among(Target(0))])]))"
            )
        ],
    ),
    # Mirror-Style Master
    "for each attacking modified creature you control, create a tapped and attacking token that's a copy of that creature. Exile those "
    "tokens at end of combat": (
        "",
        [],
        [
            f"Create(token: CopyOf(of: All([{CREATURE}, Attacking, Modified, {MINE}])), tapped: true, "
            'combat: Attacking(), slot: "it")',
            f"Delayed(ability: (when: Step(step: EndCombat, whose: Players), body: (effects: [Move(what: {IT}, to: Exile)])))",
        ],
    ),
    # March from Velis Vel
    "choose a nonbasic land type. Each land you control of that type becomes a copy of target creature you control until end of turn "
    "and gains haste until end of turn": (
        "",
        [f"(what: [{CREATURE}, {MINE}])"],
        [
            'ChooseWord(from: These([Subtype("Cave"), Subtype("Desert"), Subtype("Gate"), Subtype("Lair"), Subtype("Locus"), '
            'Subtype("Mine"), Subtype("Planet"), Subtype("Power-Plant"), Subtype("Sphere"), Subtype("Tower"), Subtype("Town"), '
            'Subtype("Urza\'s")]), slot: "type")',
            f'Note(what: All([{LAND}, {MINE}, Chosen("type")]), slot: "all")',
            f"BecomeCopy(what: {ALL}, of: Target(0), until: EndOfTurn)",
            f"Lasting(what: {ALL}, does: [Gain([Keyword(Haste)])])",
        ],
    ),
    # Amy Pond
    "choose a suspended card you own and remove that many time counters from it": (
        "Damage(",
        [],
        [
            'Choose(from: [In(Exile), OwnedBy(You), Has(Suspend), HasCounter("time")], slot: "one")',
            'RemoveCounters(kind: "time", count: TriggeringAmount, from: Slot("one"))',
        ],
    ),
    # Estinien Varlineau
    "you draw X cards and lose X life, where X is the number of your opponents who were dealt combat damage by ~ or a Dragon this "
    "turn": (
        "",
        [],
        [
            'Remember(slot: "many", value: Count(Those(Opponents, [Player, Happened(when: Damage(source: [OneOf([This, '
            'Subtype("Dragon")])], to: [Player], combat_only: true), to: Player)])))',
            'Draw(who: You, count: Stored("many"))',
            'LoseLife(who: You, amount: Stored("many"))',
        ],
    ),
    # Hand of Vecna
    "equipped creature or a creature you control named Vecna gets +X/+X until end of turn, where X is the number of cards in your "
    "hand": (
        "",
        [],
        [
            f'Choose(from: [{CREATURE}, OneOf([Among(Host(This)), AllOf([{MINE}, Named("Vecna")])])], slot: "one")',
            'Remember(slot: "many", value: HandSize(You))',
            'Lasting(what: Slot("one"), does: [Boost(power: Stored("many"), toughness: Stored("many"))])',
        ],
    ),
    # Skull Storm
    "each opponent sacrifices a creature of their choice. Each opponent who can't loses half their life, rounded up": (
        "",
        [],
        [
            f'Sacrifice(who: Opponents, what: [{CREATURE}], slot: "gone")',
            'LoseLife(who: Those(Opponents, [Player, Not(Among(Controller(Slot("gone"))))]), '
            'amount: Half(of: Life(Slot("them")), up: true))',
        ],
    ),
    # Supper for Spiders
    "put onto the battlefield under your control all creature cards in your opponents' graveyards that were put there from the "
    'battlefield this turn. They are Food artifacts with "{2}, {T}, Sacrifice ~: You gain 3 life."': (
        "",
        [],
        [
            f"Move(what: All([In(Graveyard), OwnedBy(Opponents), {CREATURE}, "
            "Happened(when: Moves(from: Battlefield, to: Graveyard))]), to: Battlefield, under: You, being: ["
            'CardTypes(types: [Artifact]), Subtypes(types: ["Food"]), Gain([Activated(cost: [Mana("{2}"), Tap, '
            "Sacrifice(what: [This])], body: (effects: [GainLife(who: You, amount: N(3))]))])])"
        ],
    ),
}


@rule(any_of(PARTS))
def part(t: Text, m: re.Match[str]) -> list[str]:
    return as_said(PARTS, t, m)


@rule(r"manifest a number of cards from the top of your library equal to (.+)")
def manifest_many(t: Text, m: re.Match[str]) -> list[str]:
    return [
        f"Move(what: Top(count: {t.value(m[1])}), to: Battlefield, face_down: (manifest: true))"
    ]
