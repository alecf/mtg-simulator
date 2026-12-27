"""What is attached to what: "enchanted by an Aura you control", "each Aura attached to it"."""

import re

from ..parse import (
    COUNTERS,
    NUM,
    Parser,
    Refused,
    Text,
    line_rule,
    more,
    number,
    one_of,
    rule,
)

KINDS = {"Aura": 'Subtype("Aura")', "Equipment": 'Subtype("Equipment")'}


@more("filters", r"(.+?) enchanted by (?:an Aura|Auras) you control")
def by_yours(t: Text, m: re.Match[str]) -> list[str]:
    what = t.filters(re.sub(r" that(?:'s| is|'re| are)$", "", m[1]))
    return [*what, 'Among(Host(All([Subtype("Aura"), ControlledBy(You)])))']


@more("each", r"Aura and Equipment attached to (.+)")
def each_attached(t: Text, m: re.Match[str]) -> str:
    to = t.thing(m[1])
    kinds = one_of(list(KINDS.values()))
    return f"Count(All([{kinds}, AttachedTo([Among({to})])]))"


@more("condition", rf"(.+?) (?:is|'s) enchanted by (exactly )?({NUM})( or more)? Auras?")
def by_so_many(t: Text, m: re.Match[str]) -> str:
    if bool(m[2]) == bool(m[4]):
        raise Refused(m[0])
    return so_many(t, "Aura", m[1], "Eq" if m[2] else "Ge", m[3])


@more("condition", rf"({NUM}) or more (Auras|Equipment) are attached to (.+)")
def so_many_attached(t: Text, m: re.Match[str]) -> str:
    return so_many(t, m[2].removesuffix("s"), m[3], "Ge", m[1])


def so_many(t: Text, kind: str, to: str, how: str, n: str) -> str:
    found = f"Count(All([{KINDS[kind]}, AttachedTo([Among({t.thing(to)})])]))"
    return f"Compare({found}, {how}, {number(n)})"


@more("condition", r"(~|it)(?: is|'s) (enchanted|equipped) or (?:enchanted|equipped)")
def either_attached(t: Text, m: re.Match[str]) -> str:
    kinds = one_of(list(KINDS.values()))
    return f"Exists([{kinds}, AttachedTo([Among({t.thing(m[1])})])])"


@line_rule(
    r"((?:Enchanted|Equipped) [A-Za-z]+|Lands you control) (is|are) (.+? creatures?(?: with .+?)?)"
    r"\. (?:It's still a land|They're still lands)\."
)
def also_creatures(p: Parser, m: re.Match[str]) -> list[str]:
    """What it is as long as this is there, which is what it could become as well."""
    becomes = "becomes" if m[2] == "is" else "become"
    still = "It's still a land" if m[2] == "is" else "They're still lands"
    if '"' in m[3]:
        raise Refused(m[0])
    subject = m[1][:1].lower() + m[1][1:]
    found = Text(p).effects(f"{subject} {becomes} {m[3]}. {still}.")
    n = re.fullmatch(r"Lasting\(what: (.+?), does: (\[.+\]), until: Forever\)", found[0])
    if len(found) != 1 or not n:
        raise Refused(m[0])
    what = re.fullmatch(r"All\((\[.+\])\)", n[1])
    return [f"Static(what: {what[1] if what else f'[Among({n[1]})]'}, does: {n[2]})"]


# ---- What an ability calls the thing that gave it ----


def is_giver(t: Text, name: str) -> bool:
    """Only in quotation marks does the name of the card stand there as it is written, since what
    has that ability is something else. [CR 201.5a]"""
    own = t.cards.name.replace('\\"', '"')
    return name in (own, own.partition(",")[0])


@more("thing", r"[A-Z].+")
def giver(t: Text, m: re.Match[str]) -> str:
    if not is_giver(t, m[0]):
        raise Refused(m[0])
    return "Giver"


@more("cost", r"(Sacrifice|Tap|Exile) ([A-Z].+)")
def pay_with_giver(t: Text, m: re.Match[str]) -> tuple[list[str], str]:
    if not is_giver(t, m[2]):
        raise Refused(m[0])
    act = {"Tap": "TapUntapped"}.get(m[1], m[1])
    return [f"{act}(what: [Among(Giver)])"], "Battlefield"


@more("value", rf"the number of ({COUNTERS}) counters on ([A-Z].+)")
def counters_on_giver(t: Text, m: re.Match[str]) -> str:
    if not is_giver(t, m[2]):
        raise Refused(m[0])
    return f'Counters("{m[1]}", Giver)'


@rule(r"([A-Z].+?) deals (.+)")
def giver_deals(t: Text, m: re.Match[str]) -> list[str]:
    if not is_giver(t, m[1]):
        raise Refused(m[0])
    found = t.clause(f"~ deals {m[2]}")
    if len(found) != 1 or not found[0].startswith("Damage(to: "):
        raise Refused(m[0])
    return [found[0].replace("Damage(", "Damage(source: Giver, ", 1)]


@rule(r"you may sacrifice ([A-Z].+?)\. (?:If you do|When you do), (.+)")
def sacrifice_giver(t: Text, m: re.Match[str]) -> list[str]:
    if not is_giver(t, m[1]) or t.targets:
        raise Refused(m[0])
    if ". When you do" in m[0]:
        if re.search(r"\b(?:it|its|that|those|them|they|this way)\b", m[2]):
            raise Refused(m[0])
        then = f"Reflexive(body: {Text(t.cards, it='This').body(m[2] + '.')})"
    else:
        then = ", ".join(t.effects(m[2] + "."))
        if t.targets:
            raise Refused(m[0])
    return [f"MayPay(cost: [Sacrifice(what: [Among(Giver)])], then: [{then}])"]
