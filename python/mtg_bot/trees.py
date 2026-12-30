"""Many small decision trees, each repairing what the ones before it got wrong (gradient boosting).

Written here because it is short, and because the usual packages need libraries that a Mac doesn't have.
"""

from __future__ import annotations

from typing import Any

import numba
import numpy as np

Array = np.ndarray[Any, Any]
BINS = 32


def edges(x: Array) -> list[Array]:
    """For each column, the numbers between which it is cut: at most `BINS - 1`, about as many rows in each."""
    out = []
    for column in x.T:
        values = np.unique(column)
        if len(values) > BINS:
            values = np.unique(np.quantile(column, np.linspace(0, 1, BINS), method="nearest"))
        out.append((values[:-1] + values[1:]) / 2)
    return out


def cut(x: Array, at: list[Array]) -> Array:
    return np.stack([np.searchsorted(e, c) for e, c in zip(at, x.T, strict=True)], 1).astype("u1")


@numba.njit(parallel=True, cache=True)  # type: ignore[untyped-decorator]
def _best(b: Any, y: Any, rows: Any, use: Any, fewest: int, calm: float) -> Any:
    """Where to cut these rows, so that the two parts differ most: what is gained, the column, and the bin."""
    gains: Any = np.zeros(len(use))
    bins: Any = np.zeros(len(use), np.int64)
    whole = 0.0
    for r in rows:
        whole += y[r]
    n = len(rows)
    before = whole * whole / (n + calm)
    for i in numba.prange(len(use)):
        sums: Any = np.zeros(BINS)
        counts: Any = np.zeros(BINS, np.int64)
        for r in rows:
            sums[b[r, use[i]]] += y[r]
            counts[b[r, use[i]]] += 1
        s, c = 0.0, 0
        for k in range(BINS - 1):
            s, c = s + sums[k], c + counts[k]
            if c < fewest or n - c < fewest:
                continue
            gain = s * s / (c + calm) + (whole - s) ** 2 / (n - c + calm) - before
            if gain > gains[i]:
                gains[i], bins[i] = gain, k
    i = np.argmax(gains)
    return gains[i], use[i], bins[i]


def grow(
    b: Array, y: Array, at: list[Array], rng: np.random.Generator, leaves: int, fewest: int,
    calm: float, step: float, share: float,
) -> tuple[dict[str, Any], Array]:  # fmt: skip
    """One tree, and what it says about each row. The leaf where most is to be gained is cut next."""
    rows_used = np.flatnonzero(rng.random(len(b)) < 0.7)
    use = np.sort(rng.permutation(b.shape[1])[: max(1, int(share * b.shape[1]))])
    nodes: list[list[Any]] = []
    ends: list[tuple[Array, int, int]] = [(rows_used, -1, 0)]
    offers = [_best(b, y, rows_used, use, fewest, calm)]
    while len(ends) < leaves:
        i = max(range(len(ends)), key=lambda i: offers[i][0])
        gain, column, k = offers[i]
        if gain <= 0:
            break
        rows, parent, side = ends.pop(i)
        offers.pop(i)
        if parent >= 0:
            nodes[parent][2 + side] = len(nodes)
        left = b[rows, column] <= k
        for part, s in ((rows[left], 0), (rows[~left], 1)):
            ends.append((part, len(nodes), s))
            offers.append(_best(b, y, part, use, fewest, calm))
        nodes.append([int(column), float(at[column][k]), 0, 0, int(k)])
    values = []
    for n, (rows, parent, side) in enumerate(ends):
        values.append(float(step * y[rows].sum() / (len(rows) + calm)))
        if parent >= 0:
            nodes[parent][2 + side] = -1 - n
    tree = {"nodes": nodes, "leaves": values}
    return tree, say(tree, b)


def say(tree: dict[str, Any], b: Array) -> Array:
    """What a tree says about rows that are cut into bins."""
    leaves = np.array(tree["leaves"])
    if not tree["nodes"]:
        return np.full(len(b), leaves[0])
    where: Array = np.zeros(len(b), np.int64)
    for i, (column, _, left, right, k) in enumerate(tree["nodes"]):
        here = np.flatnonzero(where == i)
        where[here] = np.where(b[here, column] <= k, left, right)
    out: Array = leaves[-1 - where]
    return out
