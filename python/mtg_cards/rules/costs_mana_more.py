"""More about mana: colors that were chosen, "add [more] instead", and spending it as though it were
of another color."""

import re

from ..parse import MANA, NUM, Parser, Refused, Text, line_rule, listing, more, rule
from .costs_change import which_spells


@line_rule(rf"(\{{T\}}(?:, [^:.]+)?): Add ({MANA}) or one mana of the chosen color\.")
def or_the_chosen(p: Parser, m: re.Match[str]) -> list[str]:
    """Two abilities, one for each kind, of which either can be used. That is all that a choice
    comes to for an ability that makes mana."""
    return [
        a
        for what in (m[2], "one mana of the chosen color")
        for a in p.activated(f"{m[1]}: Add {what}.")
    ]


@rule(
    rf"add one mana of (any (?:type|color) .+)\. If ([^.]+), add ({NUM}) mana of that (?:type|color) instead"
)
def more_of_that_type(t: Text, m: re.Match[str]) -> list[str]:
    usual = t.clause(f"add one mana of {m[1]}")
    then = t.clause(f"add {m[3]} mana of {m[1].replace('any ', 'any one ', 1)}")
    return [f"If(cond: {t.condition(m[2])}, then: {listing(then)}, or_else: {listing(usual)})"]


@more("filters", r"Urza's (Mine|Tower|Power-Plant)")
def urzas(t: Text, m: re.Match[str]) -> list[str]:
    """Both words are types of the land."""
    return ['Subtype("Urza\'s")', f'Subtype("{m[1]}")']


# ---- As though it were mana of another color ----


@line_rule(
    r"You (?:may spend mana as though it were mana of any (color|type)|can spend mana of any (type))"
    r"(?: to (cast|activate) (.+))?\."
)
def as_though(p: Parser, m: re.Match[str]) -> list[str]:
    """[CR 609.4b]"""
    parts = ["colors_only: true"] if m[1] == "color" else []
    if m[3] == "cast":
        kinds = which_spells(Text(p), m[4])
        if kinds.by or kinds.this_turn or kinds.your_turn:
            raise Refused(m[0])
        kinds.by = "You"
        parts.insert(0, f"of: Some({kinds})")
    elif m[3]:
        found = re.fullmatch(r"abilities of (.+)", m[4])
        if not found:
            raise Refused(m[0])
        what = listing(Text(p).filters(found[1]))
        parts.insert(0, f"of: Some(Abilities(activated_by: Some(You), of: {what}, mana: true))")
    return [f"AnyMana({', '.join(parts)})"]
