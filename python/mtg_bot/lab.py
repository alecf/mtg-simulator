"""Comparing networks on games that were recorded once (`docs/BOT.md`, 22): the same data and time for each design.

    python -m mtg_bot.lab NAME [NAME...] --updates 1500 --seeds 2

Not a part of the bot. It asks: which design learns most from the same games? Each has to say what the recorded pilot
chose, and who won. Options that look the same, such as two copies of a card, count as the same choice.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import time
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from .runs import RUNS

LAB = RUNS / "netlab"
GROUPS, GLOBALS, OBJECT, OPTION, PLAIN = 10, 168, 48, 72, 24
BONDS = 6
ABILITIES = 7
#: Words of a definition are cut off here: nearly none is as deep.
DEPTH = 24

# ---- Data ----


def leaves(definition: Any) -> list[tuple[int, str, float, int, int]]:
    """A definition as the nodes of a tree: the one it belongs to, its word, its number, its place there, its depth."""
    out: list[tuple[int, str, float, int, int]] = []

    def node(parent: int, word: str, number: float, place: int, depth: int) -> int:
        out.append((parent, word, number, min(place, 7), min(depth, DEPTH - 1)))
        return len(out) - 1

    def read(x: Any, parent: int, place: int, depth: int) -> None:
        if x is None or x is False:
            return
        if x is True:
            node(parent, "true", 0, place, depth)
        elif isinstance(x, (int, float)):
            node(parent, "number", max(-20.0, min(20.0, float(x))), place, depth)
        elif isinstance(x, str):
            symbols = re.findall(r"\{([^}]*)\}", x)
            for s in symbols:
                if s.isdigit():
                    node(parent, "{generic}", float(s), 0, depth)
                else:
                    node(parent, "{" + s + "}", 0, 0, depth)
            if not symbols:
                node(parent, x, 0, place, depth)
        elif isinstance(x, list):
            for i, y in enumerate(x):
                read(y, parent, i, depth)
        else:
            for k, y in x.items():
                empty = y is None or y is False or y == [] or y == {}
                if empty or (depth == 1 and y == 0):
                    continue
                read(y, node(parent, k, 0, place, depth), 0, depth + 1)

    root = node(-1, "card", 0, 0, 0)
    read(definition, root, 0, 1)
    return out


def ragged(first: torch.Tensor, count: torch.Tensor) -> tuple[torch.Tensor, torch.Tensor]:
    """The places of rows that belong to several things, and which of those each belongs to."""
    of = torch.repeat_interleave(torch.arange(len(count)), count)
    begin = count.cumsum(0) - count
    return torch.arange(len(of)) - begin[of] + first[of], of


@dataclass
class Batch:
    globals: torch.Tensor
    win: torch.Tensor
    #: Per object: its step, its place among those of the step, what it is, where, and how many.
    object_step: torch.Tensor
    object_place: torch.Tensor
    object_row: torch.Tensor
    object_group: torch.Tensor
    object_count: torch.Tensor
    #: The distinct objects, and the distinct cards.
    row_card: torch.Tensor
    row_about: torch.Tensor
    cards: torch.Tensor
    plain: torch.Tensor
    words: torch.Tensor
    identity: torch.Tensor
    #: The definitions of the cards, by nodes.
    node_card: torch.Tensor
    node_parent: torch.Tensor
    node_word: torch.Tensor
    node_number: torch.Tensor
    node_place: torch.Tensor
    node_depth: torch.Tensor
    #: The distinct kinds of nodes, and which one each is.
    kinds: torch.Tensor
    node_kind: torch.Tensor
    node_ability: torch.Tensor
    option_step: torch.Tensor
    option_about: torch.Tensor
    #: Among all objects; the one after the last stands for nothing.
    option_from: torch.Tensor
    option_to: torch.Tensor
    #: Whether it is what was chosen, or looks just like it.
    right: torch.Tensor
    taken_step: torch.Tensor
    taken: torch.Tensor
    #: Among all objects; after those and "nothing" come the viewer and the opponent.
    link_bond: torch.Tensor
    link_from: torch.Tensor
    link_to: torch.Tensor
    #: 0 attack, 1 block, 2 priority, 3 anything else.
    about: torch.Tensor

    def __len__(self) -> int:
        return len(self.win)

    def first_option(self) -> torch.Tensor:
        n = torch.bincount(self.option_step, minlength=len(self))
        return n.cumsum(0) - n

    def to(self, device: str) -> Batch:
        return Batch(**{k: v.to(device) for k, v in vars(self).items()})


class Recorded:
    """A file of `mtg-bot play out=... cards=...`."""

    def __init__(
        self, name: str, vocabulary: dict[str, int] | None = None, known: Sequence[str] = ()
    ) -> None:
        a: dict[str, torch.Tensor] = {}
        with open(LAB / f"{name}.bin", "rb") as f:
            head = json.loads(f.readline())
            for key, kind, shape in head["lists"]:
                flat = np.fromfile(f, dtype=kind, count=int(np.prod(shape)))
                a[key] = torch.from_numpy(flat.reshape(shape))
        self.a, self.names = a, head["names"]
        self.trees = [leaves(d) for d in json.loads((LAB / f"{name}.cards.json").read_text())]
        if vocabulary is None:
            seen = Counter(w for t in self.trees for w in {n[1] for n in t})
            # One that is there only once can't be learned from.
            vocabulary = {w: i + 1 for i, (w, c) in enumerate(sorted(seen.items())) if c > 1}
            vocabulary = {w: i + 1 for i, w in enumerate(vocabulary)}
            known = sorted(set(self.names))
        self.vocabulary, self.known = vocabulary, list(known)
        place = {n: i + 1 for i, n in enumerate(self.known)}
        self.identity = torch.tensor([place.get(n, 0) for n in self.names])
        flat_nodes = [n for t in self.trees for n in t]
        self.node_count = torch.tensor([len(t) for t in self.trees])
        self.node_first = self.node_count.cumsum(0) - self.node_count
        self.parent = torch.tensor([n[0] for n in flat_nodes])
        self.word = torch.tensor([vocabulary.get(n[1], 0) for n in flat_nodes])
        self.number = torch.tensor([n[2] for n in flat_nodes], dtype=torch.float32)
        self.place = torch.tensor([n[3] for n in flat_nodes])
        self.depth = torch.tensor([n[4] for n in flat_nodes])
        # Most nodes are on many cards: each kind of them, with what is above it, has to be worked out only once.
        root = torch.repeat_interleave(self.node_first, self.node_count)
        up = torch.where(self.parent < 0, torch.arange(len(root)), self.parent + root)
        ten = (self.number * 10).long()
        kinds = torch.stack(
            [self.word, self.word[up], self.word[up[up]], self.place, self.place[up], ten], 1
        )
        # Which ability of its card a node belongs to; the last number is for those that belong to none.
        parent, word = (self.parent + root).tolist(), [n[1] for n in flat_nodes]
        ability = [ABILITIES - 1] * len(word)
        for i, n in enumerate(flat_nodes):
            if n[0] >= 0:
                up1 = parent[i]
                ability[i] = min(n[3], ABILITIES - 1) if word[up1] == "abilities" else ability[up1]
        self.ability = torch.tensor(ability)
        self.kinds, self.kind = kinds.unique(dim=0, return_inverse=True)
        # The same for whole branches: "destroy target creature" is on many cards. Children come before their parents.
        branches: dict[Any, int] = {}
        looks: list[tuple[int, float, int, int]] = []
        edges: list[tuple[int, int]] = []
        roots: list[int] = []
        for tree in self.trees:
            children: list[list[int]] = [[] for _ in tree]
            for i in reversed(range(len(tree))):
                up1, w1, number, nth, _ = tree[i]
                key = (vocabulary.get(w1, 0), number, nth, tuple(sorted(children[i])))
                if key not in branches:
                    branches[key] = len(looks)
                    tall = 1 + max((looks[c][3] for c in children[i]), default=-1)
                    looks.append((key[0], number, nth, tall))
                    edges += [(c, branches[key]) for c in children[i]]
                if up1 >= 0:
                    children[up1].append(branches[key])
                else:
                    roots.append(branches[key])
        height = torch.tensor([x[3] for x in looks])
        child, parent1 = torch.tensor(edges).unbind(1)
        self.branches = {
            "word": torch.tensor([x[0] for x in looks]),
            "number": torch.tensor([x[1] for x in looks], dtype=torch.float32),
            "place": torch.tensor([x[2] for x in looks]),
            "root": torch.tensor(roots),
        }
        # For each height: the branches of it, and which others hang on which of these.
        at = torch.zeros(len(looks), dtype=torch.int64)
        self.levels: list[tuple[torch.Tensor, torch.Tensor, torch.Tensor]] = []
        for h in range(int(height.max()) + 1):
            these = (height == h).nonzero()[:, 0]
            at[these] = torch.arange(len(these))
            into = (height[parent1] == h).nonzero()[:, 0]
            self.levels.append((these, child[into], at[parent1[into]]))
        parent_all = torch.where(self.parent < 0, -1, self.parent + root)
        self.fixed = {
            "cards": torch.arange(len(self.names)),
            "plain": a["card_features"][:, :PLAIN],
            "words": a["card_features"][:, PLAIN:],
            "identity": self.identity,
            "node_card": torch.repeat_interleave(torch.arange(len(self.names)), self.node_count),
            "node_parent": parent_all,
            "node_word": self.word,
            "node_number": self.number,
            "node_place": self.place,
            "node_depth": self.depth,
            "kinds": self.kinds,
            "node_kind": self.kind,
            "node_ability": self.ability,
        }
        self.count = {k: a[k].long() for k in ("objects", "options", "takens", "links")}
        self.first = {k: v.cumsum(0) - v for k, v in self.count.items()}
        kinds = a["option_about"][:, :46].argmax(1)
        step = torch.repeat_interleave(torch.arange(len(self)), self.count["options"])
        has = torch.zeros(len(self), 2, dtype=torch.bool)
        for i, k in enumerate((5, 6)):
            has[step[kinds == k], i] = True
        # `Reason::Priority` is the eighth one.
        priority = a["globals"][:, 64 + 7] > 0
        self.about = torch.where(
            has[:, 0], 0, torch.where(has[:, 1], 1, torch.where(priority, 2, 3))
        )
        self.alike = self._alike()
        #: Without the few in which a rule offers thousands of combinations.
        self.steps = (self.count["options"] <= 200).nonzero()[:, 0]

    def __len__(self) -> int:
        return len(self.a["result"])

    def _alike(self) -> torch.Tensor:
        """A number for each object, which is the same if nothing tells two of them apart."""
        a, rng = self.a, np.random.default_rng(1)
        row = a["object_row"].long().numpy()
        table = rng.integers(1, 2**62, size=len(a["row_card"]) + 2, dtype=np.int64)
        both = np.concatenate([table[row], table[-2:]])
        bond = rng.integers(1, 2**62, size=(BONDS, 2), dtype=np.int64) | 1
        step: Any = np.repeat(np.arange(len(self)), self.count["links"].numpy())
        first, count = self.first["objects"].numpy(), self.count["objects"].numpy()

        def at(x: torch.Tensor) -> Any:
            n = x.long().numpy()
            player = n - count[step]
            return np.where(player >= 0, len(row) + player, n + first[step])

        x, y, k = at(a["link_from"]), at(a["link_to"]), a["link_bond"].long().numpy()
        out = both.copy()
        with np.errstate(over="ignore"):
            np.add.at(out, x, both[y] * bond[k, 0])
            np.add.at(out, y, both[x] * bond[k, 1])
        return torch.from_numpy(out[: len(row)])

    def batch(self, steps: torch.Tensor) -> Batch:
        a = self.a
        obj, object_step = ragged(self.first["objects"][steps], self.count["objects"][steps])
        opt, option_step = ragged(self.first["options"][steps], self.count["options"][steps])
        tak, taken_step = ragged(self.first["takens"][steps], self.count["takens"][steps])
        lin, link_step = ragged(self.first["links"][steps], self.count["links"][steps])
        n = self.count["objects"][steps]
        begin = n.cumsum(0) - n
        none = len(obj)
        rows, object_row = a["object_row"][obj].long().unique(return_inverse=True)

        # A batch has most of the cards anyway: all of them are read each time.
        def among(x: torch.Tensor, step: torch.Tensor) -> torch.Tensor:
            x = x.long()
            return torch.where(x < 0, none, x + begin[step])

        def end(x: torch.Tensor) -> torch.Tensor:
            x = x.long()
            player = x - n[link_step]
            return torch.where(player >= 0, none + 1 + player, x + begin[link_step])

        option_from, option_to = (among(a[f"option_{k}"][opt], option_step) for k in ("from", "to"))
        about = a["option_about"][opt].float()
        # What each option looks like, and whether that is what the chosen one looks like.
        alike = torch.cat([self.alike[obj], torch.zeros(1, dtype=torch.int64)])
        options = self.count["options"][steps]
        chosen = (options.cumsum(0) - options + a["chosen"][steps].long())[option_step]
        right = (about == about[chosen]).all(1)
        for x in (option_from, option_to):
            right &= alike[x] == alike[x[chosen]]
        return Batch(
            globals=a["globals"][steps],
            win=a["result"][steps],
            object_step=object_step,
            object_place=torch.arange(len(obj)) - begin[object_step],
            object_row=object_row,
            object_group=a["object_group"][obj].long(),
            object_count=a["object_count"][obj].float(),
            row_card=a["row_card"][rows].long(),
            row_about=a["row_about"][rows].float() / 4,
            **self.fixed,
            option_step=option_step,
            option_about=about / 4,
            option_from=option_from,
            option_to=option_to,
            right=right,
            taken_step=taken_step,
            taken=among(a["taken"][tak], taken_step),
            link_bond=a["link_bond"][lin].long(),
            link_from=end(a["link_from"][lin]),
            link_to=end(a["link_to"][lin]),
            about=self.about[steps],
        )


def add_to(n: int, at: torch.Tensor, x: torch.Tensor) -> torch.Tensor:
    return torch.zeros(n, x.shape[1], device=x.device, dtype=x.dtype).index_add(0, at, x)


def log_softmax(x: torch.Tensor, of: torch.Tensor, n: int) -> torch.Tensor:
    top = torch.full((n,), -math.inf, device=x.device).scatter_reduce(0, of, x.detach(), "amax")
    e = (x - top[of]).exp()
    return x - top[of] - torch.zeros(n, device=x.device).index_add(0, of, e)[of].log()


# ---- Cards ----


class Hashed(nn.Module):
    """As the bot does it now."""

    def __init__(self, vocabulary: int, width: int) -> None:
        super().__init__()
        self.read = nn.Linear(PLAIN + 256, width)

    def forward(self, b: Batch) -> torch.Tensor:
        out: torch.Tensor = self.read(torch.cat([b.plain, b.words], 1))
        return out


class NoWords(nn.Module):
    """Without the definition: only cost, types, colors, power, and toughness."""

    def __init__(self, vocabulary: int, width: int) -> None:
        super().__init__()
        self.read = nn.Linear(PLAIN, width)

    def forward(self, b: Batch) -> torch.Tensor:
        out: torch.Tensor = self.read(b.plain)
        return out


def numbers(x: torch.Tensor) -> torch.Tensor:
    """A number in a form that small ones can be told apart in."""
    return torch.stack(
        [
            x / 4,
            (x == 0).float(),
            (x == 1).float(),
            (x == 2).float(),
            (x < 0).float(),
            (x > 4).float(),
        ],
        1,
    )


class Paths(nn.Module):
    """A bag of nodes, each with the two above it and its place: amounts stay with what they are amounts of."""

    def __init__(self, vocabulary: int, width: int) -> None:
        super().__init__()
        self.word, self.up, self.upper = (nn.Embedding(vocabulary + 1, width) for _ in range(3))
        self.place = nn.Embedding(8, width)
        self.number = nn.Linear(6, width)
        self.mix = nn.Linear(width, width)
        self.plain = nn.Linear(PLAIN, width)
        for e in (self.word, self.up, self.upper, self.place):
            nn.init.normal_(e.weight, std=0.3)

    def forward(self, b: Batch) -> torch.Tensor:
        word, up, upper, place, above, ten = b.kinds.unbind(1)
        x = (
            self.word(word)
            + self.up(up)
            + self.upper(upper)
            + self.place(place)
            + self.place(above)
        )
        x = torch.relu(self.mix(torch.relu(x + self.number(numbers(ten / 10)))))
        x = x.index_select(0, b.node_kind)
        self.abilities = (
            add_to(len(b.cards) * ABILITIES, b.node_card * ABILITIES + b.node_ability, x) / 4
        )
        x = add_to(len(b.cards), b.node_card, x)
        out: torch.Tensor = x / 4 + self.plain(b.plain)
        return out


class Tree(nn.Module):
    """Each node is made from its word, its number, and what is below it, from the leaves up."""

    def __init__(self, vocabulary: int, width: int) -> None:
        super().__init__()
        self.word, self.gate = (
            nn.Embedding(vocabulary + 1, width),
            nn.Embedding(vocabulary + 1, width),
        )
        self.place = nn.Embedding(8, width)
        self.number = nn.Linear(6, width)
        self.up = nn.Linear(width, width)
        self.norm = nn.LayerNorm(width)
        self.plain = nn.Linear(PLAIN, width)
        nn.init.normal_(self.word.weight, std=0.3)
        nn.init.normal_(self.place.weight, std=0.3)
        nn.init.ones_(self.gate.weight)

    def of(self, data: Recorded) -> None:
        """The definitions of these cards are read from now on."""
        self.branches, self.levels = data.branches, data.levels

    def forward(self, b: Batch) -> torch.Tensor:
        x = self.branches
        own = self.word(x["word"]) + self.place(x["place"]) + self.number(numbers(x["number"]))
        gate = self.gate(x["word"])
        done = torch.zeros_like(own)
        for these, child, parent in self.levels:
            h = own.index_select(0, these)
            if len(child):
                below = add_to(len(these), parent, done.index_select(0, child))
                h = h + self.up(self.norm(below)) * gate.index_select(0, these)
            done = done.index_copy(0, these, torch.relu(h))
        out: torch.Tensor = done.index_select(0, x["root"]) + self.plain(b.plain)
        return out


# ---- Objects, and what is chosen ----


@dataclass
class Shape:
    card: int = 64
    object: int = 64
    state: int = 256
    query: int = 96
    layers: int = 2
    heads: int = 4
    forget: float = 0.1


class Design(nn.Module):
    """What all have in common. `body` turns objects into better ones, `score` judges the options."""

    def __init__(self, cards: type[nn.Module], vocabulary: int, known: int, s: Shape) -> None:
        super().__init__()
        self.shape = s
        self.cards = cards(vocabulary, s.card)
        self.identity = nn.Embedding(known + 1, s.card)
        nn.init.zeros_(self.identity.weight)
        self.object1 = nn.Linear(s.card + OBJECT, s.object * 3 // 2)
        self.object2 = nn.Linear(s.object * 3 // 2, s.object)
        self.state1 = nn.Linear(GLOBALS + GROUPS * 2 * s.object, s.state)
        self.state2 = nn.Linear(s.state, s.state)
        self.value = nn.Sequential(nn.Linear(s.state, 64), nn.ReLU(), nn.Linear(64, 1))
        self.query = nn.Linear(s.state, s.query)
        self.option = nn.Linear(OPTION + 2 * s.object, s.query, bias=False)
        self.taken = nn.Linear(s.object, s.query, bias=False)
        self.last = nn.Linear(s.query, 1)

    def rows(self, b: Batch) -> torch.Tensor:
        """Each distinct object, by itself."""
        identity = b.identity
        if self.training:
            identity = identity * (
                torch.rand(len(identity), device=identity.device) >= self.shape.forget
            )
        card = torch.relu(self.cards(b) + self.identity(identity))
        x = torch.cat([card.index_select(0, b.row_card), b.row_about], 1)
        return torch.relu(self.object2(torch.relu(self.object1(x))))

    def body(self, b: Batch, o: torch.Tensor) -> torch.Tensor:
        return o

    def pool(self, b: Batch, o: torch.Tensor) -> torch.Tensor:
        steps, width = len(b), o.shape[1]
        at = b.object_step * GROUPS + b.object_group
        sums = add_to(steps * GROUPS, at, o * (b.object_count / 4)[:, None])
        most = torch.zeros(steps * GROUPS, width, device=o.device, dtype=o.dtype)
        most = most.scatter_reduce(0, at[:, None].expand(-1, width), o, "amax")
        x = self.leveled(torch.cat([sums, most], 1).view(steps, -1))
        x = torch.cat([b.globals, x], 1)
        out: torch.Tensor = torch.relu(self.state2(torch.relu(self.state1(x))))
        return out

    def leveled(self, x: torch.Tensor) -> torch.Tensor:
        return x

    def score(self, b: Batch, o: torch.Tensor, state: torch.Tensor) -> torch.Tensor:
        rows = torch.cat([o, torch.zeros(1, o.shape[1], device=o.device, dtype=o.dtype)])
        q = self.query(state).index_add(0, b.taken_step, self.taken(o.index_select(0, b.taken)))
        x = torch.cat(
            [
                b.option_about,
                rows.index_select(0, b.option_from),
                rows.index_select(0, b.option_to),
            ],
            1,
        )
        out: torch.Tensor = self.last(
            torch.relu(self.option(x) + q.index_select(0, b.option_step))
        )[:, 0]
        return out

    def forward(self, b: Batch) -> tuple[torch.Tensor, torch.Tensor]:
        o = self.body(b, self.rows(b).index_select(0, b.object_row))
        state = self.pool(b, o)
        return log_softmax(self.score(b, o, state), b.option_step, len(b)), self.value(state)[:, 0]


@dataclass
class Parts:
    """Each is one difference from what the bot has now."""

    #: Objects hear from what they block, carry, or aim at.
    links: bool = False
    #: The two objects of an option are compared with each other: products, and one more layer.
    pair: bool = False
    #: Each option looks at all objects.
    look: bool = False
    #: Layers in which all objects look at each other.
    layers: int = 0
    #: Weights are pulled towards nothing by this much of the rate.
    decay: float = 0.0
    #: An option to use an ability is told what that ability is. Only with `paths`.
    ability: bool = False
    #: The sums over the objects are brought to one size before they are used.
    norm: bool = False


class Mixed(Design):
    def __init__(
        self, cards: type[nn.Module], vocabulary: int, known: int, s: Shape, parts: Parts
    ) -> None:
        super().__init__(cards, vocabulary, known, s)
        self.parts = parts
        d = s.object
        if parts.links:
            # One for each kind of bond in each direction, and what a player is as the other end.
            self.bonds = nn.Parameter(torch.randn(BONDS * 2, d, d) * 0.5 / math.sqrt(d))
            self.players = nn.Parameter(torch.randn(2, d) * 0.3)
        if parts.pair:
            self.side1, self.side2 = (
                nn.Linear(d, s.query, bias=False),
                nn.Linear(d, s.query, bias=False),
            )
            self.deeper = nn.Linear(s.query, s.query)
        if parts.norm:
            self.even = nn.LayerNorm(GROUPS * 2 * d)
        if parts.ability:
            self.which = nn.Linear(s.card, s.query, bias=False)
        if parts.look:
            w = 32
            self.ask = nn.Linear(s.query, w)
            self.keys, self.values = nn.Linear(d, w), nn.Linear(d, w)
            self.told = nn.Linear(w, s.query)
        if parts.layers:
            self.players2 = nn.Parameter(torch.randn(3, d) * 0.3)
            self.globals2 = nn.Linear(GLOBALS, d)
            self.bias = nn.Parameter(torch.zeros(BONDS * 2 + 1, s.heads))
            self.blocks = nn.ModuleList(Block(d, s.heads) for _ in range(parts.layers))

    def leveled(self, x: torch.Tensor) -> torch.Tensor:
        return self.even(x) if self.parts.norm else x

    def dense(self, b: Batch, o: torch.Tensor, more: int = 0) -> tuple[torch.Tensor, torch.Tensor]:
        """Objects as a table with a row for each step, and which places of it are used."""
        most = int(b.object_place.max()) + 1 + more
        table = torch.zeros(len(b), most, o.shape[1], device=o.device, dtype=o.dtype)
        table = table.index_put((b.object_step, b.object_place + more), o)
        used = torch.zeros(len(b), most, dtype=torch.bool, device=o.device)
        used = used.index_put(
            (b.object_step, b.object_place + more), torch.ones_like(b.object_step, dtype=torch.bool)
        )
        used[:, :more] = True
        return table, used

    def body(self, b: Batch, o: torch.Tensor) -> torch.Tensor:
        n, d = o.shape
        if self.parts.links:
            ends = torch.cat([o, torch.zeros(1, d, device=o.device, dtype=o.dtype), self.players])
            me, heard = [], []
            for bond in range(BONDS):
                these = (b.link_bond == bond).nonzero()[:, 0]
                x, y = b.link_from[these], b.link_to[these]
                me += [x, y]
                heard += [
                    ends.index_select(0, y) @ self.bonds[2 * bond],
                    ends.index_select(0, x) @ self.bonds[2 * bond + 1],
                ]
            # Few objects have to do with others, and only those have to be worked out.
            who, at = torch.cat(me).unique(return_inverse=True)
            told = torch.relu(add_to(len(who), at, torch.cat(heard)))
            real = who < n
            o = o.index_add(0, who[real], told[real])
        if self.parts.layers:
            # Before the objects come the game as a whole, and the two players.
            table, used = self.dense(b, o, 3)
            head = self.players2[None].expand(len(b), -1, -1).clone()
            head[:, 0] = head[:, 0] + self.globals2(b.globals)
            table = torch.cat([head, table[:, 3:]], 1)
            step = torch.cat([b.object_step, torch.zeros(1, dtype=torch.int64, device=o.device)])
            of = step[b.link_from.clamp(max=n)]

            def at(x: torch.Tensor) -> torch.Tensor:
                place = torch.cat([b.object_place + 3, torch.tensor([0, 1, 2], device=o.device)])
                return place[x]

            kind = torch.zeros(
                len(b), table.shape[1], table.shape[1], dtype=torch.int64, device=o.device
            )
            kind[of, at(b.link_from), at(b.link_to)] = b.link_bond * 2 + 1
            kind[of, at(b.link_to), at(b.link_from)] = b.link_bond * 2 + 2
            bias = self.bias[kind].permute(0, 3, 1, 2)
            bias = bias.masked_fill(~used[:, None, None, :], -1e9)
            for block in self.blocks:
                table = block(table, bias)
            o = table[b.object_step, b.object_place + 3]
        return o

    def score(self, b: Batch, o: torch.Tensor, state: torch.Tensor) -> torch.Tensor:
        rows = torch.cat([o, torch.zeros(1, o.shape[1], device=o.device, dtype=o.dtype)])
        q = self.query(state).index_add(0, b.taken_step, self.taken(o.index_select(0, b.taken)))
        x, y = rows.index_select(0, b.option_from), rows.index_select(0, b.option_to)
        h = self.option(torch.cat([b.option_about, x, y], 1)) + q.index_select(0, b.option_step)
        if self.parts.pair:
            h = h + self.side1(x) * self.side2(y)
        if self.parts.ability:
            # An option of this kind has the number of the ability among its marks.
            these = (b.option_about[:, 15] > 0).nonzero()[:, 0]
            nth = b.option_about[these, 46:52].argmax(1)
            card = b.row_card[b.object_row[b.option_from[these].clamp(max=len(o) - 1)]]
            told: Any = self.cards.abilities
            h = h.index_add(0, these, self.which(told.index_select(0, card * ABILITIES + nth)))
        if self.parts.look:
            # Steps by options by objects: few steps have many options, and those are cut into several.
            wide = 4
            nth = torch.arange(len(h), device=h.device) - b.first_option()[b.option_step]
            line, of = torch.stack([b.option_step, nth // wide], 1).unique(
                dim=0, return_inverse=True
            )
            table, used = self.dense(b, o)
            heads = self.shape.heads

            def split(x: torch.Tensor) -> torch.Tensor:
                return x.view(*x.shape[:2], heads, -1).transpose(1, 2)

            ask = torch.zeros(len(line), wide, 32, device=h.device, dtype=h.dtype)
            ask = ask.index_put((of, nth % wide), self.ask(torch.relu(h)))
            step = line[:, 0]
            seen = F.scaled_dot_product_attention(
                split(ask),
                split(self.keys(table)).index_select(0, step),
                split(self.values(table)).index_select(0, step),
                attn_mask=used[step][:, None, None, :],
            )
            seen = seen.transpose(1, 2).reshape(len(line), wide, -1)
            h = h + self.told(seen[of, nth % wide])
        h = torch.relu(h)
        if self.parts.pair:
            h = h + torch.relu(self.deeper(h))
        out: torch.Tensor = self.last(h)[:, 0]
        return out


class Block(nn.Module):
    def __init__(self, d: int, heads: int) -> None:
        super().__init__()
        self.heads = heads
        self.norm1, self.norm2 = nn.LayerNorm(d), nn.LayerNorm(d)
        self.all, self.out = nn.Linear(d, 3 * d), nn.Linear(d, d)
        self.up, self.down = nn.Linear(d, 2 * d), nn.Linear(2 * d, d)

    def forward(self, x: torch.Tensor, bias: torch.Tensor) -> torch.Tensor:
        s, t, d = x.shape
        q, k, v = self.all(self.norm1(x)).view(s, t, 3, self.heads, -1).permute(2, 0, 3, 1, 4)
        a = F.scaled_dot_product_attention(q, k, v, attn_mask=bias)
        x = x + self.out(a.transpose(1, 2).reshape(s, t, d))
        out: torch.Tensor = x + self.down(torch.relu(self.up(self.norm2(x))))
        return out


# ---- Judging ----

Made = Callable[["Recorded"], Design]


@torch.no_grad()  # type: ignore[untyped-decorator]
def judge(
    nets: Sequence[Design], data: Recorded, device: str = "cpu", most: int = 10**9
) -> list[dict[str, float]]:
    parts: list[list[torch.Tensor]] = [[] for _ in nets]
    for net in nets:
        net.eval()
        if isinstance(net.cards, Tree):
            net.cards.of(data)
    for steps in data.steps[:most].split(4096):
        b = data.batch(steps).to(device)
        for net, part in zip(nets, parts, strict=True):
            logs, win = net(b)
            chance = torch.zeros(len(b), device=device).index_add(
                0, b.option_step, logs.exp() * b.right
            )
            # The likeliest option is right, or looks like it.
            top = torch.full((len(b),), -math.inf, device=device).scatter_reduce(
                0, b.option_step, logs, "amax"
            )
            best = (logs >= top[b.option_step] - 1e-6) & b.right
            hit = (
                torch.zeros(len(b), device=device)
                .index_add(0, b.option_step, best.float())
                .clamp(max=1)
            )
            lost = F.binary_cross_entropy_with_logits(win, b.win, reduction="none")
            part.append(
                torch.stack(
                    [chance.clamp(min=1e-9).log().neg(), hit, lost, b.about.float()], 1
                ).cpu()
            )
    all_scores = []
    for net, part in zip(nets, parts, strict=True):
        net.train()
        x = torch.cat(part)
        out = {
            "choice": float(x[:, 0].mean()),
            "right": float(x[:, 1].mean()),
            "winner": float(x[:, 2].mean()),
        }
        for i, k in enumerate(("attack", "block", "priority", "other")):
            out[k] = float(x[x[:, 3] == i, 0].mean())
            out[k + "_right"] = float(x[x[:, 3] == i, 1].mean())
        all_scores.append(out)
    return all_scores


def losses(net: Design, b: Batch) -> tuple[torch.Tensor, torch.Tensor]:
    logs, win = net(b)
    chance = torch.zeros(len(b), device=logs.device).index_add(
        0, b.option_step, logs.exp() * b.right
    )
    return -chance.clamp(min=1e-9).log().mean(), F.binary_cross_entropy_with_logits(win, b.win)


def shuffled(steps: torch.Tensor, size: int, seed: int) -> Iterator[torch.Tensor]:
    rng = torch.Generator().manual_seed(seed)
    while True:
        for these in steps[torch.randperm(len(steps), generator=rng)].split(size):
            if len(these) == size or len(steps) < size:
                yield these


CARDS = {"none": NoWords, "hashed": Hashed, "paths": Paths, "tree": Tree}


def design(spec: str, data: Recorded) -> Mixed:
    """`paths,links,pair,look,layers=2,object=96`: which cards, which parts, and sizes."""
    first, *rest = [x for x in spec.split(",") if not x.startswith("rate=")]
    shape, parts = Shape(), Parts()
    for x in rest:
        k, _, v = x.partition("=")
        of = parts if hasattr(parts, k) else shape
        setattr(of, k, True if not v else type(getattr(of, k))(float(v)))
    return Mixed(CARDS[first], len(data.vocabulary), len(data.known), shape, parts)


@dataclass
class Runner:
    name: str
    net: Mixed
    how: torch.optim.Optimizer
    rate: float
    seconds: float = 0.0


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("designs", nargs="+", help="such as paths,links,pair or hashed,rate=0.001")
    p.add_argument("--updates", type=int, default=800)
    p.add_argument("--rate", type=float, default=2.5e-3)
    p.add_argument("--size", type=int, default=2048)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--steps", type=int, default=10**9, help="learn from only so many")
    p.add_argument("--threads", type=int, default=6)
    p.add_argument("--device", default="cpu")
    p.add_argument("--own", action="store_true", help="also judge with the steps it learned from")
    p.add_argument("--file", default="results.jsonl")
    s = p.parse_args()
    torch.set_num_threads(s.threads)
    data = Recorded("train")
    exams = {k: Recorded(k, data.vocabulary, data.known) for k in ("known", "unseen")}
    runners = []
    for spec in s.designs:
        torch.manual_seed(s.seed)
        rate = next((float(x[5:]) for x in spec.split(",") if x.startswith("rate=")), s.rate)
        net = design(spec, data).to(s.device)
        if isinstance(net.cards, Tree):
            net.cards.of(data)
        runners.append(
            Runner(
                spec,
                net,
                torch.optim.AdamW(
                    net.parameters(), lr=rate, eps=1e-5, weight_decay=net.parts.decay
                ),
                rate,
            )
        )
    steps = data.steps[torch.randperm(len(data.steps), generator=torch.Generator().manual_seed(0))][
        : s.steps
    ]
    batches = shuffled(steps, s.size, s.seed)
    for i in range(s.updates):
        # The rate goes up for a short time and then down to nothing.
        now = min(1.0, (i + 1) / 50) * 0.5 * (1 + math.cos(math.pi * i / s.updates))
        b = data.batch(next(batches)).to(s.device)
        for r in runners:
            start = time.perf_counter()
            r.how.param_groups[0]["lr"] = r.rate * now
            choice, winner = losses(r.net, b)
            r.how.zero_grad()
            (choice + 0.5 * winner).backward()
            nn.utils.clip_grad_norm_(r.net.parameters(), 1.0)
            r.how.step()
            if s.device == "mps":
                torch.mps.synchronize()
            r.seconds += time.perf_counter() - start
        if i in (10, 100, 400):
            print(
                f"update {i}: "
                + ", ".join(f"{r.name} {1000 * r.seconds / (i + 1):.0f} ms" for r in runners),
                flush=True,
            )
    nets = [r.net for r in runners]
    scores = {k: judge(nets, d, s.device) for k, d in exams.items()}
    if s.own:
        own = Recorded.__new__(Recorded)
        own.__dict__ = {**vars(data), "steps": steps}
        scores["own"] = judge(nets, own, s.device, 40_000)
    with open(LAB / s.file, "a") as f:
        for i, r in enumerate(runners):
            mine = {k: v[i] for k, v in scores.items()}
            size = sum(p.numel() for p in r.net.parameters())
            ms = 1000 * r.seconds / s.updates
            about = {
                "name": r.name,
                "seed": s.seed,
                "updates": s.updates,
                "rate": r.rate,
                "steps": len(steps),
            }
            f.write(json.dumps({**about, "parameters": size, "ms": ms, "scores": mine}) + "\n")
            line = " | ".join(
                f"{k}: {v['choice']:.4f} right {v['right']:.3f} att {v['attack']:.3f} blk {v['block']:.3f} "
                f"pri {v['priority']:.3f} oth {v['other']:.3f} WIN {v['winner']:.4f}"
                for k, v in mine.items()
            )
            print(f"{r.name:28} {size / 1e6:.2f}M {ms:4.0f}ms {line}", flush=True)


if __name__ == "__main__":
    main()
