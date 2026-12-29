"""The network, as it learns. `crates/bot/src/mind.rs` has the same for playing."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import numpy as np
import torch
from torch import nn

from .games import Games

#: As in `crates/bot/src`: what a card, the game, an object, and an option are made of, and the places.
FEATURES, GLOBALS, OBJECT, OPTION, GROUPS = 280, 168, 48, 72, 10
#: How wide the layers are.
SIZES = {"card": 64, "object1": 96, "object": 64, "state": 256, "value": 64, "query": 96}


class Net(nn.Module):
    def __init__(self, cards: Sequence[str], sizes: Mapping[str, int] = SIZES) -> None:
        super().__init__()
        self.cards = list(cards)
        self.sizes = dict(sizes)
        c, o, s, q = (sizes[k] for k in ("card", "object", "state", "query"))
        self.card = nn.Linear(FEATURES, c)
        self.identity = nn.Embedding(len(self.cards) + 1, c)
        self.object1 = nn.Linear(c + OBJECT, sizes["object1"])
        self.object2 = nn.Linear(sizes["object1"], o)
        self.state1 = nn.Linear(GLOBALS + GROUPS * 2 * o, s)
        self.state2 = nn.Linear(s, s)
        self.value1 = nn.Linear(s, sizes["value"])
        self.value2 = nn.Linear(sizes["value"], 1)
        self.query = nn.Linear(s, q)
        self.option = nn.Linear(OPTION + 2 * o, q, bias=False)
        self.taken = nn.Linear(o, q, bias=False)
        self.score = nn.Linear(q, 1)
        # A card begins as nothing but its definition, and all options as about equally good.
        nn.init.zeros_(self.identity.weight)
        for layer in (self.score, self.value2):
            nn.init.normal_(layer.weight, std=0.01)
            nn.init.zeros_(layer.bias)

    def forward(self, g: Games, forget: float = 0.0) -> tuple[torch.Tensor, torch.Tensor]:
        """The logarithm of the chance of each option, and for each step, that of the odds to win.

        `forget` is how often a card isn't recognized, so that its definition has to do.
        """
        identity = g.card_identity
        if forget > 0:
            identity = identity * (torch.rand(len(identity)) >= forget)
        card = torch.relu(self.card(g.card_features) + self.identity(identity))
        x = torch.cat([card.index_select(0, g.row_card), g.row_about / 4], 1)
        distinct = torch.relu(self.object2(torch.relu(self.object1(x))))
        o = distinct.index_select(0, g.object_row)
        steps, width = len(g.chosen), o.shape[1]
        at = g.object_step * GROUPS + g.object_group
        sums = torch.zeros(steps * GROUPS, width)
        sums = sums.index_add(0, at, o * (g.object_count / 4)[:, None])
        most = torch.zeros(steps * GROUPS, width)
        most = most.scatter_reduce(0, at[:, None].expand(-1, width), o, "amax")
        pooled = torch.cat([sums, most], 1).view(steps, -1)
        state = torch.relu(self.state1(torch.cat([g.globals, pooled], 1)))
        state = torch.relu(self.state2(state))
        value = self.value2(torch.relu(self.value1(state)))[:, 0]
        # The last row stands for "nothing".
        rows = torch.cat([o, torch.zeros(1, width)])
        query = self.query(state).index_add(0, g.taken_step, self.taken(o.index_select(0, g.taken)))
        option = torch.cat(
            [g.option_about / 4, *(rows.index_select(0, i) for i in (g.option_from, g.option_to))],
            1,
        )
        score = self.score(torch.relu(self.option(option) + query[g.option_step]))[:, 0]
        return log_softmax(score, g.option_step, steps), value

    def save(self, path: Path, about: Mapping[str, Any]) -> None:
        """Written beside its place and then moved there, so that there is never half a network."""
        tensors: list[tuple[str, np.ndarray[Any, Any]]] = []
        for name, t in self.state_dict().items():
            a = t.detach().cpu().numpy().astype("<f4")
            # In Rust, there is a row for each input.
            turned = a.T if a.ndim == 2 and name != "identity.weight" else a
            tensors.append((name, np.ascontiguousarray(turned)))
        head = {
            "tensors": [[n, list(a.shape)] for n, a in tensors],
            "cards": self.cards,
            "about": {**about, "sizes": self.sizes},
        }
        new = path.with_suffix(".new")
        with open(new, "wb") as f:
            f.write(json.dumps(head).encode() + b"\n")
            for _, a in tensors:
                f.write(a.tobytes())
        os.replace(new, path)


def load(path: Path) -> tuple[Net, dict[str, Any]]:
    """A network, and what was written down about it."""
    with open(path, "rb") as f:
        head = json.loads(f.readline())
        numbers: np.ndarray[Any, Any] = np.frombuffer(f.read(), "<f4")
    net = Net(head["cards"], head["about"]["sizes"])
    state, at = {}, 0
    for name, shape in head["tensors"]:
        size = int(np.prod(shape))
        a = numbers[at : at + size].reshape(shape)
        a = a.T if a.ndim == 2 and name != "identity.weight" else a
        state[name] = torch.from_numpy(a.copy())
        at += size
    net.load_state_dict(state)
    return net, head["about"]


def log_softmax(score: torch.Tensor, group: torch.Tensor, groups: int) -> torch.Tensor:
    """Of the options of each step."""
    most = torch.full((groups,), -torch.inf).scatter_reduce(0, group, score.detach(), "amax")
    score = score - most[group]
    total = torch.zeros(groups).index_add(0, group, score.exp())
    return score - total.log()[group]
