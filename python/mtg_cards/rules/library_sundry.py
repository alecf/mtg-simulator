"""Cards between zones: more of what one card says, from its whole text."""

from __future__ import annotations

import re

from ..parse import MILLED_TO, Parser, Text, more, rule
from .choices_lone import Table, any_of, as_said, when
from .choices_single import look
from .choices_solo import token
from .combat import exile_instead
from .library import first_rule
from .library_left import forget
from .library_unique import (
    ALL,
    CREATURE,
    IT,
    LAND,
    MINE,
    NOTHING,
    ONE,
    OPPONENT,
    THEIRS,
    TOP,
    cards,
    is_,
    play,
)
from .statics_replace import EVENTS, Event

ENTERS = "Moves(what: [This], to: Battlefield"
HERS = "TriggeringPlayer"
LANDS = f"DifferentNames(All([{LAND}, ControlledBy(You)]))"
SWUNG = "tapped: true, combat: Attacking()"

SUNDRY: Table = {
    # ---- Hands ----
    "draw a card. Then discard a card unless you control five or more differently named lands": (
        "",
        [],
        ["Draw(who: You)", when(f"Compare({LANDS}, Lt, N(5))", ["Discard(who: You)"])],
    ),
    "each player may reveal any number of creature cards from their hand. Then each player creates a 2/2 green Bear creature token "
    "for each card they revealed this way": (
        "",
        [],
        [
            NOTHING.format('"all"'),
            'ForEach(what: Players, slot: "p", do: ['
            f'Choose(who: Slot("p"), from: [In(Hand), OwnedBy(Slot("p")), {CREATURE}], min: N(0), max: N(1000), slot: "one"), '
            f'Note(what: Each([{ALL}, {ONE}]), slot: "all")])',
            # Nobody sees what the others reveal before having chosen. [CR 101.4a]
            f"Reveal(what: {ALL})",
            'ForEach(what: Players, slot: "p", do: [Create(who: Slot("p"), '
            f"count: Count({cards(ALL, 'OwnedBy(Slot(#p#))')}), token: {token(2, 2, 'Green', 'Bear')})])".replace(
                "#", '"'
            ),
        ],
    ),
    "return to its owner's hand each creature that player controls with power greater than the number of cards in their hand": (
        "Step(",
        [],
        [
            f"Move(what: All([{CREATURE}, ControlledBy({HERS}), Power(Gt, HandSize({HERS}))]), to: Hand)"
        ],
    ),
    "that player may draw a card. If they do, they can't attack this turn and you put a peace counter on ~": (
        "Step(",
        [],
        [
            f"May(who: {HERS}, then: [Draw(who: {HERS}), "
            f"Rules(rules: [Cant(what: Attack(what: [ControlledBy({HERS})]))]), "
            'PutCounters(kind: "peace", on: This)])'
        ],
    ),
    "draw a card. If it's a Saga spell, ~ deals 2 damage to each opponent": (
        "Casts(",
        [],
        [
            "Draw(who: You)",
            when(is_("Triggering", 'Subtype("Saga")'), ["Damage(to: Opponents, amount: N(2))"]),
        ],
    ),
    "discard any number of cards at random. Creatures you control get +1/+0 until end of turn for each card discarded this way": (
        "",
        [],
        [
            'ChooseNumber(max: HandSize(You), slot: "many")',
            'Discard(who: You, count: Stored("many"), random: true)',
            f'Lasting(what: All([{CREATURE}, ControlledBy(You)]), does: [Boost(power: Stored("many"))])',
        ],
    ),
    "target opponent may have you draw a card. If they don't, they lose 4 life and you surveil 1": (
        "",
        [OPPONENT],
        [
            "May(who: Target(0), then: [Draw(who: You)], "
            "or_else: [LoseLife(who: Target(0), amount: N(4)), Act(act: Surveil, count: N(1))])"
        ],
    ),
    "you may put a creature card from your hand onto the battlefield. If that card is an enchantment card, it enters tapped and "
    "attacking": (
        "Attacks(",
        [],
        [
            f'Choose(from: [{MINE}, {CREATURE}], min: N(0), slot: "one")',
            when(
                is_(ONE, "Type(Enchantment)"),
                [f"Move(what: {ONE}, to: Battlefield, {SWUNG})"],
                [f"Move(what: {ONE}, to: Battlefield)"],
            ),
        ],
    ),
    "draw a card. Then you may put a creature card with mana value 3 or less from your hand onto the battlefield. It enters tapped "
    "and attacking and gains indestructible until end of turn": (
        "Attacks(",
        [],
        [
            "Draw(who: You)",
            f'Choose(from: [{MINE}, {CREATURE}, ManaValue(Le, N(3))], min: N(0), slot: "one")',
            f'Move(what: {ONE}, to: Battlefield, {SWUNG}, slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Keyword(Indestructible)])])",
        ],
    ),
    "you may put a creature card with total power and toughness 5 or less from your hand onto the battlefield. That creature gains "
    "haste. At the beginning of the next end step, sacrifice that creature": (
        "",
        [],
        [
            f'Choose(from: [{MINE}, {CREATURE}, PowerAndToughness(Le, N(5))], min: N(0), slot: "one")',
            f'Move(what: {ONE}, to: Battlefield, slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Keyword(Haste)])], until: Forever)",
            "Delayed(ability: (when: Step(step: End, whose: Players), body: "
            f"(effects: [Sacrifice(who: You, what: [Among({IT})])])))",
        ],
    ),
    "choose target opponent and up to one target creature they control. They reveal their hand. You may exile a nonland card from "
    "their hand or the chosen creature until ~ leaves the battlefield": (
        ENTERS,
        [OPPONENT, f"(what: [{CREATURE}, ControlledBy(Target(0))], min: N(0))"],
        [
            f"Reveal(what: All([{THEIRS}]))",
            f'Note(what: Each([All([{THEIRS}, Not({LAND})]), Target(1)]), slot: "all")',
            f'Choose(from: [OneOf([In(Hand), In(Battlefield)]), Among({ALL})], min: N(0), slot: "one")',
            f"ExileUntilLeaves(what: {ONE})",
        ],
    ),
    # ---- Libraries ----
    "reveal the top card of your library. You may cast that card without paying its mana cost if that spell's mana value is equal to "
    "or less than the number of differently named lands you control. If it's a land card, you may put it onto the battlefield "
    "tapped. If that card is still on top of your library, draw a card": (
        "",
        [],
        [
            NOTHING.format('"one"'),
            look("N(1)", shown=""),
            when(
                is_(TOP, f"Not({LAND})"),
                [f'CastFree(what: {TOP}, only: [ManaValue(Le, {LANDS})], slot: "one")'],
                [f'May(then: [Move(what: {TOP}, to: Battlefield, tapped: true, slot: "one")])'],
            ),
            when(f"AllOf([{is_(TOP)}, Compare(Count({ONE}), Eq, N(0))])", ["Draw(who: You)"]),
        ],
    ),
    "choose up to seven face-up exiled cards you own. Exile all the cards from your library, then put the chosen cards on top of "
    "your library": (
        "",
        [],
        [
            "Choose(from: [In(Exile), OwnedBy(You), Not(FaceDown)], min: N(0), max: N(7), ordered: true, "
            'slot: "one")',
            "Move(what: All([In(Library), OwnedBy(You)]), to: Exile)",
            f"Move(what: {ONE}, to: Library)",
        ],
    ),
    "reveal the top four cards of your library. You may put a creature card from among them onto the battlefield. It gains "
    '"At the beginning of your end step, return ~ to its owner\'s hand." Then put the rest of the cards revealed this way on the '
    "bottom of your library in any order": (
        "",
        [],
        [
            look("N(4)", shown=""),
            f'Choose(from: [In(Library), Among({TOP}), {CREATURE}], min: N(0), slot: "one")',
            f'Move(what: {ONE}, to: Battlefield, slot: "it")',
            f"Lasting(what: {IT}, does: [Gain([Triggered(when: Step(step: End, whose: You), body: "
            "(effects: [Move(what: This, to: Hand)]))])], until: Forever)",
            f'Choose(from: [In(Library), Among({TOP})], min: N(1000), max: N(1000), ordered: true, slot: "all")',
            f"Move(what: {ALL}, to: Library, bottom: true)",
        ],
    ),
    "each player reveals the top card of their library, then draws a card. ~ deals X damage to a random opponent, where X is the "
    "greatest mana value among cards revealed this way": (
        "",
        [],
        [
            'Note(what: Top(of: Players), slot: "top")',
            f"Reveal(what: {TOP})",
            f'Remember(slot: "many", value: Highest(ManaValue, {TOP}))',
            "Draw(who: Players)",
            'Choose(random: true, from: [Opponent], slot: "one")',
            f'Damage(to: {ONE}, amount: Stored("many"))',
        ],
    ),
    "mill three cards. You may put an artifact card with mana value 2 or 3 from among them into your hand": (
        "",
        [],
        [
            'Mill(who: You, count: N(3), slot: "all")',
            f"Choose(from: [{MILLED_TO}, Among({ALL}), Type(Artifact), "
            'OneOf([ManaValue(Eq, N(2)), ManaValue(Eq, N(3))])], min: N(0), slot: "one")',
            f"Move(what: {ONE}, to: Hand)",
        ],
    ),
    "count the colors of the sacrificed creature, then search your library for a creature card that's exactly that many colors plus "
    "one. Exile that card, then shuffle. You may cast the exiled card": (
        "",
        [],
        [
            'Remember(slot: "many", value: ColorsAmong(Slot("sacrificed")))',
            f'Search(what: [{CREATURE}, ColorCount(Eq, Sum([N(1), Stored("many")]))], slot: "one")',
            f'Move(what: {ONE}, to: Exile, slot: "it")',
            "Shuffle()",
            # Now or never. [CR 608.2g]
            f"CastPaying(what: {IT})",
        ],
    ),
    # ---- Exile ----
    "exile the top card of your library. For as long as that card remains exiled, you may play it if you control a Kavu": (
        "",
        [],
        [
            'Move(what: Top(), to: Exile, slot: "it")',
            play(IT, "Forever", 'only_if: Some(Exists([Subtype("Kavu"), ControlledBy(You)]))'),
        ],
    ),
    "each opponent exiles the top X cards of their library, where X is the number of differently named lands you control. For each "
    "opponent, choose a land card that player owns exiled this way. You may play the chosen cards for as long as they remain exiled": (
        "",
        [],
        [
            f'Move(what: Top(of: Opponents, count: {LANDS}), to: Exile, slot: "it")',
            NOTHING.format('"all"'),
            'ForEach(what: Opponents, slot: "p", do: ['
            f'Choose(from: [In(Exile), Among({IT}), {LAND}, OwnedBy(Slot("p"))], slot: "one"), '
            f'Note(what: Each([{ALL}, {ONE}]), slot: "all")])',
            play(ALL, "Forever"),
        ],
    ),
    "exile ~, all creatures and planeswalkers with mana value less than or equal to the number of void counters on it, and all "
    "creature and planeswalker cards in graveyards with mana value less than or equal to the number of void counters on it": (
        "",
        [],
        [
            'Remember(slot: "many", value: Counters("void", This))',
            "Move(what: Each([This, "
            + ", ".join(
                f'All([In({zone}), OneOf([{CREATURE}, Type(Planeswalker)]), ManaValue(Le, Stored("many"))])'
                for zone in ("Battlefield", "Graveyard")
            )
            + "]), to: Exile)",
        ],
    ),
    "an opponent chooses a permanent you control other than ~ and exiles it": (
        ENTERS,
        [],
        [
            'Choose(from: [Opponent], slot: "p")',
            'Choose(who: Slot("p"), from: [ControlledBy(You), Other], slot: "one")',
            f"Move(what: {ONE}, to: Exile)",
        ],
    ),
    # ---- Back to a hand ----
    "return up to one target non-Faerie, nonland permanent you control to its owner's hand. If a permanent was returned this way, "
    "put a +1/+1 counter on ~": (
        "",
        [f'(what: [Not(Subtype("Faerie")), Not({LAND}), ControlledBy(You)], min: N(0))'],
        [
            'Move(what: Target(0), to: Hand, slot: "it")',
            when(is_(IT, "In(Hand)"), ['PutCounters(kind: "+1/+1", on: This)']),
        ],
    ),
    "return one or two target nonland permanents to their owners' hands. Then if you control a Merfolk, create a 1/1 white and blue "
    "Merfolk creature token for each permanent returned to its owner's hand this way": (
        "",
        [f"(what: [Not({LAND}), In(Battlefield)], max: N(2))"],
        [
            'Move(what: Target(0), to: Hand, slot: "it")',
            f'Remember(slot: "many", value: Count({cards(IT, "In(Hand)")}))',
            when(
                'Exists([Subtype("Merfolk"), ControlledBy(You)])',
                [f'Create(count: Stored("many"), token: {token(1, 1, "White, Blue", "Merfolk")})'],
            ),
        ],
    ),
    "return target creature you control and each Aura attached to it to their owners' hands": (
        "",
        [f"(what: [{CREATURE}, ControlledBy(You)])"],
        [
            'Move(what: Each([Target(0), All([Subtype("Aura"), AttachedTo([Among(Target(0))])])]), to: Hand)'
        ],
    ),
    "return another target permanent you control and all Auras you control attached to it to their owner's hand": (
        "",
        ["(what: [ControlledBy(You), Other])"],
        [
            'Move(what: Each([Target(0), All([Subtype("Aura"), ControlledBy(You), AttachedTo([Among(Target(0))])])]), to: Hand)'
        ],
    ),
}


@rule(any_of(SUNDRY))
def sundry(t: Text, m: re.Match[str]) -> list[str]:
    return as_said(SUNDRY, t, m)


@first_rule(r"exile all cards that are black or red from all graveyards")
def black_or_red(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    return ["Move(what: All([In(Graveyard), OneOf([Color(Black), Color(Red)])]), to: Exile)"]


@first_rule(r"you and another target (player|opponent) each ([^.]+)")
def both_of_you(t: Text, m: re.Match[str]) -> list[str]:
    """ "You and another target player each draw a card"."""
    n = re.fullmatch(r"draws? (a|two|three) cards?", m[2])
    if not n:
        return t.clause(f"!{m[0]}")
    t.targets.append("(what: [Player, Not(Among(You))])")
    t.players.append(True)
    forget(t)
    return [f"Draw(who: Each([You, Target({len(t.targets) - 1})]), count: {t.amount(n[1])})"]


@first_rule(r"choose a color of a card in your graveyard\. Add one mana of that color")
def color_of_the_dead(t: Text, m: re.Match[str]) -> list[str]:
    forget(t)
    return ["AddManaOf(choices: ColorsOf(All([In(Graveyard), OwnedBy(You)])))"]


@more(
    "static",
    r"You may cast (?:~|this card) from your graveyard if you pay \{1\} more to cast it for each other creature card in your graveyard\.",
)
def dearer_from_there(t: Text, m: re.Match[str]) -> list[str]:
    each = f"Count(All([{CREATURE}, In(Graveyard), OwnedBy(You), Other]))"
    return [f"MayCastFrom(zones: [Graveyard], plus: [Generic({each})])"]


@more(
    "cost",
    r"Exile this card and two other cards named (?:~|[A-Z][\w' ]+) from your graveyard",
)
def three_of_a_name(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    f = f'[Named("{t.cards.name}"), In(Graveyard), OwnedBy(You), Other]'
    return ["Exile(what: [This])", f"Exile(what: {f}, count: N(2))"], "Graveyard"


@first_rule(
    r"~ deals 2 damage to target creature or planeswalker\. If this spell was bargained, instead it deals 3 damage to that permanent and you scry 1\. If a "
    r"permanent dealt damage by ~ would die this turn, exile it instead"
)
def torched(t: Text, m: re.Match[str]) -> list[str]:
    ref = t.target("target creature or planeswalker")
    forget(t)
    return [
        when(
            'Paid("Bargain")',
            [f'Damage(to: {ref}, amount: N(3), dealt: "it")', "Act(act: Scry, count: N(1))"],
            [f'Damage(to: {ref}, amount: N(2), dealt: "it")'],
        ),
        exile_instead([f"Among({IT})"]),
    ]


def black_or_red_would_go(p: Parser, m: re.Match[str]) -> Event:
    """A token too, and from wherever it is."""
    return Event(
        "Move(what: [OneOf([Color(Black), Color(Red)])], to: Graveyard)",
        it="Triggering",
        anywhere=True,
    )


# Before the event that reads all cards of a kind.
EVENTS.insert(
    0,
    (
        re.compile(
            r"a black or red permanent, spell, or card not on the battlefield would be put into a graveyard"
        ),
        black_or_red_would_go,
    ),
)


@more("condition", r"you control (\w+) or more differently named lands")
def many_lands(t: Text, m: re.Match[str]) -> str:
    return f"Compare({LANDS}, Ge, {t.amount(m[1])})"


@first_rule(r"~'s base power and toughness become (\d+)/(\d+)")
def another_size(t: Text, m: re.Match[str]) -> list[str]:
    """For good, as no time is given. [CR 611.2a]"""
    forget(t)
    size = f"Base(power: N({m[1]}), toughness: N({m[2]}))"
    return [f"Lasting(what: This, does: [{size}], until: Forever)"]
