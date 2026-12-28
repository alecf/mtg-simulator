"""Sentences of cards that are played a lot, and few others: what had counters put on it, what stays so for as long
as it has one, what shares something with what has entered, and cards in exile that others may use."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, listing, number, rule
from .opponents_may_let_you import THEY

ONE = 'Slot("one")'
MARKED = 'Slot("marked")'


# ---- What had counters put on it ----


@rule(
    rf"put an? ({COUNTERS}) counter on (target creature(?: you control)?), then (goad|double the number of \1 counters on) each "
    r"creature that had an? \1 counter put on it this way"
)
def marked(t: Text, m: re.Match[str]) -> list[str]:
    """Those that couldn't get one didn't have it put on them."""
    it = t.target(m[2])
    after = f'DoubleCounters(kind: "{m[1]}", on: {MARKED})'
    if m[3] == "goad":
        after = f"Lasting(what: {MARKED}, does: [Goaded], until: NextTurn(You))"
    return [
        f'Note(what: Those({it}, [CanGetCounters]), slot: "marked")',
        f'PutCounters(kind: "{m[1]}", on: {MARKED}, slot: "put")',
        f'If(cond: Compare(Stored("put"), Ge, N(1)), then: [{after}])',
    ]


@rule(
    rf"each player may put ({NUM}) ({COUNTERS}) counters? on a creature they control\. "
    r"Goad each creature that had counters put on it this way"
)
def bribed(t: Text, m: re.Match[str]) -> list[str]:
    """One player after the other decides, and then all of it happens. [CR 101.4]"""
    note = f'Note(what: Each([{MARKED}, {ONE}]), slot: "marked")'
    pick = f'Choose(who: {THEY}, from: [Type(Creature), ControlledBy({THEY}), CanGetCounters], min: N(0), slot: "one")'
    return [
        f'ForEach(what: Players, slot: "they", do: [{pick}, {note}])',
        f'PutCounters(kind: "{m[2]}", count: {number(m[1])}, on: {MARKED})',
        f"Lasting(what: {MARKED}, does: [Goaded], until: NextTurn(You))",
    ]


# ---- For as long as it has one ----


@rule(
    rf"put an? ({COUNTERS}) counter on (target land)\. For as long as that land has an? \1 counter on it, it loses all land types "
    r"and abilities and has (\"[^\"]+\")"
)
def blighted(t: Text, m: re.Match[str]) -> list[str]:
    """Its supertypes stay. [CR 205.1a, 305.7]"""
    land = t.target(m[2])
    state = t.copy()
    (has,) = state.clause(f"until end of turn, ~ gains {m[3]}")
    n = re.fullmatch(r"Lasting\((?:what: This, )?does: \[(Gain\(.+\))\]\)", has)
    if not n:
        raise Refused(m[3])
    until = f'While(Is(Slot("#those"), [CounterCount("{m[1]}", Ge, N(1))]))'
    return [
        f'PutCounters(kind: "{m[1]}", on: {land})',
        f"Lasting(what: {land}, does: [LoseSubtypes(Land), LoseAbilities, {n[1]}], until: {until})",
    ]


# ---- What shares something with it ----


def swapped(t: Text, m: re.Match[str]) -> list[str]:
    """ "Another" than the one that has entered."""
    if t.it != "Triggering" or t.together or not t.when.startswith("Moves("):
        raise Refused(m[0])
    alike = "[ControlledBy(You), Not(Among(Triggering)), SharesPermanentType(Triggering)]"
    return [f'Choose(from: {alike}, min: N(0), slot: "one")', f"Move(what: {ONE}, to: Hand)"]


# ---- Another player ----


@rule(
    r"choose another target player\. ~ deals damage equal to that spell's mana value to the chosen player"
)
def somebody_else(t: Text, m: re.Match[str]) -> list[str]:
    """Another than the one who cast it."""
    if not t.when.startswith("Casts(who: Players") or t.targets:
        raise Refused(m[0])
    t.targets.append("(what: [Player, Not(Among(TriggeringPlayer))])")
    t.players.append(True)
    return ["Damage(to: Target(0), amount: ManaValue(Triggering))"]


@rule(
    r"you and target opponent each reveal the top card of your library\. You each lose life equal to the mana value of the card "
    r"revealed by the other player\. You each put the card you revealed into your hand"
)
def duel(t: Text, m: re.Match[str]) -> list[str]:
    they = t.target("target opponent")
    return [
        'Note(what: Top(of: You), slot: "yours")',
        f'Note(what: Top(of: {they}), slot: "theirs")',
        'Reveal(what: Each([Slot("yours"), Slot("theirs")]))',
        'LoseLife(who: You, amount: ManaValue(Slot("theirs")))',
        f'LoseLife(who: {they}, amount: ManaValue(Slot("yours")))',
        'Move(what: Each([Slot("yours"), Slot("theirs")]), to: Hand)',
    ]


# ---- Paid by them ----


@rule(
    rf"(target opponent|target player|that player) may sacrifice ({NUM}) (nonland, nontoken permanents?)(?: of their choice)?\. "
    r"If they don't, ([^.\"]+)"
)
def give_up_or(t: Text, m: re.Match[str]) -> list[str]:
    who = t.player(m[1])
    state = t.copy()
    or_else = state.clause(m[4])
    if len(state.targets) != len(t.targets):
        raise Refused(m[0])
    cost = f"Sacrifice(what: [Not(Type(Land)), Not(Token)], count: {number(m[2])})"
    return [f"MayPay(who: {who}, cost: [{cost}], or_else: {listing(or_else)})"]


@rule(r"counter up to one target spell unless its controller pays mana equal to ([^.\"]+)")
def counter_or_pay(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(m[1])
    it = t.target("up to one target spell")
    if "it" in m[1].split() or "its" in m[1].split():
        raise Refused(m[1])
    return [f"MayPay(who: Controller({it}), cost: [Generic({n})], or_else: [Counter({it})])"]


# ---- Cards in exile ----


@rule(
    r"you may exile that card\. If you do, return each other card exiled with ~ to its owner's graveyard"
)
def in_the_vat(t: Text, m: re.Match[str]) -> list[str]:
    """The abilities of the same card know it as "a card exiled with" this. [CR 607.2a]"""
    if t.it != "Triggering" or t.together or "Moves(" not in t.when:
        raise Refused(m[0])
    others = 'All([In(Exile), Among(Linked("exiled")), Not(Among(Slot("kept")))])'
    put = 'Move(what: Those(Now(Triggering), [In(Graveyard)]), to: Exile, slot: "kept")'
    then = f'If(cond: Compare(Count(Slot("kept")), Ge, N(1)), then: [Move(what: {others}, to: Graveyard)])'
    return [f"May(then: [{put}, {then}])"]
