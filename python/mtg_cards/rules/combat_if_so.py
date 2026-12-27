"""What is done only if something is so, where that is said last: "draw a card if you control a
Wizard", "this creature gets +1/+0 until end of turn if a creature died this turn". [CR 608.2c]"""

from __future__ import annotations

import re

from ..parse import LEAVES, NUM, REFERS, Refused, Text, about_these, last_rule, listing, paid

#: "If" that is no condition of this, or that is of something else.
OTHER_IF = re.compile(
    r"(?:(?:able|not)\b|(?:you do|you don't|they do|they don't|that player does|that player doesn't)$|"
    r"[^,]*\b(?:this way|would)\b)"
)
#: What is so of something only while it is there and combat goes on.
FIGHTING = re.compile(
    r"\b(?:Attacking|Blocking|Blocked|Unblocked)\b|(?:AttackingWhom|BlockingWhat|BlockedByWhat)\("
)
SAID = r'(?:[^."]|"[^"]*")+?'


def only_if(t: Text, what: str, cond: str) -> tuple[str, list[str]]:
    """The condition, and what is done."""
    if OTHER_IF.match(cond) or re.search(
        r"\b(?:if|unless|when|whenever|instead|would|where|except)\b",
        re.sub(r"^(?:[Pp]revent all (?:combat )?damage that) would ", "", what),
    ):
        raise Refused(f"if {cond!r}")
    if ", then " in what or re.search(r"\bcosts?\b", what):
        raise Refused(f"what depends on it: {what!r}")
    if re.match(r"(?i)at (?:the (?:beginning|end)|end) of\b", what):
        raise Refused(f"whether it is so now or then: {what!r}")
    if re.search(r"\band\b", what):
        raise Refused(f"what depends on it: {what!r}")
    before, slots = len(t.targets), t.slots
    first = None
    one = re.fullmatch(r"\w+ (~|that creature)", what)
    if one and t.it is None and not t.targets:
        cond = re.sub(r"^it\b", one[1], cond)  # "Sacrifice this creature unless it attacked".
    if re.search(REFERS, cond) and "target" not in what:
        # What was there before, not what this makes.
        first = t.copy().condition(cond)
    does = t.effects(what + ".")
    # What it was isn't about what this makes or finds.
    was = first and re.match(
        r"(?:it|that \w+) (?:was|wasn't|had|attacked|blocked|didn't attack)\b", cond
    )
    is_so = first if first and was else t.condition(cond)
    if first and first != is_so and not re.match(r"(?:~|you)\b", cond):
        raise Refused(f"what it is about: {cond!r}")
    if was and FIGHTING.search(is_so):
        raise Refused(f"what it did in combat, which nobody knows any longer: {cond!r}")
    if "MayPlay" in str(does):
        raise Refused("whether that is so whenever they want to")
    if len(t.targets) > before and paid(cond):
        raise Refused("targets that depend on what was paid")
    if any(
        f'"{s}"' in is_so and f'slot: "{s}"' in str(does) for s in re.findall(r'"([^"]+)"', is_so)
    ):
        raise Refused(f"what it is about: {cond!r}")
    assert t.slots >= slots
    return is_so, does


def named(t: Text, before: int, does: list[str]) -> None:
    """The one target is "it" after that, whether or not anything was done to it."""
    ref = f"Target({before})"
    one = len(t.targets) == before + 1 and not t.players[-1] and "max" not in t.targets[-1]
    if one and not any(f.startswith(LEAVES) for f in does) and about_these(does) == {ref}:
        t.known_as = {**t.known_as, "it": ref, "that creature": ref}


@last_rule(rf"({SAID}) if ([^.\"]+)")
def if_so(t: Text, m: re.Match[str]) -> list[str]:
    before = len(t.targets)
    is_so, does = only_if(t, m[1], m[2])
    named(t, before, does)
    if "slot: " in str(does):
        t.unclear, t.made = True, None  # Perhaps nothing was found or made.
    return [f"If(cond: {is_so}, then: {listing(does)})"]


@last_rule(rf"({SAID}) unless ([^.\"]+)")
def unless_so(t: Text, m: re.Match[str]) -> list[str]:
    """ "Sacrifice this creature unless it attacked this turn": not what somebody may do for it."""
    if re.search(r"\b(?:pays?|can't)\b", m[0]):
        raise Refused(m[0])
    is_so, does = only_if(t, m[1], m[2])
    t.unclear, t.made = True, None
    return [f"If(cond: Not({is_so}), then: {listing(does)})"]


@last_rule(rf"({SAID}) if ([^.\"]+)\. Otherwise, ({SAID})")
def if_not_so(t: Text, m: re.Match[str]) -> list[str]:
    other = t.copy()
    is_so, does = only_if(t, m[1], m[2])
    if " if " in m[3]:
        raise Refused(m[3])
    if re.search(r"\bthat (?:much|many)\b", m[3]):
        amount = re.fullmatch(r"\w+\((?:who: \w+, )?amount: (.+)\)", does[0])
        if len(does) != 1 or not amount:
            raise Refused(m[3])
        other.much = amount[1]
    or_else = other.effects(m[3] + ".")
    if t.targets != other.targets:
        raise Refused("targets that depend on something")
    t.unclear, t.made = True, None
    return [f"If(cond: {is_so}, then: {listing(does)}, or_else: {listing(or_else)})"]


@last_rule(r"if ([^.\"]+?), (you may [^.\"]+\. (?:If|When) you do, [^.\"]+)")
def if_so_you_may(t: Text, m: re.Match[str]) -> list[str]:
    """Both sentences are about the same choice, which there is only if this is so."""
    if re.search(r"\binstead\b", m[2]):
        raise Refused(m[2])
    before = len(t.targets)
    is_so = t.condition(m[1])
    does = t.effects(m[2] + ".")
    if paid(m[1]) and len(t.targets) > before:
        raise Refused("targets that depend on what was paid")
    t.unclear, t.made = True, None
    return [f"If(cond: {is_so}, then: {listing(does)})"]


SPENT = r"\{[WUBRG]\} was spent to cast this spell"


@last_rule(
    rf"((?:~ deals|you gain) (?:{NUM}) [^.\"]+?) if ({SPENT}) and ((?:{NUM}) [^.\"]+?) if ({SPENT})"
)
def each_if_so(t: Text, m: re.Match[str]) -> list[str]:
    """What is done is said only the first time. [CR 608.2c]"""
    verb = "~ deals" if m[1].startswith("~") else "you gain"
    return [*t.clause(f"{m[1]} if {m[2]}"), *t.clause(f"{verb} {m[3]} if {m[4]}")]
