"""Copies of cards that are cast, more of the tokens that were
just described, and what is said of tokens that were made.
"""

from __future__ import annotations

import re

from ..parse import MADE, Parser, Refused, Text, line_rule, listing, more, rule
from .effects_tokens import copied
from .effects_values import ONES, STATS, one

# ---- Copies of cards ----

COSTS = r"(?:\{[^}]+\})+"


@rule(
    r"((?:exile|[a-z ]+ exiles) [^.\"]+?)(?:\. (?:If you do, )?|,? and |, then )(?i:copy) (?:it|that card)"
    r"( twice| three times)?(?:\. You may|, then you may|,? and you may) cast the cop(y|ies)"
    rf"(?: (without paying (?:its|their) mana costs?)| by paying ({COSTS}) rather than paying its mana cost)?"
)
def cast_the_copies(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 707.12]"""
    *before, last = t.clause(m[1])
    if not last.startswith("Move(") or "to: Exile" not in last or "max: " in "".join(t.targets):
        raise Refused(m[0])
    if s := re.search(r', slot: "([^"]+)"', last):
        card = s[1]
    else:
        card = t.new_slot()
        last = f'{last[:-1]}, slot: "{card}")'
    n = {None: 1, " twice": 2, " three times": 3}[m[2]]
    if (n > 1) != (m[3] == "ies"):
        raise Refused(m[0])
    slots = [t.new_slot() for _ in range(n)]
    out = [*before, last, *(f'CopyCard(what: Slot("{card}"), slot: "{s}")' for s in slots)]
    t.unclear = True
    if n > 1:
        if not m[4]:
            raise Refused(m[0])
        which = ", ".join(f'Slot("{s}")' for s in slots)
        return [*out, f"CastFree(what: Each([{which}]), any_number: true)"]
    copy = f'what: Slot("{slots[0]}")'
    if m[5]:
        return [*out, f'CastFor({copy}, cost: [Mana("{m[5]}")])']
    return [*out, f"{'CastFree' if m[4] else 'CastPaying'}({copy})"]


# ---- More of the same tokens ----

MANY = r"two|three|four|five"


@rule(
    rf"(create an? ([^.\"]+? token)([^.\"]*))\. If ([^,.]+), (?:instead )?create ({MANY}) of those tokens(?: instead)?"
)
def more_of_them(t: Text, m: re.Match[str]) -> list[str]:
    if "instead" not in m[0]:
        raise Refused(m[0])
    cond = t.condition(m[4])
    if t.targets:
        raise Refused(m[0])
    one = t.clause(m[1])
    many = t.clause(f"create {m[5]} {m[2]}s{m[3]}")
    return [f"If(cond: {cond}, then: [{', '.join(many)}], or_else: [{', '.join(one)}])"]


@rule(
    r"create a (tapped )?token that's a copy of ([^,.\"]+)\. If that (?:token|\w+) (?:is|has) ([^,.]+), "
    r"(?:instead )?create (two|three) (?:of those tokens|tokens that are copies of it)(?: instead)?"
)
def more_copies(t: Text, m: re.Match[str]) -> list[str]:
    """ "If that token is a Squirrel, instead create two tokens that are copies of it"."""
    if "instead" not in m[0]:
        raise Refused(m[0])
    what = copied(t, m[2])
    kind = t.filters(re.sub("^an? ", "", m[3]))
    if not what.startswith("Target(") or len(kind) != 1 or "Subtype(" not in kind[0]:
        raise Refused(m[0])
    tapped = ", tapped: true" if m[1] else ""
    n = {"two": 2, "three": 3}[m[4]]
    make = f"token: CopyOf(of: {what}){tapped})"
    return [
        f"If(cond: Is({what}, {listing(kind)}), then: [Create(count: N({n}), {make}], "
        f"or_else: [Create({make}])"
    ]


@more(
    "condition",
    rf"({ONES})(?:'s)? (power|toughness|mana value) (?:is|was) (\d+)(?: or (less|greater))?",
)
def its_number(t: Text, m: re.Match[str]) -> str:
    who = "it" if m[1] == "its" else m[1]
    how = {"less": "Le", "greater": "Ge", None: "Eq"}[m[4]]
    return f"Is({one(t, who)}, [{STATS[m[2]]}({how}, N({m[3]}))])"


# ---- Tokens for several, or attacking somebody ----


@rule(r"for each opponent, (create [^\".]+? that's tapped and attacking) that player")
def one_for_each(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 508.4]"""
    found = t.clause(m[1])
    if len(found) != 1 or found[0].count("combat: Attacking()") != 1 or "who: " in found[0]:
        raise Refused(m[0])
    slot = t.new_slot()
    made = found[0].replace("Attacking()", f'Attacking(whom: Slot("{slot}"))')
    return [f'ForEach(what: Opponents, slot: "{slot}", do: [{made}])']


@rule(r"populate\. The token(?: created this way)? (enters tapped and attacking|gains haste)")
def populated(t: Text, m: re.Match[str]) -> list[str]:
    """[CR 701.36a]"""
    slot, made = t.new_slot(), ""
    if m[1].startswith("enters"):
        made = ", tapped: true, combat: Attacking()"
    t.made, t.unclear = "one", True
    t.known_as = {**t.known_as, "it": MADE}
    out = [
        f'Choose(from: [Token, Type(Creature), ControlledBy(You)], slot: "{slot}")',
        f'Create(token: CopyOf(of: Slot("{slot}")){made}, slot: "made")',
    ]
    if not made:
        out.append('Lasting(what: Slot("made"), does: [Gain([Keyword(Haste)])], until: Forever)')
    return out


@line_rule(
    r"Whenever a player attacks one of your opponents, that attacking player (creates an? tapped [^\".]+?) "
    r"that's attacking that opponent\."
)
def attacker_creates(p: Parser, m: re.Match[str]) -> list[str]:
    when = "AttacksWith(who: Players, whom: [Opponent])"
    found = Text(p, when=when).clause("you " + m[1].replace("creates", "create"))
    if len(found) != 1 or not found[0].startswith("Create("):
        raise Refused(m[0])
    made = f"{found[0][:-1]}, combat: Attacking(whom: TriggeringOther))"
    made = made.replace("Create(", "Create(who: TriggeringPlayer, ", 1)
    return [f"Triggered(when: {when}, body: (effects: [{made}]))"]


# ---- Of all of one name ----


@rule(
    r"(create an? [^\"]*?token[^\"]*?) that's ((?:white|blue|black|red|green)(?:, (?:white|blue|black|red|green))*,? and (?:white|blue|black|red|green))"
)
def in_those_colors(t: Text, m: re.Match[str]) -> list[str]:
    """ "An 8/8 Beast creature token that's red, green, and white"."""
    n = re.fullmatch(r"(create an? \d+/\d+ )(.+)", m[1])
    if not n:
        raise Refused(m[0])
    return t.clause(f"{n[1]}{m[2]} {n[2]}")
