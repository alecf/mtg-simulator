"""How something was cast: with how much mana, from where, and for which cost."""

import re
from copy import deepcopy

from ..parse import Refused, Text, more

HOW = {
    "greater than": "Gt", "less than": "Lt", "equal to": "Eq",
    "greater than or equal to": "Ge", "less than or equal to": "Le",
}  # fmt: skip


def the_spell(t: Text) -> Text:
    """ "It" is the spell, if it is something that was cast, in "whenever you cast a spell"."""
    u = deepcopy(t)
    if t.it is None and t.when.startswith("Casts("):
        u.it = "Triggering"
    return u


@more("condition", r".*\bmana was spent to cast (?:it|that spell)")
def spent_on_it(t: Text, m: re.Match[str]) -> str:
    u = the_spell(t)
    if u.it == t.it:
        raise Refused(m[0])
    return u.condition(m[0])


@more(
    "condition",
    rf"the (?:total )?amount of mana spent to cast (it|that spell|~|this spell) (?:is|was) ({'|'.join(HOW)}) (.+)",
)
def spent_compared(t: Text, m: re.Match[str]) -> str:
    u = the_spell(t)
    spell = u.the(m[1])
    stat = re.fullmatch(r"(?:its|that spell's) mana value", m[3])
    value = f"ManaValue({spell})" if stat else Text(t.cards).value(m[3])
    return f"Compare(SpentOn({spell}), {HOW[m[2]]}, {value})"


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
