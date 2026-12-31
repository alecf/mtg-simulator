"""Finds the habits by which bot 1 guesses the opponent's hand (`crates/bot/src/guess.rs`).

    mtg-bot hands crates/bot/decks/tricks WHO GAMES SEED OUT
    python -m mtg_bot.guess IN crates/bot/data/habits.json
    python -m mtg_bot.guess --test crates/bot/data/habits.json IN...

The true hand's weight, divided by the average weight of hands dealt at random, says how much likelier it got than by counting
cards. The numbers are those that make the true hands likeliest. One game in five isn't learned from.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np

from . import games
from .judge import loss
from .trees import Array


def read(path: Path, facts: int) -> tuple[Array, Array, Array]:
    """The games, whether each hand holds a trick, and its facts; the first hand of each row is the true one."""
    width = facts + 1
    rows: Array = np.fromfile(path, "<f4")
    rows = rows.reshape(-1, 65 * width + 1)
    hands = rows[:, 1:].reshape(len(rows), 65, width)
    return rows[:, 0], hands[:, :, 0], hands[:, :, 1:].astype("f8")


def shares(x: Array, numbers: Array) -> Array:
    """How likely each dealt hand is, as shares of 1."""
    sums = x[:, 1:] @ numbers
    w = np.exp(sums - sums.max(1, keepdims=True))
    return np.asarray(w / w.sum(1, keepdims=True))


def likelier(x: Array, numbers: Array) -> Array:
    """The logarithm of how much likelier the true hand is than by counting."""
    sums = x @ numbers
    top = sums.max(1)
    return np.asarray(sums[:, 0] - top - np.log(np.exp(sums[:, 1:] - top[:, None]).mean(1)))


def learn(x: Array, magnet: float = 100.0) -> Array:
    """Newton's method. The magnet pulls each number toward 0. With a weak one, a hand with a land that the players learned
    from always play would be impossible, and one opponent with other habits would leave no hand that fits. This one makes such
    a hand about ten times less likely, and the forecasts are as good."""
    n: Array = np.zeros(x.shape[2])

    def good(n: Array) -> float:
        return float(likelier(x, n).sum() - magnet * (n @ n) / 2)

    now = good(n)
    for _ in range(100):
        w = shares(x, n)
        mean = np.einsum("ij,ijk->ik", w, x[:, 1:])
        up = (x[:, 0] - mean).sum(0) - magnet * n
        square = np.einsum("ij,ijk,ijl->kl", w, x[:, 1:], x[:, 1:]) - mean.T @ mean
        step = np.linalg.solve(square + magnet * np.eye(len(n)), up)
        # A whole step can jump over the best place, so it is halved until it helps.
        while (there := good(n + step)) < now and np.abs(step).max() > 1e-6:
            step /= 2
        if np.abs(step).max() <= 1e-6:
            return n
        n, now = n + step, there
    raise RuntimeError("the numbers didn't settle")


def test(trick: Array, x: Array, numbers: Array) -> dict[str, Any]:
    """Is a trick there? What the forecasts cost, by habits and by counting, and whether they are as sure as they should be."""
    w = shares(x, numbers)
    says, counted = (w * trick[:, 1:]).sum(1), trick[:, 1:].mean(1)
    # 64 hands can't tell 0 from 1 in 100.
    says, counted = (np.clip(p, 0.01, 0.99) for p in (says, counted))
    gain = likelier(x, numbers)
    told: dict[str, Any] = {
        "rows": len(x),
        "habits": round(loss(says, trick[:, 0]), 4),
        "counting": round(loss(counted, trick[:, 0]), 4),
        "nothing": round(loss(np.full(len(x), trick[:, 0].mean()), trick[:, 0]), 4),
        "true hand likelier": round(float(np.exp(gain.mean())), 3),
        "hands that count": round(float((1 / (w**2).sum(1)).mean()), 1),
    }
    for low in np.arange(0, 1, 0.1):
        here = (says >= low) & (says < low + 0.1)
        if here.sum() > 100:
            told[f"says {says[here].mean():.2f}"] = round(float(trick[here, 0].mean()), 3)
    return told


def main(args: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", type=Path, nargs="+")
    ap.add_argument("--test", type=Path)
    given = ap.parse_args(args)
    facts = json.loads(subprocess.check_output([games.PROGRAM, "guessed"]))
    if given.test:
        made = json.loads(given.test.read_text())
        assert made["facts"] == facts, "they were made with other facts"
        for file in given.files:
            _, trick, x = read(file, len(facts))
            print(file.stem, json.dumps(test(trick, x, np.array(made["numbers"]))))
        return
    source, out = given.files
    game, trick, x = read(source, len(facts))
    held = game % 5 == 0
    numbers = learn(x[~held])
    for name, n in zip(facts, numbers, strict=True):
        print(f"{n:+.2f}  {name}")
    print(json.dumps(test(trick[held], x[held], numbers)))
    out.write_text(json.dumps({"facts": facts, "numbers": numbers.round(4).tolist()}) + "\n")


if __name__ == "__main__":
    main()
