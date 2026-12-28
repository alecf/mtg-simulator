"""More effects that one card has, from their whole text: counters that move, things that come back
as something else, tokens that get something at once."""

from __future__ import annotations

import re

from ..parse import Text, more, rule
from .choices_apart import later
from .choices_lone import Table, any_of, as_said, when
from .choices_single import look, pick

CREATURE, LAND = "Type(Creature)", "Type(Land)"
END, HERS = "Step(step: End, whose: Players)", "TriggeringPlayer"
IT, TOP, MADE = 'Slot("it")', 'Slot("top")', 'Slot("made")'
ANY = "min: N(0), max: N(1000)"
STAYS = "until: Forever"
MY_DEAD = "In(Graveyard), OwnedBy(You)"
CARDS = "OneOf([Type(Instant), Type(Sorcery)])"
OPPONENT = 'Choose(from: [Opponent], slot: "player")'
#: Whether what had to be there for it is still there.
STILL = "Is(Target({}), [])"
#: The keywords of "The same is true for ...", and the counters for them.
SAME = {
    "flying": "Flying",
    "first strike": "FirstStrike",
    "double strike": "DoubleStrike",
    "deathtouch": "Deathtouch",
    "hexproof": "Hexproof",
    "indestructible": "Indestructible",
    "haste": "Haste",
    "lifelink": "Lifelink",
    "menace": "Menace",
    "reach": "Reach",
    "trample": "Trample",
    "vigilance": "Vigilance",
}


def token(power: int, toughness: int, colors: str, kinds: str, *abilities: str) -> str:
    subtypes = ", ".join(f'"{k}"' for k in kinds.split())
    has = f", abilities: [{', '.join(abilities)}]" if abilities else ""
    return (
        f"New(colors: [{colors}], types: [Creature], subtypes: [{subtypes}], power: N({power}), "
        f"toughness: N({toughness}){has})"
    )


def found(value: int) -> str:
    """An instant card with this mana value, from the library to the hand."""
    return (
        f'Search(what: [Type(Instant), ManaValue(Eq, N({value}))], reveal: true, slot: "it"), '
        f"Move(what: {IT}, to: Hand)"
    )


SOLO: Table = {
    # ---- Counters ----
    "move all +1/+1 counters from target land you control onto target creature. If one or more +1/+1 counters are moved this way, "
    "you gain that much life and draw a card": (
        "",
        [f"(what: [{LAND}, ControlledBy(You)])", f"(what: [{CREATURE}])"],
        [
            when(
                f"AllOf([{STILL.format(1)}, Is(Target(0), [Not(Among(Target(1)))])])",
                [
                    'Remember(slot: "many", value: Counters("+1/+1", Target(0)))',
                    'MoveCounters(kind: "+1/+1", from: Target(0), onto: Target(1))',
                    when(
                        'Compare(Stored("many"), Ge, N(1))',
                        ['GainLife(who: You, amount: Stored("many"))', "Draw(who: You)"],
                    ),
                ],
            )
        ],
    ),
    "create a 0/0 green Ooze creature token with trample. The token enters with X +1/+1 counters on it, where X is the number of "
    "other creatures you control": (
        "",
        [],
        [
            f"Create(token: {token(0, 0, 'Green', 'Ooze', 'Keyword(Trample)')}, "
            # Other than the token, which isn't there yet.
            f'counters: [("+1/+1", Count(All([{CREATURE}, ControlledBy(You)])))])'
        ],
    ),
    "you may remove three quest counters from among permanents you control. When you do, put a +1/+1 counter on each creature you "
    "control and they gain vigilance until end of turn": (
        "Step(",
        [],
        [
            'MayPay(cost: [RemoveCounters(kinds: ["quest"], count: N(3), from: [ControlledBy(You)])], then: ['
            f'Reflexive(body: (effects: [Note(what: All([{CREATURE}, ControlledBy(You)]), slot: "all"), '
            'PutCounters(kind: "+1/+1", on: Slot("all")), '
            'Lasting(what: Slot("all"), does: [Gain([Keyword(Vigilance)])])]))])'
        ],
    ),
    "put a +1/+1 counter on each creature you control that didn't attack or enter this turn. Untap those creatures": (
        "",
        [],
        [
            f'Note(what: All([{CREATURE}, ControlledBy(You), Not(Attacked), Not(EnteredNow)]), slot: "all")',
            'PutCounters(kind: "+1/+1", on: Slot("all"))',
            'Untap(Slot("all"))',
        ],
    ),
    "each player exiles a card from their graveyard. When one or more nonland cards are exiled this way, put that many +1/+1 "
    "counters on target attacking creature": (
        "",
        [],
        [
            'ForEach(what: Players, slot: "p", do: ['
            'Choose(who: Slot("p"), from: [In(Graveyard), OwnedBy(Slot("p"))], slot: "one"), '
            'Note(what: Each([Slot("all"), Slot("one")]), slot: "all")])',
            'Move(what: Slot("all"), to: Exile, slot: "gone")',
            when(
                f'Compare(Count(Those(Slot("gone"), [Not({LAND})])), Ge, N(1))',
                [
                    f"Reflexive(body: (targets: [(what: [{CREATURE}, Attacking])], effects: ["
                    f'PutCounters(kind: "+1/+1", count: Count(Those(Slot("gone"), [Not({LAND})])), on: Target(0))]))'
                ],
            ),
        ],
    ),
    "put nine +1/+1 counters on target land you control. It becomes a legendary 0/0 Elemental creature with haste named Vitu-Ghazi. "
    "It's still a land": (
        "",
        [f"(what: [{LAND}, ControlledBy(You)])"],
        [
            'PutCounters(kind: "+1/+1", count: N(9), on: Target(0))',
            'Lasting(what: Target(0), does: [Name("Vitu-Ghazi"), Supertypes(add: [Legendary]), '
            'CardTypes(types: [Creature], keep: true), Subtypes(types: ["Elemental"], keep: true), '
            f"Base(power: N(0), toughness: N(0)), Gain([Keyword(Haste)])], {STAYS})",
        ],
    ),
    "put a +1/+1 counter on target creature you control if its power is 4 or greater. Then that creature gets +1/+1 until end of "
    "turn and fights target creature you don't control": (
        "",
        [
            f"(what: [{CREATURE}, ControlledBy(You)])",
            f"(what: [{CREATURE}, Not(ControlledBy(You))])",
        ],
        [
            when("Is(Target(0), [Power(Ge, N(4))])", ['PutCounters(kind: "+1/+1", on: Target(0))']),
            "Lasting(what: Target(0), does: [Boost(power: N(1), toughness: N(1))])",
            "Fight(Target(0), Target(1))",
        ],
    ),
    "choose another target creature. If that creature has haste and ~ doesn't, put a haste counter on ~. Do the same for flying, "
    "first strike, double strike, deathtouch, indestructible, lifelink, menace, reach, trample, and vigilance": (
        "",
        [f"(what: [{CREATURE}, Other])"],
        [
            when(
                f"AllOf([Is(Target(0), [Has({SAME[k]})]), Is(This, [Not(Has({SAME[k]}))])])",
                [f'PutCounters(kind: "{k}", on: This)'],
            )
            for k in SAME
            if k != "hexproof"
        ],
    ),
    "creatures you control gain flying until end of turn if a creature card in your graveyard has flying. The same is true for "
    "first strike, double strike, deathtouch, hexproof, indestructible, lifelink, menace, reach, trample, and vigilance": (
        "",
        [],
        [
            f'Note(what: All([{CREATURE}, ControlledBy(You)]), slot: "all")',
            *(
                when(
                    f"Exists([{MY_DEAD}, {CREATURE}, Has({SAME[k]})])",
                    [f'Lasting(what: Slot("all"), does: [Gain([Keyword({SAME[k]})])])'],
                )
                for k in SAME
                if k != "haste"
            ),
        ],
    ),
    # ---- Tokens ----
    "for each Rat you control, create a Wicked Role token attached to that Rat": (
        "also",
        [],
        [
            'ForEach(what: All([Subtype("Rat"), ControlledBy(You)]), slot: "rat", do: ['
            'Create(token: Named(WickedRole), attached: Slot("rat"))])'
        ],
    ),
    "you may have target opponent gain control of target permanent you control. When you do, create a 1/1 white Ally creature token. "
    "Put a +1/+1 counter on that token for each permanent you own that your opponents control": (
        "",
        ["(what: [Opponent])", "(what: [ControlledBy(You)])"],
        [
            when(
                f"AllOf([{STILL.format(1)}, Compare(Count(Those(Target(0), [Player])), Ge, N(1))])",
                [
                    f"May(then: [Lasting(what: Target(1), does: [Control(Target(0))], {STAYS}), "
                    f'Reflexive(body: (effects: [Create(token: {token(1, 1, "White", "Ally")}, slot: "made"), '
                    'PutCounters(kind: "+1/+1", count: Count(All([OwnedBy(You), ControlledBy(Opponents)])), '
                    f"on: {MADE})]))])"
                ],
            )
        ],
    ),
    "create a token that's a copy of target noncreature artifact you control, except its name is ~'s Warform and it's a 4/4 "
    "Construct artifact creature in addition to its other types. It gains haste until end of turn. Sacrifice it at the beginning of "
    "the next end step": (
        "",
        [f"(what: [Type(Artifact), Not({CREATURE}), ControlledBy(You)])"],
        [
            'Create(token: CopyOf(of: Target(0), except: [Is([Name("Mishra\'s Warform"), '
            'CardTypes(types: [Artifact, Creature], keep: true), Subtypes(types: ["Construct"], keep: true), '
            'Base(power: N(4), toughness: N(4))])]), slot: "made")',
            f"Lasting(what: {MADE}, does: [Gain([Keyword(Haste)])])",
            later(END, f"Sacrifice(who: You, what: [Among({MADE})], count: N(1000))"),
        ],
    ),
    "you may have target player other than its controller create a token that's a copy of it, then you draw a card if an opponent "
    "created a token this way": (
        "Moves(",
        ["(what: [Player, Not(Among(Controller(Triggering)))])"],
        [
            'May(then: [Create(who: Target(0), token: CopyOf(of: Triggering), slot: "made"), '
            + when(f"Exists([Among({MADE}), ControlledBy(Opponents)])", ["Draw(who: You)"])
            + "])"
        ],
    ),
    "create a 2/1 white and black Inkling creature token with flying. When you do, return up to one target Aura or Equipment card "
    "from your graveyard to the battlefield attached to that token": (
        "",
        [],
        [
            f'Create(token: {token(2, 1, "White, Black", "Inkling", "Keyword(Flying)")}, slot: "made")',
            when(
                f"Exists([Among({MADE})])",
                [
                    f'Reflexive(body: (targets: [(what: [OneOf([Subtype("Aura"), Subtype("Equipment")]), {MY_DEAD}], '
                    f"min: N(0))], effects: [Move(what: Target(0), to: Battlefield, attached: {MADE})]))"
                ],
            ),
        ],
    ),
    "counter that spell. That player creates X 1/1 white and blue Bird creature tokens with flying, where X is the spell's mana "
    "value": (
        "Casts(",
        [],
        [
            'Remember(slot: "many", value: ManaValue(Triggering))',
            "Counter(Triggering)",
            f'Create(who: {HERS}, count: Stored("many"), token: '
            f"{token(1, 1, 'White, Blue', 'Bird', 'Keyword(Flying)')})",
        ],
    ),
    "destroy all creatures target player controls. For each creature that died this way, that player creates two 1/1 red Goblin "
    "creature tokens": (
        "",
        ["(what: [Player])"],
        [
            f'Note(what: All([{CREATURE}, ControlledBy(Target(0))]), slot: "all")',
            'Destroy(Slot("all"))',
            # A token that died is gone, and a card that died is in the graveyard, unless something put it elsewhere.
            'Remember(slot: "many", value: Count(Those(Slot("all"), [Happened(when: '
            "Moves(what: [], from: Battlefield, to: Graveyard))])))",
            'Create(who: Target(0), count: Times(2, Stored("many")), token: '
            f"{token(1, 1, 'Red', 'Goblin')})",
        ],
    ),
    # ---- What comes back, and as what ----
    "return target creature card with mana value less than or equal to ~'s power from your graveyard to the battlefield. If a Hero "
    "enters this way, it enters with an additional +1/+1 counter on it": (
        "",
        [f"(what: [{CREATURE}, {MY_DEAD}, ManaValue(Le, Power(This))])"],
        [
            when(
                'Compare(Count(Those(Target(0), [Subtype("Hero")])), Ge, N(1))',
                ['Move(what: Target(0), to: Battlefield, counters: [("+1/+1", N(1))])'],
                ["Move(what: Target(0), to: Battlefield)"],
            )
        ],
    ),
    "you may exile any number of cards from your graveyard with four or more card types among them. If you do, put a permanent card "
    "from among them onto the battlefield with a finality counter on it": (
        "",
        [],
        [
            f'May(then: [Choose(from: [{MY_DEAD}], {ANY}, slot: "those"), '
            + when(
                'Compare(TypesAmong(Slot("those")), Ge, N(4))',
                [
                    'Move(what: Slot("those"), to: Exile, slot: "it")',
                    f'Choose(from: [In(Exile), Among({IT}), Not({CARDS})], slot: "one")',
                    'Move(what: Slot("one"), to: Battlefield, counters: [("finality", N(1))])',
                ],
            )
            + "])"
        ],
    ),
    "return that card to the battlefield under your control if it's a Samurai card": (
        "Moves(",
        [],
        [
            'Move(what: Those(Now(Triggering), [In(Graveyard), Subtype("Samurai")]), to: Battlefield, under: You)'
        ],
    ),
    "return it to the battlefield face down under its owner's control if it's a permanent card, then turn it face up": (
        "Moves(",
        [],
        [
            f"Move(what: Those(Now(Triggering), [In(Graveyard), Not({CARDS})]), to: Battlefield, under: Owner, face_down: (), "
            'slot: "it")',
            f"TurnFaceUp({IT})",
        ],
    ),
    "return it to the battlefield under your control face down and tapped. It's a 2/2 Cyberman artifact creature": (
        "Moves(",
        [],
        [
            "Move(what: Those(Now(Triggering), [In(Graveyard)]), to: Battlefield, under: You, tapped: true, face_down: (being: ["
            'CardTypes(types: [Artifact, Creature], keep: true), Subtypes(types: ["Cyberman"]), '
            "Base(power: N(2), toughness: N(2))]))"
        ],
    ),
    "return this card to the battlefield under your control. ~ is a Spirit in addition to its other types": (
        "Moves(",
        [],
        [
            # As it enters. [CR 611.2e]
            "Move(what: Those(Now(This), [In(Graveyard)]), to: Battlefield, "
            'being: [Subtypes(types: ["Spirit"], keep: true)], under: You)',
        ],
    ),
    "you control target opponent during their next turn": (
        "",
        ["(what: [Opponent])"],
        ["ControlNextTurn(who: Target(0))"],
    ),
    "exile ~, then return ~ to the battlefield under an opponent's control": (
        "",
        [],
        [
            'Move(what: This, to: Exile, slot: "gone")',
            OPPONENT,
            'Move(what: Those(Slot("gone"), [In(Exile)]), to: Battlefield, under: Player(Slot("player")))',
        ],
    ),
    "target opponent whose turn it is puts target nonlegendary creature card from your graveyard onto the battlefield under their "
    "control. It gains haste. Goad it. At the beginning of the next end step, exile it": (
        "",
        [
            "(what: [Opponent, ActivePlayer])",
            f"(what: [{CREATURE}, Not(Supertype(Legendary)), {MY_DEAD}])",
        ],
        [
            'Move(what: Target(1), to: Battlefield, under: Player(Target(0)), slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Keyword(Haste)])], {STAYS})",
            f"Lasting(what: {IT}, does: [Goaded], until: NextTurn(You))",
            later(END, f"Move(what: {IT}, to: Exile)"),
        ],
    ),
    "return up to one creature card and up to one land card from your graveyard to your hand": (
        "also",
        [],
        [
            f'Choose(from: [{MY_DEAD}, {CREATURE}], min: N(0), slot: "one")',
            f'Choose(from: [{MY_DEAD}, {LAND}, Not(Among(Slot("one")))], min: N(0), slot: "two")',
            'Move(what: Each([Slot("one"), Slot("two")]), to: Hand)',
        ],
    ),
    "exile target nontoken creature you own and the top two cards of your library in a face-down pile, shuffle that pile, then "
    "cloak those cards. They enter tapped": (
        "",
        [f"(what: [{CREATURE}, Not(Token), OwnedBy(You)])"],
        [
            "Did(act: Pile, who: You)",
            'Move(what: Each([Target(0), Top(count: N(2))]), to: Exile, random: true, face_down: (), slot: "it")',
            f"Move(what: {IT}, to: Battlefield, under: You, tapped: true, face_down: (cloak: true))",
        ],
    ),
    # ---- Libraries ----
    "sacrifice it. If you do, reveal cards from the top of your library until you reveal a creature card. Put that card onto the "
    "battlefield, then shuffle the rest into your library. If that creature is a Demon, it deals damage equal to its power to each "
    "opponent": (
        "",
        [],
        [
            f'MayPay(must: true, cost: [Sacrifice(what: [This])], then: [Note(what: TopUntil(what: [{CREATURE}]), slot: "top"), '
            f'Reveal(what: {TOP}), Move(what: Those({TOP}, [{CREATURE}]), to: Battlefield, slot: "it"), Shuffle(), '
            + when(
                f'Is({IT}, [Subtype("Demon")])',
                [f"Damage(source: {IT}, to: Opponents, amount: Power({IT}))"],
            )
            + "])"
        ],
    ),
    "look at the top card of your library. If it's a permanent card, you may put it onto the battlefield. If you don't put it onto "
    "the battlefield, put it into your hand": (
        "",
        [],
        [
            'Note(what: Top(), slot: "it")',
            f"Reveal(what: {IT}, to: You)",
            when(f"Is({IT}, [Not({CARDS})])", [f"May(then: [Move(what: {IT}, to: Battlefield)])"]),
            f"Move(what: Those({IT}, [In(Library)]), to: Hand)",
        ],
    ),
    "you may reveal the top card of your library. If you reveal a creature card this way, ~ becomes a copy of that card until end "
    "of turn, except it has flying": (
        "",
        [],
        [
            f'May(then: [Note(what: Top(), slot: "it"), Reveal(what: {IT}), '
            + when(
                f"Is({IT}, [{CREATURE}])",
                [
                    f"BecomeCopy(of: {IT}, except: [Is([Gain([Keyword(Flying)])])], until: EndOfTurn)"
                ],
            )
            + "])"
        ],
    ),
    "exile the top four cards of your library in a face-down pile, then exile the top four cards of your library in a face-up pile. "
    "An opponent chooses one of those piles. Put that pile into your graveyard. Look at the cards in the other pile. You may cast a "
    "spell from among them without paying its mana cost. Put the rest into your hand": (
        "",
        [],
        [
            "Did(act: Pile, who: You)",
            'Move(what: Top(count: N(4)), to: Exile, face_down: (), slot: "down")',
            'Move(what: Top(count: N(4)), to: Exile, slot: "up")',
            OPPONENT,
            'ChooseWord(who: Slot("player"), from: Named(["face down", "face up"]), slot: "pile")',
            when(
                'Chose("pile", "face down")',
                ['Move(what: Slot("down"), to: Graveyard)', 'Note(what: Slot("up"), slot: "it")'],
                ['Move(what: Slot("up"), to: Graveyard)', 'Note(what: Slot("down"), slot: "it")'],
            ),
            f"Reveal(what: {IT}, to: You)",
            f"CastFree(what: {IT})",
            f"Move(what: Those({IT}, [In(Exile)]), to: Hand)",
        ],
    ),
    "target opponent reveals the top seven cards of their library. You may cast an instant or sorcery spell from among them without "
    "paying its mana cost. Then that player puts the rest into their graveyard. If there are two or more instant and/or sorcery "
    "cards in your graveyard, you may cast up to two instant and/or sorcery spells from among the revealed cards instead of one": (
        "",
        ["(what: [Opponent])"],
        [
            look("N(7)", "Target(0)", ""),
            f'Remember(slot: "many", value: Count(All([{MY_DEAD}, {CARDS}])))',
            f"CastFree(what: Those({TOP}, [{CARDS}]))",
            when(
                'Compare(Stored("many"), Ge, N(2))',
                [f"CastFree(what: Those({TOP}, [In(Library), {CARDS}]))"],
            ),
            f"Move(what: Those({TOP}, [In(Library)]), to: Graveyard)",
        ],
    ),
    "reveal the top eight cards of your library. You may put a creature card from among them onto the battlefield. Put the rest into "
    "your graveyard. If you control a creature with power 4 or greater, you may put two creature cards onto the battlefield instead "
    "of one": (
        "",
        [],
        [
            look("N(8)", shown=""),
            when(
                f"Exists([{CREATURE}, ControlledBy(You), Power(Ge, N(4))])",
                [pick(CREATURE, slot="it", most="N(2)")],
                [pick(CREATURE, slot="it", most="N(1)")],
            ),
            f"Move(what: {IT}, to: Battlefield)",
            f"Move(what: Those({TOP}, [In(Library)]), to: Graveyard)",
        ],
    ),
    "look at the top three cards of target player's library. Exile any number of those cards, then put the rest back in any order": (
        "",
        ["(what: [Player])"],
        [
            look("N(3)", "Target(0)"),
            pick(slot="gone", most="N(3)"),
            'Move(what: Slot("gone"), to: Exile)',
            f'Note(what: Those({TOP}, [In(Library)]), slot: "rest")',
            'Choose(from: [In(Library), Among(Slot("rest"))], min: Count(Slot("rest")), max: Count(Slot("rest")), ordered: true, '
            'slot: "order")',
            'Arrange(Slot("order"))',
        ],
    ),
    "search your library for a creature card with mana value equal to the number of harmony counters on ~, reveal it, and put it "
    "into your hand. If that card is legendary, create a Treasure token. Then shuffle": (
        "",
        [],
        [
            f'Search(what: [{CREATURE}, ManaValue(Eq, Counters("harmony", This))], reveal: true, slot: "it")',
            f"Move(what: {IT}, to: Hand)",
            when(
                f"Compare(Count(Those({IT}, [Supertype(Legendary)])), Ge, N(1))",
                ["Create(token: Named(Treasure))"],
            ),
            "Shuffle()",
        ],
    ),
    "search your library for an instant card with mana value 3, reveal it, and put it into your hand. Then repeat this process for "
    "instant cards with mana values 2 and 1. Then shuffle": (
        "",
        [],
        [found(3), found(2), found(1), "Shuffle()"],
    ),
    # ---- Others ----
    "you may sacrifice it. If you do, draw cards equal to its power": (
        "Damage(source: [Among(Host(This))]",
        [],
        [
            'MayPay(cost: [Sacrifice(what: [Among(Triggering)], slot: "gone")], then: ['
            'Draw(who: You, count: Power(Slot("gone")))])'
        ],
    ),
    "when it dies under your control this turn, draw two cards": (
        "also",
        [],
        [
            'Note(what: Target(0), slot: "it")',
            f"Delayed(this_turn: true, next: true, ability: (when: Moves(what: [Among({IT}), ControlledBy(You)], "
            "from: Battlefield, to: Graveyard), body: (effects: [Draw(who: You, count: N(2))])))",
        ],
    ),
    "that player may draw an additional card. If they do, spells they cast this turn cost {2} more to cast": (
        "Step(",
        [],
        [
            # In what spells are like, `TriggeringPlayer` is whoever casts them.
            f'Note(what: {HERS}, slot: "they")',
            f"May(who: {HERS}, then: [Draw(who: {HERS}), "
            'Rules(rules: [CostChange(of: Spells(cast_by: Slot("they")), by: More([Mana("{2}")]))])])',
        ],
    ),
    "defending player sacrifices a creature of their choice that's blocking it": (
        "",
        [],
        [f"Sacrifice(who: Defender, what: [{CREATURE}, BlockingWhat(Triggering)])"],
    ),
    "you may attach an Equipment you control to that creature. If you do, unattach it at the beginning of the next end step": (
        "also",
        [],
        [
            when(
                "Is(Target(0), [])",
                [
                    'Choose(from: [Subtype("Equipment"), ControlledBy(You)], min: N(0), slot: "tool")',
                    'Attach(what: Slot("tool"), to: Target(0))',
                    later(END, 'Unattach(Slot("tool"))'),
                ],
            )
        ],
    ),
    "exile all artifacts, creatures, and lands from the battlefield, all cards from all graveyards, and all cards from all hands": (
        "",
        [],
        [
            f"Move(what: Each([All([OneOf([Type(Artifact), {CREATURE}, {LAND}])]), All([In(Graveyard)]), All([In(Hand)])]), "
            "to: Exile)"
        ],
    ),
    "switch the power and toughness of each of any number of target creatures until end of turn": (
        "",
        [f"(what: [{CREATURE}], {ANY})"],
        ["Lasting(what: Target(0), does: [Switch])"],
    ),
    "choose up to one target Mount or Vehicle you control. Until end of turn, that permanent becomes saddled if it's a Mount and "
    "becomes an artifact creature if it's a Vehicle": (
        "",
        ['(what: [OneOf([Subtype("Mount"), Subtype("Vehicle")]), ControlledBy(You)], min: N(0))'],
        [
            when(
                'Is(Target(0), [Subtype("Mount")])',
                ["Lasting(what: Target(0), does: [Become(Saddled)])"],
            ),
            when(
                'Is(Target(0), [Subtype("Vehicle")])',
                [
                    "Lasting(what: Target(0), does: [CardTypes(types: [Artifact, Creature], keep: true)])"
                ],
            ),
        ],
    ),
    "any number of target players other than that player each draw cards equal to the number of Curses attached to that player": (
        "Step(",
        [f"(what: [Player, Not(Among({HERS}))], {ANY})"],
        [
            f'Draw(who: Target(0), count: Count(All([Subtype("Curse"), AttachedTo([Among({HERS})])])))'
        ],
    ),
    "return up to X target cards from your graveyard to your hand, where X is the number of black permanents target opponent "
    "controls as you cast this spell": (
        "",
        [
            "(what: [Opponent])",
            f"(what: [{MY_DEAD}], min: N(0), max: Count(All([Color(Black), ControlledBy(Target(0))])))",
        ],
        ["Move(what: Target(1), to: Hand)"],
    ),
    "target creature loses all landwalk abilities until end of turn": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            # Nonbasic landwalk is one of them, too. [CR 702.14a]
            "Lasting(what: Target(0), does: [Lose([Landwalk])])"
        ],
    ),
    "target creature loses first strike or swampwalk until end of turn": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            'ChooseWord(from: Named(["first strike", "swampwalk"]), slot: "word")',
            when(
                'Chose("word", "swampwalk")',
                ['Lasting(what: Target(0), does: [LoseThese([Landwalk([Subtype("Swamp")])])])'],
                ["Lasting(what: Target(0), does: [Lose([FirstStrike])])"],
            ),
        ],
    ),
    'create Jumblebones, a legendary 2/1 black Skeleton creature token with "Jumblebones can\'t block" and "When Jumblebones leaves '
    'the battlefield, return target card named Ozox, the Clattering King from your graveyard to your hand."': (
        "",
        [],
        [
            'Create(token: New(name: "Jumblebones", supertypes: [Legendary], colors: [Black], types: [Creature], '
            'subtypes: ["Skeleton"], power: N(2), toughness: N(1), abilities: [Cant(what: Block(what: [This])), '
            "Triggered(when: Moves(what: [This], from: Battlefield), body: (targets: [(what: "
            f'[Named("Ozox, the Clattering King"), {MY_DEAD}])], effects: [Move(what: Target(0), to: Hand)]))]))'
        ],
    ),
}


@rule(any_of(SOLO))
def solo(t: Text, m: re.Match[str]) -> list[str]:
    return as_said(SOLO, t, m)


@more("condition", r"(?:it|he|she|~) wasn't an? ([A-Z][a-z]+)")
def was_not_one(t: Text, m: re.Match[str]) -> str:
    """ "When ~ dies, if he wasn't a Spirit": as it was on the battlefield."""
    return t.condition(f"it was a {m[1]}").join(("Not(", ")"))
