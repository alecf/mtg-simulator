"""More about combat and damage: what is said of two creatures that were chosen, excess damage,
conditions at the end of an effect, and the second half of sentences that began with something else.
[CR 701.14, 120.10]"""

from __future__ import annotations

import re

from ..parse import (
    AFTER,
    NAMED_LATER,
    Refused,
    Text,
    describes,
    listing,
    more,
    rule,
)
from .combat import QUANTITY, aim, deal
from .combat_if_so import named
from .combat_moves import attacked, rules

THAT = r"(?:creature|permanent|planeswalker|spell|artifact|land|card)"

# ---- Who and what ----


@more("player", r"that player|they|that opponent")
def whose_it_was(t: Text, m: re.Match[str]) -> str:
    """ "Whenever a creature an opponent controls dies, that player loses 2 life"."""
    if by := re.fullmatch(r"Targeted\(what: .*, by: (\[.*\])\)", t.when):
        # "Becomes the target of a spell an opponent controls".
        if t.that_player or any(t.players) or "ControlledBy(Opponents)" not in by[1]:
            raise Refused("which player")
        return "Controller(TriggeringOther)"
    if t.that_player or any(t.players) or t.it != "Triggering" or t.together or t.unclear:
        raise Refused("which player")
    # The event has to name one player, and as the controller of what it is about.
    if not re.match(r"(?:Moves|Attacks|Blocks|BecomesBlocked|Tapped)\(what: ", t.when):
        raise Refused("which player")
    if len(re.findall(r"\b(?:Opponents?|Players?|You)\b", t.when)) != 1:
        raise Refused("which player")
    if "ControlledBy(Opponents)" not in t.when:
        raise Refused("which player")
    return "Controller(Triggering)"


def chosen(t: Text, whose: str) -> str:
    """The one of the targets that is said to be yours, or to be somebody else's."""
    yours = whose == "you control"
    found = []
    for i, (target, player) in enumerate(zip(t.targets, t.players, strict=True)):
        if player or "max" in target or "In(" in target or "Type(Creature)" not in target:
            continue
        mine = "ControlledBy(You)" in target and "Not(ControlledBy(You))" not in target
        if mine and yours:
            found.append(i)
        if not yours and re.search(r"Not\(ControlledBy\(You\)\)|ControlledBy\(Opponents\)", target):
            found.append(i)
    if len(found) != 1 or t.gone:
        raise Refused(f"the creature {whose}")
    return f"Target({found[0]})"


@more(
    "thing",
    r"the (?:chosen )?creature (you control|you don't control|an opponent controls|the opponent controls)",
)
def the_one(t: Text, m: re.Match[str]) -> str:
    return chosen(t, m[1])


@rule(
    r"choose (target creature you control) and (target creature (?:you don't control|an opponent controls))"
)
def choose_two(t: Text, m: re.Match[str]) -> list[str]:
    """What is done to them comes later."""
    if t.targets:
        raise Refused(m[0])
    aim(t, m[1])
    aim(t, m[2])
    return []


@rule(r"(?:those|the chosen) creatures fight each other")
def they_fight(t: Text, m: re.Match[str]) -> list[str]:
    if len(t.targets) != 2:
        raise Refused(m[0])
    return [f"Fight({chosen(t, 'you control')}, {chosen(t, 'others control')})"]


# ---- Effects that depend on what they are about ----

SIGN = {"less than or equal to": "Le", "greater than or equal to": "Ge", "equal to": "Eq",
        "less than": "Lt", "greater than": "Gt"}  # fmt: skip


def so(t: Text, ref: str, p: str) -> str:
    """Whether something that isn't in motion yet is like that: "it's blue"."""
    p = re.sub(rf"^that {THAT} ", "it ", re.sub(rf"^that {THAT}'s ", "its ", p))
    p = re.sub(r"^it (is|has) ", r"it \1 ", re.sub(r"^it's ", "it is ", p))
    stat = re.fullmatch(rf"its (power|toughness|mana value) is ({'|'.join(SIGN)}) (.+)", p)
    if stat:
        if re.search(r"\b(?:its?|that|their)\b", stat[3]):
            raise Refused(p)
        of = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[stat[1]]
        return f"Compare({of}({ref}), {SIGN[stat[2]]}, {t.value(stat[3])})"
    if n := re.fullmatch(r"its (power|toughness|mana value) is X", p):
        of = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[n[1]]
        return f"Compare({of}({ref}), Eq, {t.x()})"
    if n := re.fullmatch(r"it has mana value (\d+) or (less|greater)", p):
        return f"Is({ref}, [ManaValue({'Le' if n[2] == 'less' else 'Ge'}, N({n[1]}))])"
    if n := re.fullmatch(r"it has the same (mana value|power|toughness) as (the [^,]+)", p):
        of = {"power": "Power", "toughness": "Toughness", "mana value": "ManaValue"}[n[1]]
        return f"Compare({of}({ref}), Eq, {t.value(f"{n[2]}'s {n[1]}")})"
    if n := re.fullmatch(r"it shares a color with an? ([^,]+)", p):
        return f"Is({ref}, [SharesColor(All({listing(t.filters(n[1]))}))])"
    if re.match(r"it shares a color with ", p):
        raise Refused(p)
    if p == "it attacked or blocked this turn":
        return f"AnyOf([Is({ref}, [Attacked]), Happened(when: Blocks(what: [Among({ref})]))])"
    own = Text(t.cards, it=ref)
    own.has_x, own.used_x = t.has_x, t.used_x
    found = own.condition(p)
    t.used_x = own.used_x
    return found


@rule(rf"([^.\"]*?\btarget [^.\"]+?) if ((?:it|its|it's|that {THAT}|that {THAT}'s) [^.\"]+)")
def only_if_so(t: Text, m: re.Match[str]) -> list[str]:
    """ "Destroy target creature if it has mana value 2 or less": anything can be the target."""
    if re.search(r"\b(?:if|unless|instead|may|where)\b", re.sub(r"^you may ", "", m[1]) + m[2]):
        raise Refused(m[0])
    before = len(t.targets)
    then = t.clause(m[1])
    if len(t.targets) != before + 1 or t.players[-1] or "max" in t.targets[-1]:
        raise Refused(m[0])
    ref = f"Target({before})"
    if set(re.findall(r"Target\(\d+\)", str(then))) != {ref}:
        raise Refused(m[0])
    named(t, before, then)
    return [f"If(cond: {so(t, ref, m[2])}, then: {listing(then)})"]


# ---- Excess damage ----

EXCESS = 'Stored("excess")'
TO = r"(?: to (?:that (?:creature|permanent|planeswalker)|it|the creature \w+(?: \w+)? controls?))?"


def one_hit(found: list[str]) -> bool:
    """Whether one of these effects deals damage to one object, and only one does at all."""
    all_ = [f for f in found if "Damage(" in f]
    return len(all_) == 1 and bool(
        re.match(r"Damage\((?:source: [^,]+, )?to: Target\(\d+\), amount: (?!Divided)", all_[0])
    )


def dealt(t: Text, clause: str, found: list[str]) -> None:
    """Remembers that there can be excess damage to speak of."""
    if any("Damage(" in f or "Fight(" in f for f in found):
        t.notes["excess"] = "yes" if one_hit(found) and "max" not in str(t.targets) else "no"


AFTER.append(dealt)


def with_excess(found: list[str], more_: list[str]) -> list[str]:
    if EXCESS not in str(more_) or not one_hit(found) or "excess: " in str(found):
        return found
    return [f'{f[:-1]}, excess: Some("excess"))' if f.startswith("Damage(") else f for f in found]


NAMED_LATER.append(with_excess)


@more("value", rf"(?:the )?(?:amount of )?excess damage dealt{TO} this way")
def excess_dealt(t: Text, m: re.Match[str]) -> str:
    if t.notes.get("excess") != "yes":
        raise Refused(m[0])
    return EXCESS


@more("value", r"that (?:amount of )?excess damage")
def that_excess(t: Text, m: re.Match[str]) -> str:
    if t.much != EXCESS:
        raise Refused(m[0])
    return EXCESS


@more("condition", rf"excess damage was dealt(?:{TO}| to a (?:creature|permanent)) this way")
def was_excess(t: Text, m: re.Match[str]) -> str:
    if t.notes.get("excess") != "yes":
        raise Refused(m[0])
    # A player is never dealt excess damage; a planeswalker and a battle are, and aren't creatures.
    if m[0].endswith("a creature this way") and "Type(Creature)" not in t.targets[-1]:
        raise Refused(m[0])
    t.much = EXCESS
    return f"Compare({EXCESS}, Ge, N(1))"


@rule(
    r"((?s:.+))\. If the creature you control has trample, excess damage is dealt to that creature's "
    r"controller instead"
)
def excess_if_trample(t: Text, m: re.Match[str]) -> list[str]:
    *before, last = t.clause(m[1])
    to = re.search(r"\bto: (Target\(\d+\)), amount", last)
    if not last.startswith("Damage(") or not to:
        raise Refused(m[0])
    over = f"{last[:-1]}, excess_to: Some(Controller({to[1]})))"
    cond = f"Is({chosen(t, 'you control')}, [Has(Trample)])"
    return [*before, f"If(cond: {cond}, then: [{over}], or_else: [{last}])"]


# ---- The second half of a sentence ----


def same(t: Text) -> str:
    if not t.same:
        raise Refused("who")
    return t.same


@rule(r"(attacks?|blocks?|must be blocked)(?: (you|that player))? (this turn|this combat) if able")
def and_has_to(t: Text, m: re.Match[str]) -> list[str]:
    """ "Gains haste until end of turn and attacks this turn if able"."""
    what = describes(same(t))
    if m[1].startswith("must"):
        if m[2]:
            raise Refused(m[0])
        return rules([f"Must(what: BeBlocked(what: {what}))"], m[3])
    if m[2] and m[1].startswith("block"):
        raise Refused(m[0])
    whom = f", whom: Some({attacked(t, m[2])})" if m[2] else ""
    return rules([f"Must(what: {m[1].rstrip('s').title()}(what: {what}{whom}))"], m[3])


@rule(rf"deals? ((?:{QUANTITY} )?damage [^.\"]+)")
def and_deals(t: Text, m: re.Match[str]) -> list[str]:
    """ "Gets +1/+0 until end of turn and deals 1 damage to you"."""
    source = same(t)
    if source.startswith(("All(", "Each(")) or "max" in str(t.targets):
        raise Refused(m[0])
    return deal(t, source, m[1])
