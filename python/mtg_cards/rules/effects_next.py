"""Counters whose kinds are chosen, extra turns that end the game, and numbers about each candidate."""

from __future__ import annotations

import re

from ..parse import COUNTERS, NUM, Refused, Text, more, rule

#: What counters are taken from or put on: one thing.
ONE = r"~|it|that creature|that permanent|(?:up to one )?(?:another |a second )?target [^.,\"]+?"


def also(t: Text, words: list[str]) -> None:
    """The last target has to be like this, too."""
    head, end, tail = t.targets[-1].rpartition("]")
    if not end or tail not in (")", ", min: N(0))"):
        raise Refused(f"which target: {t.targets[-1]}")
    t.targets[-1] = f"{head}{'' if head.endswith('[') else ', '}{', '.join(words)}]{tail}"


def one(t: Text, p: str) -> str:
    """What this is, where "a second target" isn't the first."""
    if (
        not re.match(r"(?:another|a second) target ", p)
        or p.startswith("another")
        and not t.targets
    ):
        return t.thing(p)
    bare = re.sub(r"^(?:another|a second) ", "", p)
    same = re.fullmatch(r"(target \w+) with the same controller", bare)
    ref = t.target(same[1] if same else bare)
    words = ["Not(Among(Target(0)))", *(["ControlledBy(Controller(Target(0)))"] if same else [])]
    # The second is another, whichever word says so. [CR 115.3]
    if len(t.targets) != 2:
        raise Refused(p)
    also(t, words)
    return ref


# ---- Counters of kinds that are chosen ----


@rule(rf"(you may )?remove (up to )?(an?|X|{NUM}) counters? from ({ONE})")
def remove_some(t: Text, m: re.Match[str]) -> list[str]:
    """Who controls the effect chooses which. [CR 122.1]"""
    if m[1] and re.search(r"\btarget\b", m[4]) and "up to one" in m[4]:
        raise Refused(m[0])
    ref = one(t, m[4])
    n = "N(1)" if m[3] in ("a", "an") else t.amount(m[3])
    does = f"RemoveCounters(count: {n}, from: {ref}{', up_to: true' if m[2] else ''})"
    return [f"May(then: [{does}])" if m[1] else does]


@rule(rf"(you may )?move (a|any number of)( {COUNTERS})? counters? from ({ONE}) onto ({ONE})")
def move_some(t: Text, m: re.Match[str]) -> list[str]:
    """Nothing happens if one of the two is gone. [CR 122.5]"""
    if m[4] == m[5]:
        raise Refused(m[0])
    here, there = one(t, m[4]), one(t, m[5])
    kind = f'kind: "{m[3].strip()}", ' if m[3] else ""
    if m[2] == "a":
        does = f"MoveCounters({kind}count: N(1), from: {here}, onto: {there})"
    else:
        all_ = f'Counters("{m[3].strip()}", {here})' if m[3] else f"AllCounters({here})"
        does = f"MoveCounters({kind}count: {all_}, from: {here}, onto: {there}, up_to: true)"
    return [f"May(then: [{does}])" if m[1] else does]


# ---- Extra turns ----


@rule(
    r"take an extra turn after this one\. At the beginning of that turn's end step, you lose the game"
)
def last_turn(t: Text, m: re.Match[str]) -> list[str]:
    """It is that turn's, even if others are added before it. [CR 500.7]"""
    return [
        "ExtraTurn(with: [(when: Step(step: End, whose: Players), body: (effects: [LoseGame(You)]))])"
    ]


# ---- About each candidate ----


@more(
    "target",
    r"target (spell|creature) with mana value less than or equal to the number of cards in its controller's graveyard",
)
def as_many_as_buried(t: Text, m: re.Match[str]) -> str:
    ref = t.target(f"target {m[1]}")
    also(t, ['ManaValue(Le, CardsIn(Graveyard, Controller(Slot("candidate"))))'])
    return ref


# ---- Exchanged ----


@rule(r"you may exchange control of (~) and (target permanent) you neither own nor control")
def exchange_this(t: Text, m: re.Match[str]) -> list[str]:
    theirs = t.target(m[2])
    also(t, ["Not(ControlledBy(You))", "Not(OwnedBy(You))"])
    return [f"May(then: [ExchangeControl(what: Each([{t.thing(m[1])}, {theirs}]))])"]


@rule(
    r"(you may )?exchange control of (target [^.,]+? you control) and (target \w+(?: \w+)?) (an opponent controls with equal or "
    r"lesser mana value|with power less than or equal to that creature's power an opponent controls)"
)
def exchange_lesser(t: Text, m: re.Match[str]) -> list[str]:
    """What the second may be depends on the first, as both are chosen. [CR 601.2c]"""
    yours = t.target(m[2])
    theirs = t.target(f"{m[3]} an opponent controls")
    of = "Power" if "power" in m[4] else "ManaValue"
    also(t, [f"{of}(Le, {of}({yours}))"])
    does = f"ExchangeControl(what: Each([{yours}, {theirs}]))"
    return [f"May(then: [{does}])" if m[1] else does]


# ---- Which creatures ----


@more("target", r"(target creature(?: you control)?) that doesn't have an? (\S+) counter on it")
def without_one(t: Text, m: re.Match[str]) -> str:
    ref = t.target(m[1])
    also(t, [f'Not(HasCounter("{m[2]}"))'])
    return ref


@rule(
    r"put a \+1/\+1 counter on each creature you control that didn't attack or enter this turn\. Untap those creatures"
)
def peaceful(t: Text, m: re.Match[str]) -> list[str]:
    those = "All([Type(Creature), ControlledBy(You), Not(Attacked), Not(EnteredNow)])"
    return [
        f'Note(what: {those}, slot: "peaceful")',
        'PutCounters(kind: "+1/+1", on: Slot("peaceful"))',
        'Untap(Slot("peaceful"))',
    ]


@rule(
    r"goad (each creature your opponents control that's enchanted by an Aura you control)\. Put a \+1/\+1 counter on ~ for each "
    r"creature goaded this way"
)
def goaded_ones(t: Text, m: re.Match[str]) -> list[str]:
    return [
        'Note(what: All([Type(Creature), ControlledBy(Opponents), Among(Host(All([Subtype("Aura"), ControlledBy(You)])))]), slot: "goaded")',
        'Lasting(what: Slot("goaded"), does: [Goaded], until: NextTurn(You))',
        'PutCounters(kind: "+1/+1", count: Count(Slot("goaded")), on: This)',
    ]


@rule(
    r"choose a creature on the battlefield\. (Any number of target creatures you control) each become a copy of that creature "
    r"until end of turn"
)
def all_like_one(t: Text, m: re.Match[str]) -> list[str]:
    found = t.clause(f"{m[1][:1].lower()}{m[1][1:]} each get +1/+1 until end of turn")
    if len(t.targets) != 1 or "Target(0)" not in found[0]:
        raise Refused(m[0])
    return [
        'Choose(from: [Type(Creature)], slot: "model")',
        'BecomeCopy(what: Target(0), of: Slot("model"), until: EndOfTurn)',
    ]


@rule(r"any number of target players each discard a number of cards equal to (the [^.,]+)")
def all_discard(t: Text, m: re.Match[str]) -> list[str]:
    n = t.value(m[1])
    (draw,) = t.clause("any number of target players each draw a card")
    if draw != "Draw(who: Target(0))":
        raise Refused(m[0])
    return [f"Discard(who: Target(0), count: {n})"]
