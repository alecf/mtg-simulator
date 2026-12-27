"""Sentences of cards that are played a lot, and few others: what had counters put on it, what stays so for as long
as it has one, what shares something with what has entered, and cards in exile that others may use."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, listing, more, number, rule
from .effects_popular import THEY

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


@rule(
    r"you may return another permanent you control that shares a permanent type with it to its owner's hand"
)
def swapped(t: Text, m: re.Match[str]) -> list[str]:
    """ "Another" than the one that has entered."""
    if t.it != "Triggering" or t.together or not t.when.startswith("Moves("):
        raise Refused(m[0])
    alike = "[ControlledBy(You), Not(Among(Triggering)), SharesPermanentType(Triggering)]"
    return [f'Choose(from: {alike}, min: N(0), slot: "one")', f"Move(what: {ONE}, to: Hand)"]


@more(
    "condition", r"you control the creature with the greatest power or tied for the greatest power"
)
def strongest_is_yours(t: Text, m: re.Match[str]) -> str:
    return "Exists([Type(Creature), ControlledBy(You), Power(Ge, Highest(Power, All([Type(Creature)])))])"


@rule(
    r"earthbend (\d+)\. If that spell is a Lesson, put an additional \+1/\+1 counter on that land"
)
def lesson_learned(t: Text, m: re.Match[str]) -> list[str]:
    if not t.when.startswith("Casts(") or t.it != "Triggering" or t.targets:
        raise Refused(m[0])
    does = t.clause(f"earthbend {m[1]}")
    if len(t.targets) != 1:
        raise Refused(m[0])
    more_ = 'PutCounters(kind: "+1/+1", on: Target(0))'
    return [*does, f'If(cond: Is(Triggering, [Subtype("Lesson")]), then: [{more_}])']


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


@rule(r"target opponent loses life equal to the difference")
def spent_less(t: Text, m: re.Match[str]) -> list[str]:
    about = t.cards.about
    if (
        "if the amount of mana spent to cast it was less than its mana value, target opponent loses"
        not in about
    ):
        raise Refused(m[0])
    who = t.target("target opponent")
    return [
        f"LoseLife(who: {who}, amount: Sum([ManaValue(Triggering), Times(-1, SpentOn(Triggering))]))"
    ]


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


@rule(rf"exile it (?:from their graveyard )?with an? ({COUNTERS}) counter on it")
def exiled_marked(t: Text, m: re.Match[str]) -> list[str]:
    """What died, or was discarded. A token that is exiled is gone. [CR 111.7]"""
    if (
        t.it != "Triggering"
        or t.together
        or not re.match(r"(?:Moves\(.*to: Graveyard|Discards\()", t.when)
    ):
        raise Refused(m[0])
    there = "Those(Now(Triggering), [In(Graveyard)])"
    slot = t.new_slot()
    return [
        f'Move(what: {there}, to: Exile, slot: "{slot}")',
        f'PutCounters(kind: "{m[1]}", on: Slot("{slot}"))',
    ]


@rule(
    r"you may remove an? (\w+) counter from a card that player owns in exile\. If you do, ([^.\"]+)"
)
def mark_used(t: Text, m: re.Match[str]) -> list[str]:
    who = t.that_player
    if not who:
        raise Refused(m[0])
    state = t.copy()
    then = state.effects(f"{m[2][0].upper()}{m[2][1:]}.", new=False)
    if len(state.targets) != len(t.targets):
        raise Refused(m[0])
    marked_ = f'[In(Exile), OwnedBy({who}), CounterCount("{m[1]}", Ge, N(1))]'
    remove = f'RemoveCounters(kind: "{m[1]}", count: N(1), from: {ONE})'
    return [
        f'Choose(from: {marked_}, min: N(0), slot: "one")',
        f"If(cond: Compare(Count({ONE}), Ge, N(1)), then: {listing([remove, *then])})",
    ]


@rule(
    r"(target opponent exiles the top \w+ cards of their library), then you may put any number of land cards that player owns from exile onto the battlefield under your control"
)
def sown(t: Text, m: re.Match[str]) -> list[str]:
    """Any of their lands in exile, also those that were there before. [CR 406.3a]"""
    does = t.clause(m[1])
    if t.players != [True]:
        raise Refused(m[0])
    lands = "[In(Exile), Type(Land), OwnedBy(Target(0))]"
    return [
        *does,
        f'Choose(from: {lands}, min: N(0), max: N(1000), slot: "lands")',
        'Move(what: Slot("lands"), to: Battlefield)',
    ]


@rule(
    r"exile ((?:up to one )?target [^.\"]+?)\. For as long as that card remains exiled, its owner may (cast|play) it"
)
def theirs_again(t: Text, m: re.Match[str]) -> list[str]:
    """It costs what it costs. A land isn't cast. [CR 601.3b]"""
    does = t.clause(f"exile {m[1]}")
    if does != ["Move(what: Target(0), to: Exile)"]:
        raise Refused(m[0])
    gone = 'Slot("gone")'
    what = f"Those({gone}, [Not(Type(Land))])" if m[2] == "cast" else gone
    return [
        'Move(what: Target(0), to: Exile, slot: "gone")',
        f"Rules(who: Owner({gone}), rules: [MayPlay(what: {what})], until: Forever)",
    ]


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


@rule(
    r"return those cards to the battlefield under their owner's control, then exile them again\. Return those cards to the "
    r"battlefield under their owner's control at the beginning of the next end step"
)
def in_and_out(t: Text, m: re.Match[str]) -> list[str]:
    (back,) = t.clause("return those cards to the battlefield under their owner's control")
    n = re.fullmatch(r"Move\(what: (Slot\(\"[^\"]+\"\)), to: Battlefield, under: Owner\)", back)
    if not n:
        raise Refused(m[0])
    later = 'Move(what: Slot("again"), to: Battlefield, under: Owner)'
    return [
        f'Move(what: {n[1]}, to: Battlefield, under: Owner, slot: "there")',
        'Move(what: Slot("there"), to: Exile, slot: "again")',
        f"Delayed(ability: (when: Step(step: End, whose: Players), body: (effects: [{later}])))",
    ]


# ---- What it attacks ----


@rule(r"you may reselect which player or permanent (target attacking creature) is attacking")
def turned_on(t: Text, m: re.Match[str]) -> list[str]:
    return [f"May(then: [Reselect(what: {t.target(m[1])})])"]
