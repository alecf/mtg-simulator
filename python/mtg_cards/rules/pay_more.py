"""What is paid while something resolves, where the text says how much, or how often."""

from __future__ import annotations

import re
from copy import deepcopy

from ..parse import MANA, Refused, Text, last_rule, listing, rule
from .for_a_time import one_by_one
from .if_done import if_you_do, reflexive

IF_DO = re.compile(r"you may ([^.]+)\. (If|When) you do, (.+)")


def with_value(effects: list[str], value: str) -> list[str]:
    """X is this in what follows."""
    out = str("\n".join(effects))
    if re.search(r"\b(?:Reflexive|Delayed|Emblem|Gain|abilities)\b[^\n]*\bX\b", out):
        # It could be something else by the time that is asked for.
        raise Refused("X later on")
    shown = re.sub(r'"[^"]*"', "", out)
    if not re.search(r"\bX\b", shown):
        raise Refused("what X is for")
    parts = re.split(r'("[^"]*")', out)
    return "".join(p if p[:1] == '"' else re.sub(r"\bX\b", value, p) for p in parts).split("\n")


@rule(r"you may pay X life, where X is ([^.]+)\. If you do, (.+)")
def as_much_life(t: Text, m: re.Match[str]) -> list[str]:
    if t.has_x:
        raise Refused("which X")
    value = t.value(m[1])
    t.has_x = True
    then = t.effects(m[2].removesuffix(".") + ".")
    t.has_x = t.used_x = False
    if len(re.split(r"\. ", m[2].removesuffix("."))) > 1 or t.targets:
        raise Refused(m[0])
    return [f"MayPay(cost: [Life({value})], then: {listing(with_value(then, value))})"]


@rule(
    r"you may pay \{X\}(?:, where X is less than or equal to ([^.]+))?\. (If|When) you do, "
    r"(.+?)(?:\. X can't be greater than ([^.]+))?"
)
def at_most(t: Text, m: re.Match[str]) -> list[str]:
    if bool(m[1]) == bool(m[4]) or not (
        n := IF_DO.fullmatch(f"you may pay {{X}}. {m[2]} you do, {m[3]}")
    ):
        raise Refused(m[0])
    most = deepcopy(t).value(m[1] or m[4])
    if "X" in re.findall(r"\bX\b", most):
        raise Refused(m[0])
    found = if_you_do(t, n)
    if len(found) != 1 or found[0].count("choose_x: true, ") != 1:
        raise Refused(m[0])
    return [found[0].replace("choose_x: true, ", f"choose_x: true, max_x: {most}, ")]


@rule(rf"you may pay ({MANA}) any number of times\. When you pay this cost one or more times, (.+)")
def as_often(t: Text, m: re.Match[str]) -> list[str]:
    """How often is X for what triggers. [CR 603.12a]"""
    if t.has_x or "{X}" in m[1] or re.search(r"\bX\b", m[2]):
        raise Refused(m[0])
    t.has_x = True
    then = reflexive(t, re.sub(r"\bthat (?:many|much)\b", "X", m[2]))
    t.has_x = t.used_x = False
    if "X" not in re.findall(r"\bX\b", str(then)):
        raise Refused("how often")
    return [f'MayPay(cost: [Mana("{m[1]}")], any_number: true, then: {listing(then)})']


@last_rule(
    r"([^.]+? (?:gets?|gains?|loses?|has|have) .+? and .+? (?:gets?|gains?|loses?|has|have) .+) (until end of turn)"
)
def both_until(t: Text, m: re.Match[str]) -> list[str]:
    """ "~ gets +2/+1 and creatures you control gain haste until end of turn"."""
    if re.search(r"until|this turn|\. ", re.sub(r'"[^"]*"', "", m[1])):
        raise Refused(m[0])
    found = one_by_one(t, m[1], m[2])
    if len(found) < 2:
        raise Refused(m[0])
    return found


@rule(
    r"you may (pay [^.]+?|discard [^.]+?|sacrifice [^.]+?) if ([^.,]+)(\. (?:If|When) you do, .+)"
)
def only_then(t: Text, m: re.Match[str]) -> list[str]:
    """ "You may pay {2} if you control an artifact": or else there is nothing to pay."""
    if re.search(r"\. (?:If you don't|Otherwise|If you didn't)\b", m[3]):
        raise Refused(m[0])
    cond = t.condition(m[2])
    return [f"If(cond: {cond}, then: {listing(t.effects(f'You may {m[1]}{m[3]}.'))})"]
