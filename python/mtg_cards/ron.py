"""Definitions as trees, to change what a part of one is about after it has been read."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass

TOKEN = re.compile(r'"(?:[^"\\]|\\.)*"|-?\d+|\w+|[()\[\]:,]')


@dataclass
class Node:
    """`Name`, `Name(a, key: b)`, or without a name `(key: b)`. An atom has no fields."""

    name: str
    fields: list[tuple[str, Tree]] | None = None

    def get(self, key: str) -> Tree | None:
        return next((v for k, v in self.fields or [] if k == key), None)

    def set(self, key: str, value: Tree, first: bool = False) -> None:
        fields = self.fields = self.fields or []
        for i, (k, _) in enumerate(fields):
            if k == key:
                fields[i] = (key, value)
                return
        fields.insert(0 if first else len(fields), (key, value))


type Tree = Node | list[Tree]


def read(text: str) -> Tree:
    tokens = TOKEN.findall(text)
    at = 0

    def value() -> Tree:
        nonlocal at
        word = tokens[at]
        if word == "[":
            at += 1
            out: list[Tree] = []
            while tokens[at] != "]":
                out.append(value())
                at += tokens[at] == ","
            at += 1
            return out
        node = Node("")
        if word != "(":
            node.name = word
            at += 1
            if at == len(tokens) or tokens[at] != "(":
                return node
        node.fields = []
        at += 1
        while tokens[at] != ")":
            key = ""
            if tokens[at + 1] == ":":
                key = tokens[at]
                at += 2
            node.fields.append((key, value()))
            at += tokens[at] == ","
        at += 1
        return node

    found = value()
    if at != len(tokens):
        raise ValueError(text)
    return found


def write(tree: Tree) -> str:
    if isinstance(tree, list):
        return "[" + ", ".join(map(write, tree)) + "]"
    if tree.fields is None:
        return tree.name
    fields = (f"{k}: {write(v)}" if k else write(v) for k, v in tree.fields)
    return f"{tree.name}({', '.join(fields)})"


def nodes(tree: Tree) -> Iterator[Node]:
    """All of them, this one first."""
    if isinstance(tree, Node):
        yield tree
        children = [v for _, v in tree.fields or []]
    else:
        children = tree
    for c in children:
        yield from nodes(c)
