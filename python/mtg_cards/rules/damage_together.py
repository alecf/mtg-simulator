"""What one source deals to several at the same time: "~ deals 2 damage to any target and 1 damage to
you" is one event, so lifelink gains once. [CR 120.3, 608.2c]"""

from __future__ import annotations

import re

from ..parse import OF_FACE, Parser
from ..ron import Node, Tree, nodes, read, write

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


# ---- Who is dealt more than one of these amounts ----

EVERY = frozenset({"player", "creature", "other"})
PLAYERS = {"You", "Players", "Opponents", "Controller", "Owner", "Opponent", "Player"}
MINE = Node("ControlledBy", [("", Node("You"))])


def filters_of(to: Tree, targets: list[Tree]) -> list[Tree]:
    """What is known about who this is."""
    if isinstance(to, Node) and to.fields and to.name == "All":
        found = to.fields[0][1]
    elif isinstance(to, Node) and to.fields and to.name == "Target":
        at = write(to.fields[0][1])
        spec = targets[int(at)] if at.isdigit() and int(at) < len(targets) else []
        found = (spec.get("what") if isinstance(spec, Node) else None) or []
    else:
        return []
    return found if isinstance(found, list) else []


def kinds(filters: list[Tree]) -> frozenset[str]:
    """Whether these can be players, creatures, or other permanents."""
    can = EVERY
    for f in filters:
        if not isinstance(f, Node):
            continue
        inside = f.fields[0][1] if f.fields else []
        if f.name in PLAYERS:
            can &= {"player"}
        elif f.name == "Type":
            # Anything else can be a creature, too.
            can &= {"creature"} if write(inside) == "Creature" else {"creature", "other"}
        elif f.name == "OneOf" and isinstance(inside, list):
            can &= frozenset().union(*(kinds([x]) for x in inside))
        elif f.name == "AllOf" and isinstance(inside, list):
            can &= kinds(inside)
    return can


def of_kind(to: Tree, targets: list[Tree]) -> frozenset[str]:
    if isinstance(to, Node):
        if to.name in PLAYERS:
            return frozenset({"player"})
        if to.name == "This":
            return EVERY - {"player"}
    return kinds(filters_of(to, targets))


def apart(one: Tree, other: Tree, targets: list[Tree]) -> bool:
    """Whether nobody and nothing can be both."""
    if not of_kind(one, targets) & of_kind(other, targets):
        return True
    for a, b in ((one, other), (other, one)):
        if isinstance(a, Node) and a.name == "Controller" and a.fields and a.fields[0][1] == b:
            return True
        theirs = filters_of(b, targets)
        if MINE in filters_of(a, targets) and Node("Not", [("", MINE)]) in theirs:
            return True
        for f in theirs:
            if isinstance(f, Node) and f.name == "Not" and f.fields and f.fields[0][1] != []:
                among = f.fields[0][1]
                if isinstance(among, Node) and among.name == "Among" and a in list(nodes(among)):
                    return True
    return False


def summed(damage: Node, targets: list[Tree]) -> Node:
    """Who can be dealt several of these amounts is dealt all of it as one damage, which is
    prevented or increased once. [CR 120.4b, 614.5, 616.1]"""
    more = damage.get("and")
    if not isinstance(more, list):
        return damage
    pairs: list[tuple[Tree, Tree]] = [(damage.get("to") or [], damage.get("amount") or [])]
    for x in more:
        assert isinstance(x, Node) and x.fields
        pairs.append((x.fields[0][1], x.fields[1][1]))
    if all(apart(a, b, targets) for i, (a, _) in enumerate(pairs) for b, _ in pairs[i + 1 :]):
        return damage
    parts = [f'If(Is(Slot("them"), [Among({write(to)})]), {write(n)}, N(0))' for to, n in pairs]
    own = {
        "to": read(f"Each([{', '.join(write(to) for to, _ in pairs)}])"),
        "amount": read(f"Sum([{', '.join(parts)}])"),
    }
    return Node("Damage", [(k, own.get(k, v)) for k, v in damage.fields or [] if k != "and"])


def each_summed(v: Tree, targets: list[Tree]) -> Tree:
    if isinstance(v, list):
        return [each_summed(x, targets) for x in v]
    here = v.get("targets")
    if isinstance(here, list):
        targets = here
    found = Node(v.name, v.fields and [(k, each_summed(x, targets)) for k, x in v.fields])
    return summed(found, targets) if found.name == "Damage" else found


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
    if not said or joining.pairs % said:
        return abilities
    return [write(each_summed(read(a), [])) for a in found]


OF_FACE.append(at_the_same_time)
