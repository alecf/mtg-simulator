"""Cards between zones: what one card says, from its whole text, one instruction after the other."""

from __future__ import annotations

import re

from ..parse import Refused, Text, listing, more, rule
from .choices_lone import Table, any_of, as_said, when
from .choices_single import look, pick
from .library import first_rule, known
from .library_casting import ANY_MANA, any_mana
from .library_left import forget
from .library_more import EXILED

CREATURE, LAND = "Type(Creature)", "Type(Land)"
CARDS = "OneOf([Type(Instant), Type(Sorcery)])"
IT, TOP, ONE, ALL = 'Slot("it")', 'Slot("top")', 'Slot("one")', 'Slot("all")'
MINE, THEIRS = "In(Hand), OwnedBy(You)", "In(Hand), OwnedBy(Target(0))"
YARD = "In(Graveyard), OwnedBy(You)"
OPPONENT, PLAYER = "(what: [Opponent])", "(what: [Player])"
DIES = "Moves(what: ["
ANY = "min: N(0), max: N(1000)"
NOTHING = "Note(what: Each([]), slot: {})"
#: The rest of what was turned over, at the bottom.
UNDER = "Move(what: Those({}, [In(Library)]), to: Library, bottom: true, random: true)"


def is_(ref: str, *what: str) -> str:
    return f"Is({ref}, [{', '.join(what)}])"


def play(what: str, until: str = "", *more_: str) -> str:
    """ "You may play it", for this turn or as long as it says."""
    extra = "".join(f", {x}" for x in more_)
    time = f", until: {until}" if until else ""
    return f"Rules(rules: [MayPlay(what: {what}{extra})]{time})"


def cards(ref: str, *what: str) -> str:
    return f"Those({ref}, [{', '.join(what)}])"


UNIQUE: Table = {
    # ---- Hands and libraries ----
    "shuffle any number of cards from your hand into your library, then draw that many cards": (
        "",
        [],
        [
            f'Choose(from: [{MINE}], {ANY}, slot: "it")',
            f"Move(what: {IT}, to: Library)",
            'ThisWay("shuffled")',
            "Shuffle()",
            'Draw(who: You, count: Count(Slot("shuffled")))',
        ],
    ),
    "shuffle a card from your hand into your library. If you do, draw two cards at the beginning of the next turn's upkeep": (
        "",
        [],
        [
            f'Choose(from: [{MINE}], slot: "it")',
            when(
                is_(IT),
                [
                    f"Move(what: {IT}, to: Library)",
                    "Shuffle()",
                    "Delayed(ability: (when: Step(step: Upkeep, whose: Players), body: (effects: [Draw(who: You, count: N(2))])))",
                ],
            ),
        ],
    ),
    "you shuffle up to four cards from your graveyard into your library": (
        "also",
        [],
        [
            f'Choose(from: [{YARD}], min: N(0), max: N(4), slot: "it")',
            f"Move(what: {IT}, to: Library)",
            "Shuffle()",
        ],
    ),
    "target player puts the bottom card of their library into their graveyard. If it's a creature card, you create a 2/2 black "
    "Zombie creature token": (
        "",
        [PLAYER],
        [
            'Move(what: Bottom(of: Target(0)), to: Graveyard, slot: "it")',
            when(
                is_(IT, CREATURE),
                [
                    'Create(token: New(colors: [Black], types: [Creature], subtypes: ["Zombie"], power: N(2), toughness: N(2)))'
                ],
            ),
        ],
    ),
    "draw a card if you control a creature with a counter on it. If you don't draw a card this way, put a +1/+1 counter on ~": (
        "",
        [],
        [
            NOTHING.format('"it"'),
            when("{?you control a creature with a counter on it?}", ['Draw(who: You, slot: "it")']),
            when(f"Not({is_(IT)})", ['PutCounters(kind: "+1/+1", on: This)']),
        ],
    ),
    "look at the top card of your library. If it's a Bison card, you may put it onto the battlefield. If it's a creature card, you "
    "may reveal it and put it into your hand. Otherwise, you may put it into your graveyard": (
        "",
        [],
        [
            look("N(1)"),
            when(
                is_(TOP, 'Subtype("Bison")'),
                [f"May(then: [Move(what: {TOP}, to: Battlefield)])"],
            ),
            # It isn't there any more if it has been put onto the battlefield.
            when(
                is_(cards(TOP, "In(Library)", CREATURE)),
                [
                    f"May(then: [Reveal(what: {cards(TOP, 'In(Library)')}), Move(what: {cards(TOP, 'In(Library)')}, to: Hand)])"
                ],
            ),
            when(
                is_(cards(TOP, "In(Library)", f"Not({CREATURE})")),
                [f"May(then: [Move(what: {cards(TOP, 'In(Library)')}, to: Graveyard)])"],
            ),
        ],
    ),
    "look at the top card of target player's library. If it's a nonland card, you may pay 2 life. If you do, put it into that "
    "player's graveyard": (
        "",
        [PLAYER],
        [
            look("N(1)", "Target(0)"),
            when(
                is_(TOP, f"Not({LAND})"),
                [f"MayPay(cost: [Life(N(2))], then: [Move(what: {TOP}, to: Graveyard)])"],
            ),
        ],
    ),
    "target player reveals their hand and discards all cards with that spell's mana value": (
        "Casts(",
        [PLAYER],
        [
            f"Reveal(what: All([{THEIRS}]))",
            f"Discard(who: Target(0), these: All([{THEIRS}, ManaValue(Eq, ManaValue(Triggering))]))",
        ],
    ),
    "target player reveals their hand and the top card of their library. You choose a card revealed this way. That player puts "
    "the chosen card on the bottom of their library": (
        "",
        [PLAYER],
        [
            f'Note(what: Each([All([{THEIRS}]), Top(of: Target(0))]), slot: "all")',
            f"Reveal(what: {ALL})",
            f'Choose(from: [OneOf([In(Hand), In(Library)]), Among({ALL})], slot: "one")',
            f"Move(what: {ONE}, to: Library, bottom: true)",
        ],
    ),
    "target opponent reveals X cards from their hand, where X is the number of Goblins you control. You choose one of those "
    "cards. That player exiles it. If an instant or sorcery card is exiled this way, you may cast it for as long as you control "
    "~, and mana of any type can be spent to cast that spell": (
        "",
        [OPPONENT],
        [
            'Remember(slot: "many", value: Count(All([Subtype("Goblin"), ControlledBy(You)])))',
            f'Choose(who: Target(0), from: [{THEIRS}], min: Stored("many"), max: Stored("many"), slot: "all")',
            f"Reveal(what: {ALL})",
            f'Choose(from: [In(Hand), Among({ALL})], slot: "one")',
            f'Move(what: {ONE}, to: Exile, slot: "it")',
            play(
                cards(IT, CARDS),
                "While(Is(This, [In(Battlefield), ControlledBy(You)]))",
                "any_mana: true",
            ),
        ],
    ),
    "target opponent reveals their hand. You may choose a nonland card from it. If you do, they discard it. Otherwise, you may put "
    "a face-up exiled card they own into their graveyard": (
        "",
        [OPPONENT],
        [
            f"Reveal(what: All([{THEIRS}]))",
            f'Choose(from: [{THEIRS}, Not({LAND})], min: N(0), slot: "one")',
            when(
                is_(ONE),
                [f"Discard(who: Target(0), these: {ONE})"],
                [
                    'Choose(from: [In(Exile), OwnedBy(Target(0)), Not(FaceDown)], min: N(0), slot: "it")',
                    f"Move(what: {IT}, to: Graveyard)",
                ],
            ),
        ],
    ),
    "target opponent reveals their hand. You choose an artifact or creature card from it, then choose an artifact or creature card "
    "from their graveyard. Exile the chosen cards": (
        "",
        [OPPONENT],
        [
            f"Reveal(what: All([{THEIRS}]))",
            f'Choose(from: [{THEIRS}, OneOf([Type(Artifact), {CREATURE}])], slot: "one")',
            f'Choose(from: [In(Graveyard), OwnedBy(Target(0)), OneOf([Type(Artifact), {CREATURE}])], slot: "it")',
            f"Move(what: Each([{ONE}, {IT}]), to: Exile)",
        ],
    ),
    "target opponent reveals their hand. You choose from it a nonland card with mana value 3 or less and a card with mana value 4 "
    "or greater. That player discards those cards": (
        "",
        [OPPONENT],
        [
            f"Reveal(what: All([{THEIRS}]))",
            f'Choose(from: [{THEIRS}, Not({LAND}), ManaValue(Le, N(3))], slot: "one")',
            f'Choose(from: [{THEIRS}, ManaValue(Ge, N(4))], slot: "it")',
            f"Discard(who: Target(0), these: Each([{ONE}, {IT}]))",
        ],
    ),
    # ---- Exiled, and played for a time ----
    "each opponent exiles the top card of their library. You may cast spells from among those cards this turn. If you cast a spell "
    "this way, pay life equal to that spell's mana value rather than pay its mana cost": (
        "",
        [],
        [
            'Move(what: Top(of: Opponents), to: Exile, slot: "it")',
            play(cards(IT, f"Not({LAND})"), "", "paying: Some([Life(ManaValue(This))])"),
        ],
    ),
    "exile the top card of your library. Until your next turn, you may cast it if it's an instant or sorcery spell": (
        "",
        [],
        [
            'Move(what: Top(), to: Exile, slot: "it")',
            play(cards(IT, CARDS, f"Not({LAND})"), "NextTurn(You)"),
        ],
    ),
    "exile the top two cards of your library. Until your next end step, you may play one of those cards": (
        "",
        [],
        [
            'Move(what: Top(count: N(2)), to: Exile, slot: "it")',
            play(IT, "NextStepOf(End, You)", "once: true"),
        ],
    ),
    "exile the top ten cards of your library. You may cast spells with exactly three colors from among them this turn": (
        "",
        [],
        [
            'Move(what: Top(count: N(10)), to: Exile, slot: "it")',
            play(cards(IT, "ColorCount(Eq, N(3))", f"Not({LAND})")),
        ],
    ),
    "each player exiles the top seven cards of their library. Until your next turn, players may play cards they exiled this way, "
    "and they can't play cards from their hand": (
        "",
        [],
        [
            'Move(what: Top(of: Players, count: N(7)), to: Exile, slot: "it")',
            f"Rules(rules: [MayPlay(what: {IT}, by_owner: true), Cant(what: PlayLandsFrom(Players, Hand)), "
            "Cant(what: Use(Spells(cast_by: Players, from: [Hand])))], until: NextTurn(You))",
        ],
    ),
    "exile it if it's an instant or sorcery card. You may cast that card until the end of your next turn": (
        DIES,
        [],
        [
            when(
                is_("Now(Triggering)", CARDS, "In(Graveyard)"),
                [
                    'Move(what: Now(Triggering), to: Exile, slot: "it")',
                    play(cards(IT, f"Not({LAND})"), "EndOfNextTurn(You)"),
                ],
            )
        ],
    ),
    "search target opponent's library for a card and exile it. Then that player shuffles. Until the beginning of your next upkeep, "
    "you may play that card. At the beginning of your next upkeep, if you haven't played it, put it into its owner's graveyard": (
        "",
        [OPPONENT],
        [
            'Search(of: Target(0), slot: "one")',
            f'Move(what: {ONE}, to: Exile, slot: "it")',
            "Shuffle(who: Target(0))",
            play(IT, "NextStepOf(Upkeep, You)"),
            "Delayed(ability: (when: Step(step: Upkeep, whose: You), body: "
            f"(effects: [Move(what: {cards(IT, 'In(Exile)')}, to: Graveyard)])))",
        ],
    ),
    # ---- Until there is one like that ----
    "target permanent's controller sacrifices it. If the player does, they reveal cards from the top of their library until they "
    "reveal a permanent card that shares a card type with the sacrificed permanent, put that card onto the battlefield, then "
    "shuffle": (
        "",
        ["(what: [In(Battlefield)])"],
        [
            'Note(what: Controller(Target(0)), slot: "who")',
            'Sacrifice(who: Slot("who"), what: [Among(Target(0))], slot: "one")',
            when(
                f"Compare(Count({ONE}), Ge, N(1))",
                [
                    f'Note(what: TopUntil(of: Slot("who"), what: [Not({CARDS}), SharesCardType(Target(0))]), slot: "top")',
                    f"Reveal(what: {TOP})",
                    f'Move(what: {cards(TOP, f"Not({CARDS})", "SharesCardType(Target(0))")}, to: Battlefield, under: Player(Slot("who")))',
                    'Shuffle(who: Slot("who"))',
                ],
            ),
        ],
    ),
    "reveal cards from the top of your library until you reveal X nonland cards, where X is the number of colors among permanents "
    "you control. For each of those colors, you may exile a card of that color from among the revealed cards. Then shuffle. You may "
    "cast the exiled cards this turn": (
        "",
        [],
        [
            'Remember(slot: "many", value: ColorsAmong(All([ControlledBy(You)])))',
            NOTHING.format('"top"'),
            when(
                'Compare(Stored("many"), Ge, N(1))',
                [
                    f'Note(what: TopUntil(what: [Not({LAND})], count: Stored("many")), slot: "top")',
                    f"Reveal(what: {TOP})",
                ],
            ),
            NOTHING.format('"all"'),
            *(
                when(
                    f"Exists([Color({c}), ControlledBy(You)])",
                    [
                        f'Choose(from: [In(Library), Among({TOP}), Color({c}), Not(Among({ALL}))], min: N(0), slot: "one")',
                        f'Note(what: Each([{ALL}, {ONE}]), slot: "all")',
                    ],
                )
                for c in ("White", "Blue", "Black", "Red", "Green")
            ),
            f'Move(what: {ALL}, to: Exile, slot: "it")',
            "Shuffle()",
            play(cards(IT, f"Not({LAND})")),
        ],
    ),
    "each player shuffles all creatures they own into their library. Each player who shuffled a nontoken creature into their "
    "library this way reveals cards from the top of their library until they reveal a creature card, then puts that card onto the "
    "battlefield and the rest on the bottom of their library in a random order": (
        "",
        [],
        [
            f'Move(what: All([{CREATURE}, In(Battlefield)]), to: Library, slot: "it")',
            NOTHING.format('"who"'),
            NOTHING.format('"all"'),
            'ForEach(what: Players, slot: "p", do: ['
            + when(
                f"Compare(Count({cards(IT, 'In(Library)', 'Not(Token)', 'OwnedBy(Slot(#p#))')}), Ge, N(1))".replace(
                    "#", '"'
                ),
                ['Note(what: Each([Slot("who"), Slot("p")]), slot: "who")'],
            )
            + "])",
            "Shuffle(who: Players)",
            'ForEach(what: Slot("who"), slot: "p", do: ['
            f'Note(what: TopUntil(of: Slot("p"), what: [{CREATURE}]), slot: "top"), Reveal(what: {TOP}), '
            f'Note(what: Each([{ALL}, {TOP}]), slot: "all")])',
            f"Move(what: {cards(ALL, CREATURE)}, to: Battlefield, under: Owner)",
            UNDER.format(ALL),
        ],
    ),
    "reveal cards from the top of your library until you reveal two land cards. Put those land cards onto the battlefield and the "
    "rest on the bottom of your library in a random order. Sacrifice those lands at the beginning of your next end step": (
        "",
        [],
        [
            f'Note(what: TopUntil(what: [{LAND}], count: N(2)), slot: "top")',
            f"Reveal(what: {TOP})",
            f'Move(what: {cards(TOP, LAND)}, to: Battlefield, slot: "it")',
            UNDER.format(TOP),
            "Delayed(ability: (when: Step(step: End, whose: You), body: "
            f"(effects: [Sacrifice(who: You, what: [Among({IT})], count: N(2))])))",
        ],
    ),
    "target opponent exiles cards from the top of their library until they exile a creature card. Assimilate that card. They put "
    "the rest on the bottom in a random order": (
        "",
        [OPPONENT],
        [
            f'ExileUntil(who: Target(0), until: [{CREATURE}], slot: "it", all: "all")',
            f"Act(act: Assimilate, what: {IT})",
            f"Move(what: {cards(ALL, 'In(Exile)', f'Not(Among({IT}))')}, to: Library, bottom: true, random: true)",
        ],
    ),
    "each opponent reveals cards from the top of their library until they reveal a creature card. Assimilate one of the creature "
    "cards revealed this way. Then each opponent puts the other cards they revealed this way on the bottom of their library in a "
    "random order": (
        "",
        [],
        [
            NOTHING.format('"all"'),
            'ForEach(what: Opponents, slot: "p", do: ['
            f'Note(what: TopUntil(of: Slot("p"), what: [{CREATURE}]), slot: "top"), Reveal(what: {TOP}), '
            f'Note(what: Each([{ALL}, {TOP}]), slot: "all")])',
            f'Choose(from: [In(Library), Among({ALL}), {CREATURE}], slot: "one")',
            f"Act(act: Assimilate, what: {ONE})",
            # The chosen one isn't among the others, even if it couldn't enter.
            UNDER.format(cards(ALL, f"Not(Among({ONE}))")),
        ],
    ),
    "reveal the top thirteen cards of your library. Put a random creature card from among them onto the battlefield. Put the rest "
    "on the bottom of your library in a random order": (
        "",
        [],
        [
            look("N(13)", shown=""),
            f'Choose(random: true, from: [In(Library), Among({TOP}), {CREATURE}], slot: "one")',
            f"Move(what: {ONE}, to: Battlefield)",
            UNDER.format(TOP),
        ],
    ),
    "look at the top four cards of your library. You may reveal a creature or land card from among them and put it into your hand. "
    "If you gained life this turn, you may instead reveal two creature and/or land cards from among them and put them into your "
    "hand. Put the rest on the bottom of your library in a random order": (
        "",
        [],
        [
            look("N(4)"),
            pick(
                f"OneOf([{CREATURE}, {LAND}])",
                most="If(Happened(when: GainsLife(who: You)), N(2), N(1))",
            ),
            f"Reveal(what: {ONE})",
            f"Move(what: {ONE}, to: Hand)",
            UNDER.format(TOP),
        ],
    ),
    # ---- Out of a graveyard ----
    "mill two cards. Then return a creature card with lesser mana value than the creature that died from your graveyard to your "
    "hand": (
        DIES,
        [],
        [
            "Mill(who: You, count: N(2))",
            f'Choose(from: [{YARD}, {CREATURE}, ManaValue(Lt, ManaValue(Triggering))], slot: "it")',
            f"Move(what: {IT}, to: Hand)",
        ],
    ),
    "you may exile target creature card with lesser power from your graveyard. If you do, create a token that's a copy of that card "
    "and that's tapped and attacking. Exile the token at end of combat": (
        "Attacks(what: [This]",
        [f"(what: [{CREATURE}, {YARD}, Power(Lt, Power(This))])"],
        [
            'May(then: [Move(what: Target(0), to: Exile, slot: "it"), '
            f'Create(token: CopyOf(of: {IT}), tapped: true, combat: Attacking(), slot: "one"), '
            "Delayed(ability: (when: Step(step: EndCombat, whose: Players), body: "
            f"(effects: [Move(what: {ONE}, to: Exile)])))])"
        ],
    ),
    "mill a card and put a bloodstain counter on ~. Then sacrifice it if it has five or more bloodstain counters on it. When you "
    "do, return target creature card from your graveyard to your hand": (
        DIES,
        [],
        [
            "Mill(who: You)",
            'PutCounters(kind: "bloodstain", on: This)',
            when(
                'Compare(Counters("bloodstain", This), Ge, N(5))',
                [
                    "MayPay(must: true, cost: [Sacrifice(what: [This])], then: [Reflexive(body: (targets: "
                    f"[(what: [{CREATURE}, {YARD}])], effects: [Move(what: Target(0), to: Hand)]))])"
                ],
            ),
        ],
    ),
    # ---- Gone, and back ----
    "exile target creature. You draw cards equal to that creature's power. At the beginning of your next upkeep, return that card "
    "to the battlefield under its owner's control. If you do, discard cards equal to that creature's toughness": (
        "",
        [f"(what: [{CREATURE}])"],
        [
            'Move(what: Target(0), to: Exile, slot: "it")',
            "Draw(who: You, count: Power(Target(0)))",
            "Delayed(ability: (when: Step(step: Upkeep, whose: You), body: (effects: ["
            f'Move(what: {IT}, to: Battlefield, under: Owner, slot: "one"), '
            + when(
                is_(ONE, "In(Battlefield)", CREATURE),
                [f"Discard(who: You, count: Toughness({ONE}))"],
            )
            + "])))",
        ],
    ),
    "for each isolation counter on it, exile up to one target nonland permanent an opponent controls until ~ leaves the "
    "battlefield": (
        "Moves(what: [This], to: Battlefield",
        [
            f'(what: [Not({LAND}), ControlledBy(Opponents)], min: N(0), max: Counters("isolation", This))'
        ],
        ["ExileUntilLeaves(what: Target(0))"],
    ),
    "search your library for a Dragon permanent card, put that card onto the battlefield, then shuffle. That Dragon gains haste "
    "until end of turn. Exile it at the beginning of the next end step": (
        "",
        [],
        [
            f'Search(what: [Subtype("Dragon"), Not({CARDS})], slot: "one")',
            f'Move(what: {ONE}, to: Battlefield, slot: "it")',
            "Shuffle()",
            f"Lasting(what: {IT}, does: [Gain([Keyword(Haste)])])",
            "Delayed(ability: (when: Step(step: End, whose: Players), body: "
            f"(effects: [Move(what: {IT}, to: Exile)])))",
        ],
    ),
}


@rule(any_of(UNIQUE))
def unique(t: Text, m: re.Match[str]) -> list[str]:
    return as_said(UNIQUE, t, m)


@first_rule(r"put this card from exile onto the battlefield( tapped)?")
def out_of_exile(t: Text, m: re.Match[str]) -> list[str]:
    """It works only there. [CR 113.6m]"""
    if t.targets or t.works_in not in (None, "", "Battlefield", "Exile"):
        raise Refused(m[0])
    t.works_in = "Exile"
    forget(t)
    return [f"Move(what: This, to: Battlefield{', tapped: true' if m[1] else ''})"]


@more("filters", r"creature card with power or toughness (\d+) or greater")
def one_of_the_two(t: Text, m: re.Match[str]) -> list[str]:
    return [CREATURE, f"OneOf([Power(Ge, N({m[1]})), Toughness(Ge, N({m[1]}))])"]


@first_rule(r"until end of turn, you may play (cards you own|a card) exiled with ~")
def with_this(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    mine = ["OwnedBy(You)"] if m[1] != "a card" else []
    once = ", once: true" if m[1] == "a card" else ""
    these = f'Those(Linked("exiled"), {listing(["In(Exile)", *mine])})'
    return [f"Rules(rules: [MayPlay(what: {these}{once})])"]


@first_rule(
    rf"you may cast (?:it|that card) this turn{ANY_MANA}\. If that spell would be put into (?:a|your) graveyard, exile it instead"
)
def once_and_for_all(t: Text, m: re.Match[str]) -> list[str]:
    card = known(t, "that card")
    if not card or card.many or card.zone != "Exile":
        raise Refused(m[0])
    forget(t)
    rules = [f"MayPlay(what: {cards(card.ref, 'Not(Type(Land))')})", EXILED.format(card.ref)]
    return [*any_mana(m, card.ref), f"Rules(rules: {listing(rules)})"]
