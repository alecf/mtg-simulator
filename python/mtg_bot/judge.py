"""Makes the judge of bot 2 (`crates/bot/src/judge.rs`): who wins from here?

    mtg-bot positions crates/bot/decks/tricks 40000 SEED OUT
    python -m mtg_bot.judge IN crates/bot/data/judge.json

One game in five isn't learned from, and tells how good it is. It is compared with the hand-written score, as bot 1 uses it.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from . import games, trees
from .trees import Array


def loss(chance: Array, won: Array) -> float:
    """What the forecasts cost: 0.693 for always saying 50%, 0 for being right and sure."""
    p = np.clip(chance, 1e-6, 1 - 1e-6)
    return float(-np.mean(won * np.log(p) + (1 - won) * np.log(1 - p)))


def learn(x: Array, won: Array, count: int, leaves: int, step: float, seed: int) -> dict[str, Any]:
    rng = np.random.default_rng(seed)
    at = trees.edges(x)
    b = trees.cut(x, at)
    sums: Array = np.zeros(len(x))
    made = []
    for _ in range(count):
        chance = 1 / (1 + np.exp(-sums))
        # A sum moves the chance by at most a quarter as much, hence the 4.
        tree, says = trees.grow(b, 4 * (won - chance), at, rng, leaves, 200, 50.0, step, 0.5)
        sums += says
        made.append([[n[:4] for n in tree["nodes"]], tree["leaves"]])
    return {"base": 0.0, "trees": made}


def chance(judge: dict[str, Any], x: Array) -> Array:
    """As in `Judge::of`."""
    sums: Array = np.full(len(x), judge["base"])
    for nodes, leaves in judge["trees"]:
        at: Array = np.full(len(x), 0 if nodes else -1)
        for i, (fact, most, left, right) in enumerate(nodes):
            here = np.flatnonzero(at == i)
            at[here] = np.where(x[here, fact] <= np.float32(most), left, right)
        sums += np.array(leaves)[-1 - at]
    return 1 / (1 + np.exp(-sums))


def main(args: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("positions", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--trees", type=int, default=150)
    ap.add_argument("--leaves", type=int, default=24)
    ap.add_argument("--step", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=1)
    given = ap.parse_args(args)
    facts = json.loads(subprocess.check_output([games.PROGRAM, "judged"]))
    rows: Array = np.fromfile(given.positions, "<f4").reshape(-1, len(facts) + 2)
    x, game, won = rows[:, :-2], rows[:, -2], rows[:, -1]
    held = game % 5 == 0
    judge = learn(x[~held], won[~held], given.trees, given.leaves, given.step, given.seed)
    says = chance(judge, x[held])
    by_hand = 1 / (1 + np.exp(-x[held, facts.index("worth")] / 8))
    told = {
        "rows": len(x),
        "learned": round(loss(says, won[held]), 4),
        "by hand": round(loss(by_hand, won[held]), 4),
        "nothing": round(loss(np.full(held.sum(), won[~held].mean()), won[held]), 4),
    }
    for low in np.arange(0, 1, 0.1):
        here = (says >= low) & (says < low + 0.1)
        if here.sum() > 100:
            told[f"says {low + 0.05:.2f}"] = round(float(won[held][here].mean()), 3)
    given.out.write_text(json.dumps({"facts": facts, **judge}) + "\n")
    print(json.dumps(told))


if __name__ == "__main__":
    main()
