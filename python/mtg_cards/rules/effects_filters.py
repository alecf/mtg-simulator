"""Descriptions of objects: "creature with power less than or equal to the number of Islands you
control", "permanent that isn't a Dragon", "each creature with no counters on it"."""

from __future__ import annotations

import re

from ..parse import (
    COLORS,
    COUNTERS,
    NUM,
    PLAIN,
    SPELL_TYPES,
    TYPES,
    Refused,
    Text,
    all_of,
    more,
    one_of,
)
from .effects_values import ONES, STAT, STATS, one

HOW = {
    "less than or equal to": "Le", "greater than or equal to": "Ge", "less than": "Lt",
    "greater than": "Gt", "equal to": "Eq", "lesser": "Lt", "greater": "Gt",
}  # fmt: skip


@more("filters", rf"(.+?) with {STAT} X(?: or (less|greater))?(?P<rest> (?:in|from) .+| you .+)?")
def with_x(t: Text, m: re.Match[str]) -> list[str]:
    how = {"less": "Le", "greater": "Ge", None: "Eq"}[m[3]]
    return [*t.filters(m[1] + (m["rest"] or "")), f"{STATS[m[2]]}({how}, {t.x()})"]


@more(
    "filters",
    rf"(.+?) with {STAT} (less than or equal to|greater than or equal to|less than|greater than|"
    r"equal to) (.+)",
)
def with_as_much(t: Text, m: re.Match[str]) -> list[str]:
    if re.match(r"\w+ or\b", m[4]):
        raise Refused(m[0])
    text, where = m[4], ""
    if own := re.match(r"(?:its|their) (?:base )?(power|toughness|mana value)\b", text):
        # The number is that of each of these, and not of what has the ability.
        if (m[2], m[3], own[0], text) != ("toughness", "greater than", "its power", "its power"):
            raise Refused(m[0])
        return [*t.filters(m[1]), "TougherThanStrong"]
    # "... equal to ~'s power from your graveyard": the end belongs to the card.
    n = re.fullmatch(r"(.+?)( (?:in|from) (?:your|a) graveyard)", text)
    if n and "card" in m[1]:
        text, where = n[1], n[2]
    return [*t.filters(m[1] + where), f"{STATS[m[2]]}({HOW[m[3]]}, {t.value(text)})"]


@more("filters", r"(.+?) with power or toughness (\d+) or (less|greater)")
def either_stat(t: Text, m: re.Match[str]) -> list[str]:
    how = "Le" if m[3] == "less" else "Ge"
    return [*t.filters(m[1]), f"OneOf([Power({how}, N({m[2]})), Toughness({how}, N({m[2]}))])"]


@more(
    "filters",
    rf"(.+?) (?:without an? ({COUNTERS}) counter|with no ({COUNTERS}) counters) on (?:it|them)",
)
def lacks_counter(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f'Not(HasCounter("{m[2] or m[3]}"))']


@more("filters", r"(.+?) (?:with no counters|without counters|without a counter) on (?:it|them)")
def lacks_counters(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "Not(HasCounter(None))"]


@more("filters", rf"(.+?) with ({COUNTERS}) counters on (?:it|them)")
def has_counters(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] == "no":
        raise Refused(m[0])
    return [*t.filters(m[1]), f'HasCounter("{m[2]}")']


@more(
    "filters",
    rf"(.+?) (?:with|that has|that have) ({NUM}) or more ({COUNTERS}) counters on (?:it|them)",
)
def has_so_many(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f'CounterCount("{m[3]}", Ge, {t.amount(m[2])})']


@more(
    "filters",
    rf"(.+?) that (?:has|have) (?:an? ({COUNTERS}) counter|counters|a counter) on (?:it|them)",
)
def that_has(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), f'HasCounter("{m[2]}")' if m[2] else "HasCounter(None)"]


@more("filters", r"(.+?) with ([a-z ]+?)(?:, ([a-z ]+?),)? (?:or|and/or) ([a-z ]+)")
def one_keyword(t: Text, m: re.Match[str]) -> list[str]:
    has = [x for x in (m[2], m[3], m[4]) if x]
    if not all(x in PLAIN for x in has):
        raise Refused(m[0])
    return [*t.filters(m[1]), one_of([f"Has({PLAIN[x]})" for x in has])]


@more("filters", r"(.+?) (named|not named) ([A-Z~][^\",]*?)(?P<rest> you control| (?:in|from) .+)?")
def named(t: Text, m: re.Match[str]) -> list[str]:
    name = t.cards.name if m[3] == "~" else m[3]
    if not name or "~" in name or re.search(r" (?:or|and|with|that|to|onto|until) ", m[3]):
        raise Refused(m[0])
    found = f'Named("{name}")'
    if m[2] != "named":
        found = f"Not({found})"
    return [*t.filters(m[1] + (m["rest"] or "")), found]


def kind_of(t: Text, p: str) -> str:
    """What "a Wolf or a Werewolf" is, as one filter."""
    out = []
    for part in re.split(r",? (?:or|and/or) |, ", p):
        word = re.sub(r"^an? ", "", part)
        if word in ("token", "artifact token", "creature token"):
            out.append(
                all_of(
                    [*t.noun(word.removesuffix(" token"))] + ["Token"] if " " in word else ["Token"]
                )
            )
        elif alone := t.adjective(word):
            if alone == "Other":
                raise Refused(p)
            out.append(alone)
        else:
            if re.search(r"\b(?:card|spell)$", word):
                raise Refused(p)
            out.append(all_of(t.noun(word)))
    return one_of(out)


@more(
    "filters",
    r"(.+?) that(?:'s| is|'re| are) (?!blocked|blocking|attacking|enchanted|equipped|tapped)(not )?((?:an? )?[\w-]+(?: (?:creature|artifact|token))?(?:(?:, | or |, or )(?:an? )?[\w-]+)*)",
)
@more(
    "filters",
    r"(.+?) that (isn't|aren't) ((?:an? )?[\w-]+(?: (?:creature|artifact|token))?(?:(?:, | or |, or )(?:an? )?[\w-]+)*)",
)
def that_is(t: Text, m: re.Match[str]) -> list[str]:
    kind = kind_of(t, m[3])
    if "card" in m[1] and any(kind.startswith(f) for f in ("Token", "Tapped")):
        raise Refused(m[0])
    return [*t.filters(m[1]), f"Not({kind})" if m[2] else kind]


STANDS = {
    "attacking": "Attacking", "blocking": "Blocking", "tapped": "Tapped", "untapped": "Untapped",
    "blocked": "Blocked", "enchanted": 'enchanted', "equipped": "equipped",
    "attacking or blocking": "OneOf([Attacking, Blocking])",
    "enchanted or equipped": "",
}  # fmt: skip


@more("filters", rf"(.+?) that(?:'s| is|'re| are) ({'|'.join(STANDS)})")
def that_stands(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] in ("enchanted", "equipped", "enchanted or equipped"):
        return [*t.filters(m[1]), one_of([is_attached(w) for w in m[2].split(" or ")])]
    return [*t.filters(m[1]), STANDS[m[2]]]


def is_attached(word: str) -> str:
    return f'Among(Host(All([Subtype("{"Aura" if word == "enchanted" else "Equipment"}")])))'


@more(
    "filters",
    r"(.+?) attached to (~|it|that creature|that permanent|equipped creature|enchanted creature|a creature|a permanent|creatures|creatures you control|permanents you control|a creature you control)",
)
def attached(t: Text, m: re.Match[str]) -> list[str]:
    if m[2].startswith(("a ", "creatures", "permanents")):
        to = t.filters(m[2].removeprefix("a "))
        to = to or ["In(Battlefield)"]
        return [*t.filters(m[1]), f"AttachedTo([{', '.join(to)}])"]
    return [*t.filters(m[1]), f"AttachedTo([Among({one(t, m[2])})])"]


@more("filters", r"(.+?) you own but don't control")
def lost(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "OwnedBy(You)", "Not(ControlledBy(You))"]


@more("filters", r"(.+?) you control but don't own")
def borrowed(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.filters(m[1]), "ControlledBy(You)", "Not(OwnedBy(You))"]


@more("filters", rf"(.+?) other than ({ONES}|that player|you)")
def other_than(t: Text, m: re.Match[str]) -> list[str]:
    if m[2] in ("that player", "you"):
        raise Refused(m[0])
    return [*t.filters(m[1]), f"Not(Among({one(t, m[2])}))"]


@more("filters", rf"(.+?) that shares? a (color|creature type) with ({ONES})")
def shares(t: Text, m: re.Match[str]) -> list[str]:
    how = "SharesColor" if m[2] == "color" else "SharesCreatureType"
    return [*t.filters(m[1]), f"{how}({one(t, m[3])})"]


@more("filters", r"(.+?)(?:, | )except for ((?:[A-Z]\w+(?:, |,? and )?)+)")
def but_not(t: Text, m: re.Match[str]) -> list[str]:
    kinds = [t.subtype(w) for w in re.split(r",? and |, ", m[2]) if w]
    return [*t.filters(m[1]), f"Not({one_of(kinds)})"]


@more(
    "filters",
    rf"((?:non)?(?:{'|'.join([*TYPES, *SPELL_TYPES, *COLORS, 'token'])})(?:, (?:non)?[a-z]+)*,? (?:non)[a-z]+) ([a-z]+)(?P<rest> .+)?",
)
def several_nots(t: Text, m: re.Match[str]) -> list[str]:
    """ "Noncreature, nonland permanent": all of these are so. Only what is denied can be listed."""
    front = []
    for w in re.split(r", | ", m[1]):
        f = t.adjective(w)
        if f is None or not w.startswith("non"):
            raise Refused(m[0])
        front.append(f)
    return [*t.filters(m[2] + (m["rest"] or "")), *front]
