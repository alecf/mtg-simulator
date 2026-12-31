"""Habits are found again in hands that were drawn with them."""

from __future__ import annotations

import numpy as np

from mtg_bot import guess
from mtg_bot.trees import Array


def test_habits_are_found() -> None:
    rng = np.random.default_rng(1)
    truth = np.array([-1.0, 0.8, 0.0])
    dealt: Array = rng.integers(0, 4, (20_000, 65, 3)).astype("f8")
    weights = np.exp(dealt[:, 1:] @ truth)
    chances = weights / weights.sum(1, keepdims=True)
    picked = (chances.cumsum(1) > rng.random((len(dealt), 1))).argmax(1)
    dealt[:, 0] = dealt[np.arange(len(dealt)), picked + 1]
    found = guess.learn(dealt, 5.0)
    assert np.allclose(found, truth, atol=0.05)
    assert guess.likelier(dealt, found).mean() > 0.3
    assert np.allclose(guess.likelier(dealt, 0 * truth), 0)
