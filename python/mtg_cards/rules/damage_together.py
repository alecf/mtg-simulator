"""What one source deals to several at the same time: "~ deals 2 damage to any target and 1 damage to
you" is one event, so lifelink gains once. [CR 120.3, 608.2c]"""

from __future__ import annotations

import re

from ..parse import OF_FACE, Parser
from ..ron import Node, Tree, read, write

#: The verb. What is said after the last one in a sentence is dealt by one source.
DEALS = re.compile(r"\bdeals?\b")
TWO = re.compile(r"\bDamage\(.*\bDamage\(")


def more_in(sentence: str) -> int:
    """How many amounts there are besides the first: "2 damage to any target and 1 damage to you"."""
    if re.search(r"\bwould deal\b", sentence):
        return 0
    return max(0, len(re.findall(r"\bdamage\b[^.]*? to\b", DEALS.split(sentence)[-1])) - 1)


def joined(one: Tree, other: Tree) -> bool:
    """Whether `other` could be more of the same: from the same source, and nothing remembers it."""
    if not (isinstance(one, Node) and isinstance(other, Node)):
        return False
    if one.name != "Damage" or other.name != "Damage" or one.get("source") != other.get("source"):
        return False
    known = {"source", "to", "amount", "dealt"}
    if {k for k, _ in other.fields or []} - known or {k for k, _ in one.fields or []} - {
        *known,
        "and",
    }:
        return False
    return (one.get("dealt") is None) == (other.get("dealt") is None)


class Joining:
    def __init__(self) -> None:
        self.pairs = 0
        #: What was called something else before it was all one.
        self.renamed: dict[str, str] = {}

    def tree(self, v: Tree) -> Tree:
        if isinstance(v, Node):
            return Node(v.name, v.fields and [(k, self.tree(x)) for k, x in v.fields])
        found: list[Tree] = []
        for x in map(self.tree, v):
            if found and joined(found[-1], x):
                self.join(found[-1], x)
            else:
                found.append(x)
        return found

    def join(self, one: Tree, other: Tree) -> None:
        assert isinstance(one, Node) and isinstance(other, Node)
        self.pairs += 1
        to, amount, was = other.get("to"), other.get("amount"), one.get("and")
        assert to is not None and amount is not None
        pair = Node("", [("", to), ("", amount)])
        one.set("and", [*(was if isinstance(was, list) else []), pair])
        name, first = other.get("dealt"), one.get("dealt")
        if name is not None and first is not None:
            self.renamed[write(name)] = write(first)


def at_the_same_time(p: Parser, abilities: list[str]) -> list[str]:
    """Only if all of them are said in one sentence each: "It deals 2 damage to any target. It deals 1
    damage to you" is one after the other."""
    if not any(TWO.search(a) for a in abilities):
        return abilities
    joining, found = Joining(), []
    for a in abilities:
        joining.renamed = {}
        now = write(joining.tree(read(a)))
        for name, first in joining.renamed.items():
            now = now.replace(f"Slot({name})", f"Slot({first})")
        found.append(now)
    said = sum(more_in(s) for s in re.split(r"[.\n]", p.about))
    # Liquid Fire says it once for what is a mode for each number.
    return found if said and joining.pairs % said == 0 else abilities


OF_FACE.append(at_the_same_time)
