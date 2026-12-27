""" "Repeat this process": everything that the ability has said so far, once more.

What decides it can stand anywhere in the last instruction ("if you do, draw a card and repeat this
process"), so that it only notes there that it is to be repeated.
"""

from __future__ import annotations

import re

from ..parse import FINISH, TOGETHER, Refused, Text, listing, more, rule
from ..ron import Node, read, write
from .library_play import done_to

AGAIN = 'Note(what: You, slot: "again")'
ONCE = 'Note(what: You, slot: "once more")'
#: Or whoever else decides that: "that opponent may repeat this process".
MARK = re.compile(r'Note\(what: [^\[\]]+?, slot: "again"\)')
START = 'Note(what: Each([]), slot: "again")'
TIMES = {"once": 1, "two more times": 2, "three more times": 3, "six more times": 6}


@rule(
    r"(you may )?repeat this process( any number of times| as many times as (?:you|they) choose)?"
)
def once_more(t: Text, m: re.Match[str]) -> list[str]:
    if bool(m[1]) != bool(m[2]):
        raise Refused(m[0])
    return [f"May(then: [{AGAIN}])" if m[1] else AGAIN]


@rule(rf"repeat this process ({'|'.join(TIMES)})")
def so_often(t: Text, m: re.Match[str]) -> list[str]:
    return [ONCE] * TIMES[m[1]]


@rule(r"([^.]+ unless you pay (?:\{[^}X]+\})+) and repeat this process")
def paid_for_it(t: Text, m: re.Match[str]) -> list[str]:
    [found] = t.clause(m[1])
    node = read(found)
    if not isinstance(node, Node) or node.name != "MayPay" or node.get("then"):
        raise Refused(m[0])
    node.set("then", [read(AGAIN)])
    return [write(node)]


def anew(does: list[str]) -> list[str]:
    """Nothing is known any more of what was done the time before."""
    text = str(does)
    kept = [
        slot
        for slot in dict.fromkeys(re.findall(r'\b\w+: "([^"]+)"', text))
        if f'Slot("{slot}")' in text
        and f'Stored("{slot}")' not in text
        and not re.search(rf'ForEach\([^\[]*slot: "{slot}"', text)
    ]
    return [f'Note(what: Each([]), slot: "{slot}")' for slot in kept] + does


def repeated(t: Text, found: list[str]) -> list[str]:
    """[CR 608.2c]: in the order written, so what is written after it comes after all of them."""
    if ONCE in found or f"then: [{ONCE}])" in str(found):
        i = next(i for i, f in enumerate(found) if ONCE in f)
        said, last = found[:i], found[i:]
        while last and last[0] == ONCE:
            last = last[1:]
            said = [*said, *anew(found[:i])]
        if last and ONCE in last[0]:
            if (
                not (m := re.fullmatch(r"If\(cond: (.+), then: \[(.+)\]\)", last[0]))
                or m[2] != ONCE
            ):
                raise Refused("what is repeated")
            said, last = [*said, f"If(cond: {m[1]}, then: {listing(anew(found[:i]))})"], last[1:]
        found = [*said, *last]
    if MARK.search(str(found)):
        i = next(i for i, f in enumerate(found) if MARK.search(f))
        does, last = found[: i + 1], found[i + 1 :]
        # What was found the times before isn't known any more.
        for slot in re.findall(r'\b(?!what)\w+: "([^"]+)"', str(does)):
            if f'Slot("{slot}")' in str(last) or f'Stored("{slot}")' in str(last):
                raise Refused("what was done each time")
        cond = 'Compare(Count(Slot("again")), Ge, N(1))'
        found = [f"Process(does: {listing([START, *anew(does)])}, again: {cond})", *last]
    return found


def only_repeated(parser: object, abilities: list[str]) -> list[str]:
    text = str(abilities)
    if ONCE in text or len(MARK.findall(text)) != text.count(START):
        raise Refused("what is repeated")
    return abilities


@more(
    "condition",
    r"two (.*?)cards that share a color (?:were|are) (milled|exiled|revealed|discarded) this way",
)
def same_color(t: Text, m: re.Match[str]) -> str:
    """Then their colors are more, counted for each card, than there are among them."""
    those = done_to(t, f"{m[1]}cards", m[2])
    return f"Compare(ColorsAmong({those}), Lt, ColorCount({those}))"


FINISH.append(repeated)
TOGETHER.append(only_repeated)
