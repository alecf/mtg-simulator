"""How something was cast: with how much mana, from where, and for which cost."""

import re

from ..parse import MANY, NUM, Refused, Text, listing, more, number, rule

HOW = {
    "greater than": "Gt", "less than": "Lt", "equal to": "Eq",
    "greater than or equal to": "Ge", "less than or equal to": "Le",
}  # fmt: skip


MANA_NAMES = {"white": "White", "blue": "Blue", "black": "Black", "red": "Red", "green": "Green"}


def spell(t: Text, p: str) -> str:
    """ "It" is the spell, if it is something that was cast, in "whenever you cast a spell"."""
    return "Triggering" if t.it is None and p == "it" and t.when.startswith("Casts(") else t.the(p)


@more("condition", rf"(?:at least ({NUM})|({MANY})|(no)) mana was spent to cast (it|that spell)")
def spent_on_it(t: Text, m: re.Match[str]) -> str:
    cmp, n = ("Ge", number(m[1])) if m[1] else t.how_many(m[2] or "no")
    return f"Compare(SpentOn({spell(t, m[4])}), {cmp}, {n})"


@more(
    "condition",
    rf"the (?:total )?amount of mana spent to cast (it|that spell|~|this spell) (?:is|was) ({'|'.join(HOW)}) (.+)",
)
def spent_compared(t: Text, m: re.Match[str]) -> str:
    which = spell(t, m[1])
    stat = re.fullmatch(r"(?:its|that spell's) mana value", m[3])
    value = f"ManaValue({which})" if stat else Text(t.cards).value(m[3])
    return f"Compare(SpentOn({which}), {HOW[m[2]]}, {value})"


@more(
    "condition",
    rf"(at least )?({NUM}) (or more )?colors of mana were spent to cast (it|~|this spell)",
)
def colors_were_spent(t: Text, m: re.Match[str]) -> str:
    if t.the(m[4]) != "This" or bool(m[1]) == bool(m[3]):
        raise Refused(m[0])
    return f"Compare(ColorsSpent, Ge, {number(m[2])})"


@more("condition", rf"at least ({NUM}) mana of the same color was spent to cast (it|~|this spell)")
def of_one_color(t: Text, m: re.Match[str]) -> str:
    if t.the(m[2]) != "This":
        raise Refused(m[0])
    each = [f"Compare(ManaSpent({c}), Ge, {number(m[1])})" for c in MANA_NAMES.values()]
    return f"AnyOf([{', '.join(each)}])"


SPENT = r"if (?:\{[WUBRGC]\})+ was spent to cast this spell"


@rule(rf"(.+?) ({SPENT}),? and (.+ {SPENT})")
def both_if_spent(t: Text, m: re.Match[str]) -> list[str]:
    return [*t.clause(f"{m[1]} {m[2]}"), *t.clause(m[3])]


@rule(rf"((?:(?!\bif\b).)+) ({SPENT})")
def only_if_spent(t: Text, m: re.Match[str]) -> list[str]:
    """Targets are chosen whether it was or not. [CR 601.2c]"""
    cond = t.condition(m[2].removeprefix("if "))
    return [f"If(cond: {cond}, then: {listing(t.clause(m[1]))})"]


@more("condition", r"\{C\} was spent to cast (it|~|this spell)")
def colorless_spent(t: Text, m: re.Match[str]) -> str:
    if t.the(m[1]) != "This":
        raise Refused(m[0])
    return "Compare(ManaSpent(Colorless), Ge, N(1))"


@more("condition", r"(?:it|~) was cast from your (graveyard|hand)")
def cast_from_yours(t: Text, m: re.Match[str]) -> str:
    if t.it != "This":
        raise Refused(m[0])
    zone = m[1].title()
    return f"AllOf([WasCast(You), WasCastFrom({zone}), Is(This, [OwnedBy(You)])])"


@more("each", r"color of mana spent to cast (it|~|this spell)")
def colors_spent(t: Text, m: re.Match[str]) -> str:
    if m[1] == "it" and t.it != "This":
        raise Refused(m[0])
    return "ColorsSpent"
