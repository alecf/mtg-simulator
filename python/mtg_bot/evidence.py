"""What results prove: the limits and the arithmetic of the referee (`docs/BOT_OUTLINE.md`, 5).

One result is that of a pair, for the first bot: 0, 0.25, 0.5, 0.75, or 1. The two games of a pair aren't independent, so
no error may be worked out from single games.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from math import log, sqrt
from typing import Any

import numpy as np

#: The sequential test accepts something useless in 1 of 40 cases, and misses a real gain in 1 of 10.
FALSE, MISSED = 0.025, 0.10
UP, DOWN = log((1 - MISSED) / FALSE), log(MISSED / (1 - FALSE))
#: Results that are nearly all equal would otherwise prove anything after a few pairs.
LEAST_VARIANCE = 0.01
#: Standard errors above 50%, for one side of the bell curve: 2.5%.
CLEARLY = 1.96
#: The same for 5%.
SURELY = 1.645


@dataclass(frozen=True)
class Kind:
    """How bots of one kind are tested. A gain of 0.01 is one point: one more game won of 100."""

    gain: float
    batch: int
    #: Pairs in the main match, if it doesn't end before.
    most: int
    confirm: int
    #: Pairs against each opponent, for each of the two bots.
    guard: int


FAST = Kind(gain=0.01, batch=250, most=15_000, confirm=7_400, guard=3_830)
#: Those that search.
SLOW = Kind(gain=0.03, batch=50, most=1_650, confirm=850, guard=1_090)


def sequential(mean: Any, variance: Any, kind: Kind) -> tuple[Any, Any]:
    """The main match, as it stands after 1, 2, 3... batches (the last axis, for all pairs so far).

    Gives 1 where "better by `gain`" was accepted first, -1 where "no better" was, 0 where it is open, and after which batch
    (from 0). It looks from the second batch on.
    """
    pairs: Any = kind.batch * np.arange(1, np.shape(mean)[-1] + 1)
    odds = pairs * kind.gain * (mean - 0.5 - kind.gain / 2) / np.maximum(variance, LEAST_VARIANCE)
    said = np.where(odds >= UP, 1, np.where(odds <= DOWN, -1, 0))
    said[..., 0] = 0
    first = np.where((said != 0).any(-1), (said != 0).argmax(-1), said.shape[-1] - 1)
    return np.take_along_axis(said, first[..., None], -1)[..., 0], first


def error(results: Any) -> float:
    """The standard error of the mean. Without at least two results, nothing is known."""
    if len(results) < 2:
        return float("inf")
    return sqrt(max(float(np.var(results, ddof=1)), LEAST_VARIANCE) / len(results))


def is_better(results: Any) -> bool:
    return bool(np.mean(results) - 0.5 > CLEARLY * error(results))


def is_surely_no_worse(difference: Any, limit: float) -> bool:
    """`difference`: for each pair, what the candidate got more than the champion."""
    if not len(difference):
        return False
    return bool(np.mean(difference) - SURELY * error(difference) > -limit)


@dataclass(frozen=True)
class Known:
    """A match that was played: how much `a` won against `b`, and the standard error of that."""

    a: str
    b: str
    mean: float
    error: float

    def of(self, who: str) -> float:
        return self.mean if who == self.a else 1 - self.mean


def together(matches: Iterable[Known]) -> dict[frozenset[str], Known]:
    """One match for each two bots. Several between the same ones count by how exact they are."""
    by: dict[frozenset[str], list[Known]] = {}
    for m in matches:
        if m.a != m.b:
            by.setdefault(frozenset((m.a, m.b)), []).append(m)
    out = {}
    for two, all_ in by.items():
        a, b = sorted(two)
        weights = [1 / m.error**2 for m in all_]
        mean = sum(w * m.of(a) for w, m in zip(weights, all_, strict=True)) / sum(weights)
        out[two] = Known(a, b, mean, 1 / sqrt(sum(weights)))
    return out


@dataclass(frozen=True)
class Three:
    """A beats B, B beats C, and C beats A, if `is_circle`: the bots are in this order."""

    bots: tuple[str, str, str]
    #: What each wins against the next one.
    wins: tuple[float, float, float]
    is_circle: bool
    #: How many points in each match don't fit to one number for the strength of each bot.
    index: float


def circles(matches: Iterable[Known]) -> list[Three]:
    """Every three bots that have all played each other, those that fit worst first."""
    known = together(matches)
    names = sorted({name for two in known for name in two})
    out = []
    for a, b, c in combinations(names, 3):
        if not all(frozenset(two) in known for two in ((a, b), (b, c), (c, a))):
            continue
        # Which way round: that in which more is won.
        ways = [_three(known, (a, b, c)), _three(known, (a, c, b))]
        out.append(max(ways, key=lambda t: (t.is_circle, sum(t.wins))))
    return sorted(out, key=lambda t: (not t.is_circle, -t.index))


def _three(known: Mapping[frozenset[str], Known], bots: tuple[str, str, str]) -> Three:
    steps = [(bots[i], bots[(i + 1) % 3]) for i in range(3)]
    found = [known[frozenset(s)] for s in steps]
    wins = [m.of(who) for m, (who, _) in zip(found, steps, strict=True)]
    clear = [w - 0.5 > CLEARLY * m.error for w, m in zip(wins, found, strict=True)]
    # With one number for the strength of each, the logarithms of the odds would add up to 0.
    odds = [log(p / (1 - p)) for p in (min(max(w, 0.001), 0.999) for w in wins)]
    return Three(bots, (wins[0], wins[1], wins[2]), all(clear), 25 * abs(sum(odds)) / 3)


def by_group(
    between: Sequence[Sequence[str]], results: Any, groups: Mapping[str, Sequence[str]]
) -> dict[str, Any]:
    """The results of the pairs in which a deck of the group was played."""
    return {
        name: results[np.array([any(d in decks for d in two) for two in between], dtype=bool)]
        for name, decks in groups.items()
    }
