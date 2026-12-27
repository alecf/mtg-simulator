""" "The difference": how much more there is of one thing than of the other, where the condition just
before has compared them. "If you have fewer than seven cards in hand, draw cards equal to the
difference."
"""

from __future__ import annotations

import re

from ..parse import NAMED_LATER, NUM, Refused, Text, more, rule
from ..ron import Node, Tree, read, write

__all__: list[str] = []


def sides(cond: Tree) -> tuple[Tree, Tree, str]:
    """What is compared with what, and how."""
    if isinstance(cond, Node) and cond.fields and cond.name == "AllOf":
        cond = cond.fields[0][1][-1]  # type: ignore[index]
    if isinstance(cond, Node) and cond.fields and cond.name == "Compare":
        (_, one), (_, how), (_, other) = cond.fields
        return one, other, write(how)
    if isinstance(cond, Node) and cond.fields and cond.name == "Is":
        (_, who), (_, said) = cond.fields
        if isinstance(said, list) and len(said) == 1 and isinstance(said[0], Node):
            is_, ref = said[0], write(who)
            fields = [v for _, v in is_.fields or []]
            if is_.name == "HasCards" and write(fields[0]) == "Hand":
                return read(f"HandSize({ref})"), fields[2], write(fields[1])
            if is_.name == "Life":
                return read(f"Life({ref})"), fields[1], write(fields[0])
            if is_.name in ("Power", "Toughness", "ManaValue"):
                return read(f"{is_.name}({ref})"), fields[1], write(fields[0])
    raise Refused(f"the difference between what: {write(cond)}")


@more("value", r"the difference")
def difference(t: Text, m: re.Match[str]) -> str:
    cond = t.notes.get("compared")
    if not cond:
        raise Refused("the difference between what")
    one, other, how = sides(read(cond))
    if how in ("Lt", "Le"):
        one, other = other, one
    elif how not in ("Gt", "Ge"):
        raise Refused(m[0])
    if isinstance(other, Node) and other.name == "N" and other.fields:
        return f"Sum([{write(one)}, N(-{write(other.fields[0][1])})])"
    return f"Sum([{write(one)}, Times(-1, {write(other)})])"


@more("condition", rf"((?:more|fewer) than {NUM}) (.+? (?:was|were) \w+ this way)")
def so_many_done(t: Text, m: re.Match[str]) -> str:
    """ "Fewer than two cards were discarded this way"."""
    how, n = t.how_many(m[1])
    of = t.value("the number of " + re.sub(r" (?:was|were) ", " ", m[2]))
    return f"Compare({of}, {how}, {n})"


@more("condition", r"it had power (greater|less) than (.+'s power)")
def had_power(t: Text, m: re.Match[str]) -> str:
    of = t.value("its power")
    return f"Compare({of}, {'Gt' if m[1] == 'greater' else 'Lt'}, {t.value(m[2])})"


DISCOVERED = 'Slot("discovered")'


@more("condition", rf"the discovered card's mana value is ((?:more|greater|less) than {NUM})")
def discovered(t: Text, m: re.Match[str]) -> str:
    """Without a card there is nothing to ask this about."""
    how, n = t.how_many(m[1].replace("greater", "more"))
    t.notes["compared"] = found = f"Compare(ManaValue({DISCOVERED}), {how}, {n})"
    return f"AllOf([Compare(Count({DISCOVERED}), Ge, N(1)), {found}])"


def named(found: list[str], after: list[str]) -> list[str]:
    if DISCOVERED in str(after) and found[-1].startswith("Act(act: Discover, "):
        found = [*found[:-1], found[-1][:-1] + ', slot: "discovered")']
    return found


NAMED_LATER.append(named)


@rule(r"exile (?:a number of )?cards from your hand equal to (.+)")
def exile_so_many(t: Text, m: re.Match[str]) -> list[str]:
    of, slot = t.value(m[1]), t.new_slot()
    return [
        f'Choose(who: You, from: [In(Hand), OwnedBy(You)], min: {of}, max: {of}, slot: "{slot}")',
        f'Move(what: Slot("{slot}"), to: Exile)',
    ]
