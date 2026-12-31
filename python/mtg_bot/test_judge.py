"""The learned judge of bot 2: Python reads its trees as `crates/bot/tests/judge.rs` does, and it learns what is there."""

from __future__ import annotations

import numpy as np

from mtg_bot import judge
from mtg_bot.trees import Array


def test_trees_are_read_as_in_rust() -> None:
    trees = [[[[0, 5.5, 1, -1], [17, 3.0, -2, -3]], [0.5, -1.0, 2.0]], [[], [0.25]]]
    x: Array = np.zeros((3, 36), "f4")
    x[:, 0], x[:, 17] = [6, 5, 5], [0, 3, 4]
    says = judge.chance({"base": 0.0, "trees": trees}, x)
    assert np.allclose(says, [0.6791787, 0.3208213, 0.9046505])


def test_it_learns_who_wins() -> None:
    rng = np.random.default_rng(1)
    x = rng.integers(0, 20, (20_000, 3)).astype("f4")
    truth = 1 / (1 + np.exp(-(x[:, 0] - x[:, 1]) / 4))
    won = (rng.random(len(x)) < truth).astype("f4")
    made = judge.learn(x[:15_000], won[:15_000], 150, 12, 0.1, 1)
    says = judge.chance(made, x[15_000:])
    assert np.abs(says - truth[15_000:]).mean() < 0.05
