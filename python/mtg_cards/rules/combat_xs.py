"""Numbers that a text defines, and offers, for damage and life; players and creatures of a turn."""

from __future__ import annotations

import re

from ..parse import Parser, Refused, Text, last_rule, listing, more, rule
from .combat import aim, whom

NUMBER = r"(?<![\w\"{])X(?![\w\"}])"


# ---- What X is ----


@more("value", r"([^,.\"]+) minus (the [^,.\"]+|your [^,.\"]+)")
def less(t: Text, m: re.Match[str]) -> str:
    return f"Sum([{t.value(m[1])}, Times(-1, {t.value(m[2])})])"


@more("value", r"the life total of an opponent with the most life")
def the_healthiest(t: Text, m: re.Match[str]) -> str:
    return "Highest(Life, Opponents)"


@more(
    "value",
    r"the number of spells you've cast (?:this turn )?from anywhere other than your hand(?: this turn)?",
)
def from_elsewhere(t: Text, m: re.Match[str]) -> str:
    if m[0].count("this turn") != 1:
        raise Refused(m[0])
    return "HowOften(when: Casts(who: You, what: [Not(CastFrom(Hand))]))"


@more("value", r"(the number of cards) with a cycling ability (in .+)")
def that_cycle(t: Text, m: re.Match[str]) -> str:
    return t.value(f"{m[1]} with cycling {m[2]}")


@more(
    "value",
    r"(twice )?the (?:amount of )?damage (?:already )?dealt to you (?:so far )?this turn by ([a-z]+s)",
)
def hurt_by_those(t: Text, m: re.Match[str]) -> str:
    n = f"HowMuch(when: Damage(source: {listing(t.filters(m[2]))}, to: [Among(You)]))"
    return f"Times(2, {n})" if m[1] else n


@rule(
    r"(~|it) deals X damage divided as you choose among (any number of target [^,.\"]+), where X is (the number of [^.\"]+)"
)
def shared_out(t: Text, m: re.Match[str]) -> list[str]:
    """How much it is, is known when it is divided. [CR 601.2d]"""
    if t.targets or t.has_x:
        raise Refused(m[0])
    n = t.value(re.sub(r" on it$", " on ~", m[3]))
    ref = aim(t, m[2], divide=n)
    return [f"Damage(to: {ref}, amount: Divided)"]


@rule(
    r"((?:~|it) deals .+? damage to .+?),? and half X damage, rounded (up|down), to (you|each player)"
)
def and_half(t: Text, m: re.Match[str]) -> list[str]:
    first = t.clause(m[1])
    up = ", up: true" if m[2] == "up" else ""
    return [*first, f"Damage(to: {whom(t, m[3])}, amount: Half(of: {t.x()}{up}))"]


@rule(
    r"(prevent the next )X( damage that would be dealt to [^.,\"]+ this turn), where X is ([^.\"]+)(\. If damage is prevented this way, [^.\"]+)"
)
def as_many_of_it(t: Text, m: re.Match[str]) -> list[str]:
    if t.has_x:
        raise Refused(m[0])
    n = t.value(m[3])
    t.has_x = True
    try:
        does = t.clause(f"{m[1]}X{m[2]}{m[4]}")
    finally:
        t.has_x = t.used_x = False
    return [re.sub(NUMBER, n, d) for d in does]


@rule(
    r"((?:~|it) deals .+? damage to .+?),? and (?:an additional (\d+) damage|(\d+) additional damage) to (each [^.,\"]+)"
)
def and_more_to_those(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"{m[1]} and {m[2] or m[3]} damage to {m[4]}")


@rule(
    r"(?:~|it) deals (\d+) damage to each creature for each (Aura|Equipment) attached to (?:it|that creature)"
)
def for_what_it_wears(t: Text, m: re.Match[str]) -> list[str]:
    worn = f'Count(All([Subtype("{m[2]}"), AttachedTo([Among(Slot("one"))])]))'
    hit = f'Damage(to: Slot("one"), amount: Times({m[1]}, {worn}))'
    return [f'ForEach(what: All([Type(Creature)]), slot: "one", do: [{hit}])']


@rule(r"(~ deals [^.,\"]+?) or (~ deals [^.,\"]+)")
def one_or_the_other(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing is a target, so it is decided as it resolves. [CR 608.2d]"""
    one, other = t.clause(m[1]), t.clause(m[2])
    if t.targets:
        raise Refused(m[0])
    return [f"May(then: {listing(one)}, or_else: {listing(other)})"]


# ---- Who did it, and who didn't ----


@more("player", r"each (player|opponent) who discarded their hand this way")
def whose_hand_went(t: Text, m: re.Match[str]) -> str:
    if "did" not in t.notes or "may discard their hand" not in t.cards.about:
        raise Refused(m[0])
    return f'Those(Slot("did"), [{m[1].title()}])'


@last_rule(
    r"each (opponent|player) may investigate\. Each \1 who doesn't loses (\d+) life"
    r"(?:\. You investigate X times, where X is one plus the number of \1s who investigated this way)?"
)
def investigates_or_loses(t: Text, m: re.Match[str]) -> list[str]:
    """Everybody can, so whoever wants to does. [CR 101.4]"""
    who = m[1].title()
    out = [
        f'ForEach(what: {who}s, slot: "p", do: [May(who: Slot("p"), then: ['
        'Note(what: Each([Slot("did"), Slot("p")]), slot: "did")])])',
        'Act(act: Investigate, who: Slot("did"))',
        f'LoseLife(who: Those({who}s, [{who}, Not(Among(Slot("did")))]), amount: N({m[2]}))',
    ]
    if "You investigate X" in m[0]:
        out.append('Act(act: Investigate, count: Sum([N(1), Count(Slot("did"))]))')
    return out


@rule(r"each (player|opponent) may discard a card\. [Ee]ach \1 who doesn't loses (\d+) life")
def a_card_or_life(t: Text, m: re.Match[str]) -> list[str]:
    """Whoever has none doesn't. [CR 101.4, 608.2d]"""
    who = m[1].title()
    hand = '[In(Hand), OwnedBy(Slot("p"))]'
    return [
        f'ForEach(what: {who}s, slot: "p", do: [Choose(who: Slot("p"), from: {hand}, min: N(0), slot: "one"), '
        'If(cond: Compare(Count(Slot("one")), Ge, N(1)), then: ['
        'Note(what: Each([Slot("those"), Slot("one")]), slot: "those"), '
        'Note(what: Each([Slot("did"), Slot("p")]), slot: "did")])])',
        f'Discard(who: {who}s, these: Slot("those"))',
        f'LoseLife(who: Those({who}s, [{who}, Not(Among(Slot("did")))]), amount: N({m[2]}))',
    ]


@more("condition", r"one of their opponents was dealt damage this turn")
def theirs_were_hurt(t: Text, m: re.Match[str]) -> str:
    who = t.player("that player")
    return f"Happened(when: Damage(source: [], to: [Among(OpponentsOf({who}))]))"


@more("condition", r"a player other than you lost life this turn")
def another_lost(t: Text, m: re.Match[str]) -> str:
    return "Happened(when: LosesLife(who: Those(Players, [Player, Not(Among(You))])))"


@rule(r"that player may draw a card if ([^.\"]+)")
def draws_if(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition(m[1])
    return [f"If(cond: {cond}, then: {listing(t.clause('that player may draw a card'))})"]


@more("each", r"opponent you attacked")
def as_attacked(t: Text, m: re.Match[str]) -> str:
    if "you attacked this turn" not in t.cards.about or "this combat" in t.cards.about:
        raise Refused(m[0])
    return t.each("opponent you attacked this turn")


# ---- For turns in which you attacked ----


@rule(r"during any turn (you attacked with [^.,\"]+), (you may play (?:that card|those cards))")
def when_attacking(t: Text, m: re.Match[str]) -> list[str]:
    cond = t.condition(f"{m[1]} this turn")
    card = "it remains" if m[2].endswith("card") else "they remain"
    does = t.clause(f"{m[2]} for as long as {card} exiled")
    said = re.fullmatch(
        r"(Rules\(rules: \[MayPlay\(what: Slot\(\"[^\"]+\"\))(\)\], until: Forever\))", does[-1]
    )
    if len(does) != 1 or not said:
        raise Refused(m[0])
    return [f"{said[1]}, only_if: {cond}{said[2]}"]


@more("condition", r"it's the first combat phase of your turn")
def my_first_combat(t: Text, m: re.Match[str]) -> str:
    return "AllOf([FirstCombat, TurnOf(You)])"


@more("event", r"the end of the first combat phase on your turn")
def first_combat_ends(t: Text, m: re.Match[str]) -> str:
    t.provided.append("FirstCombat")
    return "Step(step: EndCombat, whose: You)"


# ---- What dies, and what goes to the library ----


@rule(r"return (that card|it) under (your control) with ([^.\"]+)")
def back_with(t: Text, m: re.Match[str]) -> list[str]:
    return t.clause(f"return {m[1]} to the battlefield under {m[2]} with {m[3]}")


@rule(r"they may pay (\d+) life\. If they don't, ([^.\"]+)")
def they_pay_or(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player("that player")
    if t.targets or re.search(r"\b(?:they|their|them)\b", m[2]):
        raise Refused(m[0])
    return [f"MayPay(who: {who}, cost: [Life(N({m[1]}))], or_else: {listing(t.clause(m[2]))})"]


@rule(
    r"for each (attacking creature|creature), its owner puts it on their choice of the top or bottom of their library"
)
def up_or_down(t: Text, m: re.Match[str]) -> list[str]:
    """In any order that they like, on top and on the bottom. [CR 401.4]"""
    kind = f'{", ".join(t.filters(m[1]))}, OwnedBy(Slot("p"))'
    return [
        f'ForEach(what: Players, slot: "p", do: ['
        f'Choose(who: Slot("p"), from: [{kind}], min: N(0), max: N(1000), slot: "up"), '
        f'Note(what: Those(All([{kind}]), [Not(Among(Slot("up")))]), slot: "down"), '
        'Move(what: Slot("up"), to: Library), Move(what: Slot("down"), to: Library, bottom: true)])'
    ]


@rule(r"exile cards from the top of your library equal to ([^.\"]+)")
def that_many_off_the_top(t: Text, m: re.Match[str]) -> list[str]:
    if t.has_x or t.used_x:
        raise Refused(m[0])
    n = t.value(m[1])
    t.has_x = True
    try:
        does = t.clause("exile the top X cards of your library")
    finally:
        t.has_x = t.used_x = False
    return [re.sub(NUMBER, n, d) for d in does]


#: The parts of "Pox", for each player.
HALVES = {
    "loses half their life": 'LoseLife(who: Slot("p"), amount: Half(of: Life(Slot("p")){up}))',
    "discards half the cards in their hand": 'Discard(who: Slot("p"), count: Half(of: HandSize(Slot("p")){up}))',
}


@last_rule(
    r"each player (loses half their life|discards half the cards in their hand)"
    r"(?:, then (discards half the cards in their hand))?"
    r"(?:, then sacrifices half the ([a-z]+) they control(?: of their choice)?)?\. Round (up|down) each time"
)
def by_halves(t: Text, m: re.Match[str]) -> list[str]:
    """One after the other, each for all players in turn order. [CR 101.4]"""
    up = ", up: true" if m[4] == "up" else ""
    parts = [HALVES[p].replace("{up}", up) for p in (m[1], m[2]) if p]
    if m[3]:
        kind = [*t.filters(m[3]), 'ControlledBy(Slot("p"))']
        n = f"Half(of: Count(All({listing(kind)})){up})"
        parts.append(f'Sacrifice(who: Slot("p"), what: {listing(t.filters(m[3]))}, count: {n})')
    return [f'ForEach(what: Players, slot: "p", do: [{part}])' for part in parts]


@more("value", r"that player's life total")
def their_life(t: Text, m: re.Match[str]) -> str:
    return f"Life({t.player('that player')})"


#: Abilities that a card has by a word, with a cost of its own. [CR 702.1d]
WORDS = "cycling|flashback|madness|suspend|morph|disturb|escape|foretell|kicker|evoke|mutate|unearth|embalm"


@more(
    "filters",
    rf"((?:[a-z]+ )*(?:cards?|permanents?|creatures?)) with (?:an? )?({WORDS})((?: in [^.,\"]+)?)",
)
def with_the_word(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1] + m[3]), f"Has({m[2].title()})"]


# ---- Several things that can't be ----


@more("static", r"([^.,\"]+?) can't attack you or block (creatures you control)\.")
def not_against_you(p: Parser, m: re.Match[str]) -> list[str]:
    return [*p.static(f"{m[1]} can't attack you."), *p.static(f"{m[1]} can't block {m[2]}.")]


@more(
    "static",
    r"(Enchanted (?:creature|permanent)) can't attack or block(?: and has|\. It loses all abilities and has) (\".+\")",
)
def held(p: Parser, m: re.Match[str]) -> list[str]:
    has = "loses all abilities and has" if "loses" in m[0] else "has"
    return [*p.static(f"{m[1]} can't attack or block."), *p.static(f"{m[1]} {has} {m[2]}")]


@more("condition", r"you attacked with ~ this turn")
def with_this(t: Text, m: re.Match[str]) -> str:
    return "Happened(when: Attacks(what: [This, ControlledBy(You)]))"
