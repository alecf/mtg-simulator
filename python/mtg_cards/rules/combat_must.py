"""Who has to attack and block, said of those that were just named, and damage that follows from what the
last sentence was about. [CR 508.1d, 509.1c, 120]"""

from __future__ import annotations

import re

from ..parse import NUM, Refused, Text, last_rule, listing, more, rule
from .combat import aim
from .triggers import n_of

IT = '[Among(Slot("it"))]'


def one_target(t: Text, clause: str) -> str:
    """The only thing that the clause names as its target."""
    before = len(t.targets)
    ref = aim(t, clause)
    if len(t.targets) != before + 1 or t.players[-1]:
        raise Refused(clause)
    return ref


# ---- Attacking and blocking ----


@rule(r"those creatures (attack|block) this turn if able")
def they_must(t: Text, m: re.Match[str]) -> list[str]:
    """These, not what comes later. [CR 611.2c]"""
    those = t.thing("those creatures")
    return [f"Rules(each: {those}, rules: [Must(what: {m[1].title()}(what: {IT}))])"]


@rule(r"((?:up to one )?target creature[^.,\"]*?) attacks or blocks this (turn|combat) if able")
def either_way(t: Text, m: re.Match[str]) -> list[str]:
    """Whichever it is able to do. [CR 508.1d, 509.1c]"""
    ref = one_target(t, m[1])
    until = ", until: EndOfCombat" if m[2] == "combat" else ""
    must = ", ".join(f"Must(what: {what}(what: [Among({ref})]))" for what in ("Attack", "Block"))
    return [f"Rules(rules: [{must}]{until})"]


@rule(
    r"(each creature you control|creatures you control) (gets? \+\d+/\+\d+ until end of turn) and must be blocked this turn if able"
)
def and_be_blocked(t: Text, m: re.Match[str]) -> list[str]:
    does = t.clause(f"{m[1]} {m[2]}")
    those = "All([Type(Creature), ControlledBy(You)])"
    return [*does, f"Rules(each: {those}, rules: [Must(what: BeBlocked(what: {IT}))])"]


@rule(r"(up to one other target creature) blocks it this turn if able")
def another_blocks(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or t.players[0] or "max" in t.targets[0]:
        raise Refused(m[0])
    ref = one_target(t, m[1])
    return [f"Rules(rules: [Must(what: Block(what: [Among({ref})], whom: [Among(Target(0))]))])"]


@rule(
    r"(it|that creature|target creature[^.,\"]*?) can block (?:up to )?(two|three) additional creatures this turn"
)
def so_many_more(t: Text, m: re.Match[str]) -> list[str]:
    what = one_target(t, m[1]) if "target" in m[1] else t.thing(m[1])
    if what.startswith(("All(", "Each(")):
        raise Refused(m[0])
    return [f"Rules(rules: [MoreBlocks(what: [Among({what})], n: {n_of(m[2])})])"]


@rule(
    r"(target opponent) chooses a creature they control\. Other creatures they control can't block this turn"
)
def only_that_one(t: Text, m: re.Match[str]) -> list[str]:
    """Those that come later can't either. [CR 611.2c]"""
    if t.targets:
        raise Refused(m[0])
    who = t.player(m[1])
    theirs = f"Type(Creature), ControlledBy({who})"
    return [
        f'Choose(who: {who}, from: [{theirs}], slot: "it")',
        f'Rules(rules: [Cant(what: Block(what: [{theirs}, Not(Among(Slot("it")))]))])',
    ]


@more("thing", r"(?:all )?creatures blocking (target [^.,\"]+)")
def its_blockers(t: Text, m: re.Match[str]) -> str:
    return f"All([Type(Creature), BlockingWhat({one_target(t, m[1])})])"


@more("filters", r"(.+?) that's attacking you")
def at_you(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "AttackingWhom(You)"]


@more("filters", r"(.+?) with (island|swamp|forest|mountain|plains)walk")
def of_that_land(t: Text, m: re.Match[str]) -> list[str]:
    """Other landwalk isn't meant. [CR 702.14c]"""
    return [*t.filters(m[1]), f'HasExactly(Landwalk([Subtype("{m[2].title()}")]))']


# ---- What a player has ----


@more("condition", r"you have (less|more) life than an opponent")
def than_one_of_them(t: Text, m: re.Match[str]) -> str:
    return f"Exists([Opponent, Life({'Gt' if m[1] == 'less' else 'Lt'}, Life(You))])"


@more(
    "condition", r"you control (fewer|more) (creatures|lands|artifacts|permanents) than an opponent"
)
def fewer_than_one(t: Text, m: re.Match[str]) -> str:
    kind = [str(f) for f in t.filters(m[2])]
    mine = f"Count(All({listing([*kind, 'ControlledBy(You)'])}))"
    return f"Exists([Opponent, Controls({listing(kind)}, {'Gt' if m[1] == 'fewer' else 'Lt'}, {mine})])"


@more("condition", rf"they have exactly ({NUM}) or exactly ({NUM}) cards in hand")
def exactly_that_many(t: Text, m: re.Match[str]) -> str:
    who = t.player("that player")
    either = [f"Compare(HandSize({who}), Eq, N({n_of(n)}))" for n in (m[1], m[2])]
    return f"AnyOf([{', '.join(either)}])"


@last_rule(rf"if (target (?:player|opponent)) has exactly ({NUM}) life, ([^.\"]+? to) that player")
def at_exactly(t: Text, m: re.Match[str]) -> list[str]:
    """Anybody can be the target. [CR 601.2c]"""
    if t.targets:
        raise Refused(m[0])
    does = t.clause(f"{m[3]} {m[1]}")
    if len(t.targets) != 1 or not t.players[0]:
        raise Refused(m[0])
    return [f"If(cond: Compare(Life(Target(0)), Eq, N({n_of(m[2])})), then: {listing(does)})"]


# ---- Damage ----


@rule(r"target planeswalker you control deals damage equal to its loyalty to (target [^.,\"]+)")
def with_its_loyalty(t: Text, m: re.Match[str]) -> list[str]:
    source = one_target(t, "target planeswalker you control")
    to = one_target(t, m[1])
    return [f'Damage(source: {source}, to: {to}, amount: Counters("loyalty", {source}))']


@rule(
    r"target creature you control deals damage equal to its power to that (creature|permanent|planeswalker)"
)
def yours_to_that(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 1 or t.players[0] or "max" in t.targets[0]:
        raise Refused(m[0])
    source = one_target(t, "target creature you control")
    return [f"Damage(source: {source}, to: Target(0), amount: Power({source}))"]


@rule(
    r"(target creature an opponent controls) deals damage equal to its power to each other creature that player "
    r"controls, then each of those creatures deals damage equal to its power to that creature"
)
def brawl(t: Text, m: re.Match[str]) -> list[str]:
    ref = one_target(t, m[1])
    others = f"All([Type(Creature), ControlledBy(Controller({ref})), Not(Among({ref}))])"
    return [
        f'Note(what: {others}, slot: "those")',
        f'Damage(source: {ref}, to: Slot("those"), amount: Power({ref}))',
        f'Damage(source: Slot("those"), to: {ref}, amount: Power(Slot("source")))',
    ]


@rule(
    r"(?:~|it) deals (\d+|X) damage to each creature (without flying |with flying )?that player controls"
)
def to_all_of_theirs(t: Text, m: re.Match[str]) -> list[str]:
    """The defending player, whom the condition named. [CR 508.5]"""
    if not t.when.startswith("Attacks(what: [This]") or t.targets:
        raise Refused(m[0])
    what = [*t.filters(f"creature {m[2] or ''}".strip()), "ControlledBy(TriggeringPlayer)"]
    return [f"Damage(to: All({listing(what)}), amount: {t.amount(m[1])})"]


@more("event", r"damage that would be dealt to (you|~) is prevented")
def kept_away(t: Text, m: re.Match[str]) -> str:
    """[CR 615.13]"""
    t.much = "TriggeringAmount"
    return f"Prevented(to: [{'Among(You)' if m[1] == 'you' else 'This'}])"


@rule(r"(destroy|exile|tap) ~ and (target [^.,\"]+)")
def both_of_them(t: Text, m: re.Match[str]) -> list[str]:
    """At the same time."""
    if m[2].count("target ") != 1 or t.moved:
        raise Refused(m[0])
    them = f"Each([This, {one_target(t, m[2])}])"
    return [f"Move(what: {them}, to: Exile)" if m[1] == "exile" else f"{m[1].title()}({them})"]
